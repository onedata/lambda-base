"""Thin OpenFaaS bootstrap for Onedata Automation lambdas.

This file ships *inside the base image* and is deliberately minimal and frozen: the
lambda runtime contract lives in the SDK (`onedata-lambda-sdk`), not here. The base
only:
1. reads the raw request from stdin,
2. loads the single `onedata.lambda` entry point declared by the lambda package,
3. hands off to the SDK's `run(handler, raw)`.

The SDK is required; its presence is enforced at image build time by `build-lambda`. Any
failure here -- including, defensively, a broken SDK import -- is wrapped into a clean
top-level `{"exception": ...}` envelope rather than an opaque watchdog error,
consistent with Oneprovider's lambda error model.

The watchdog returns the process's stdout, with stderr combined into it, as the
response. So the process's output is taken over before anything of the lambda is loaded
(see `_take_over_output`), and the response is the only thing written to the real stdout.
"""

__author__ = "Bartosz Walkowicz"
__copyright__ = "Copyright (C) 2026 Onedata (onedata.org)"
__license__ = "This software is released under the MIT license cited in LICENSE.txt"

import importlib.metadata as importlib_metadata
import io
import json
import os
import sys
import traceback
from collections.abc import Callable
from typing import Final


ENTRY_POINT_GROUP: Final[str] = "onedata.lambda"

# Where the process's output goes. The SDK's runtime redirects to the same file for the
# time it runs the handler, so one file holds everything a request printed.
LAMBDA_OUTPUT_LOG: Final[str] = "/tmp/lambda.out"

# The SDK's switch for a local run: the output stays on the console. The one name of the
# SDK's environment contract that the bootstrap shares, so that a smoke test of the image
# shows the runtime's diagnostics.
ENV_DEV_MODE: Final[str] = "ONEDATA_LAMBDA_DEV"


class LambdaBootstrapError(Exception):
    """A known, expected bootstrap misconfiguration."""


def main() -> None:
    raw = sys.stdin.read()
    try:
        respond = _take_over_output()
    except OSError as error:
        # Nothing is redirected yet, so stdout is still the response's: answer on it.
        # Uncaught, this would end the process with a traceback on stderr, which the
        # watchdog returns in place of a response.
        sys.stdout.write(json.dumps({"exception": f"can't take over the output: {error}"}))
        return

    try:
        handler = load_handler()

        # The SDK is required (enforced at build time); a broken import here still lands
        # in the generic `except` below as a clean {"exception": ...} envelope, not a crash.
        from onedata_lambda_sdk import run  # noqa: PLC0415 -- lazy by design (see comment above)

        # `allow_nan=False`: `NaN` and `Infinity` aren't JSON, and Oneprovider would reject
        # the whole response as malformed; the catch-all below names the cause instead.
        response = json.dumps(run(handler, raw), allow_nan=False)
    except LambdaBootstrapError as error:
        # Known misconfiguration: a one-line message is enough; a traceback is noise.
        response = json.dumps({"exception": str(error)})
    except KeyboardInterrupt:
        # Ctrl-C in a manual run stops it: nothing waits for a response.
        raise
    except BaseException:
        # Unexpected failure (incl., defensively, a broken SDK import, or a result that
        # JSON can't hold): keep the traceback. `BaseException`, not `Exception`: a
        # handler module that calls `sys.exit()` when it is loaded would otherwise end
        # the process with nothing on stdout.
        response = json.dumps({"exception": traceback.format_exc()})
    respond(response)


def _take_over_output() -> Callable[[str], object]:
    """
    Send fd 1/2 to LAMBDA_OUTPUT_LOG for the rest of the process, and return the function
    that writes the response to the stdout the process started with.

    Whatever the lambda prints must stay out of the response: a warning a library emits
    when the handler's module is imported, a `print` in the handler, a thread the handler
    left running, a message Python writes on its way out. The SDK's runtime covers the
    time it runs the handler; this covers the rest, before it and after it. Redirected
    at the file-descriptor level, so that C extensions and subprocesses are covered too,
    and never undone: the process ends once it has answered.
    """
    if os.environ.get(ENV_DEV_MODE) == "1":
        return sys.stdout.write

    # Opened first: when it can't be, nothing has been redirected (see `main`).
    sink = open(LAMBDA_OUTPUT_LOG, "a")  # noqa: SIM115 -- open until the process ends
    response_fd = os.dup(sys.stdout.fileno())
    os.dup2(sink.fileno(), sys.stdout.fileno())
    os.dup2(sink.fileno(), sys.stderr.fileno())

    # Python buffers a stdout that isn't a terminal in blocks, and writes stderr, which
    # carries the runtime's diagnostics, line by line. Left so, a `print` would land in
    # the log where the buffer was flushed, not where it ran.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)

    def respond(response: str) -> None:
        os.write(response_fd, response.encode())

    return respond


def load_handler() -> Callable[..., object]:
    entry_points = list(importlib_metadata.entry_points(group=ENTRY_POINT_GROUP))

    if not entry_points:
        raise LambdaBootstrapError(
            f"No entry point registered in group '{ENTRY_POINT_GROUP}'. Did you "
            f'forget [project.entry-points."{ENTRY_POINT_GROUP}"] in pyproject.toml?'
        )
    if len(entry_points) > 1:
        names = ", ".join(ep.name for ep in entry_points)
        raise LambdaBootstrapError(
            f"Multiple lambda entry points found ({names}); exactly one expected."
        )

    handler: Callable[..., object] = entry_points[0].load()
    return handler


if __name__ == "__main__":
    main()

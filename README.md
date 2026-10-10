# lambda-base

The Docker base image of
[Onedata automation lambdas](https://onedata.org/docs/stable/glossary/#lambda-workflows):
the image that a lambda's own image is built from. It brings what every lambda
needs around its handler and the
[lambda SDK](https://github.com/onedata/onedata-lambda-sdk): Python, the
OpenFaaS watchdog that takes the requests, a bootstrap that hands each request
to the SDK, and the build script that installs a lambda into the image.

## Installation

A lambda uses the image by copying
[`templates/Dockerfile`](https://github.com/onedata/lambda-base/blob/develop/templates/Dockerfile)
into its repository's root, and changing nothing in it:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM onedata/lambda-base-slim:v3

ARG LAMBDA_PACKAGE=

USER root
RUN --mount=type=cache,target=/home/app/.cache/uv \
    --mount=type=bind,source=.,target=/build \
    build-lambda "$LAMBDA_PACKAGE"
USER app
```

## Example

```bash
docker build --pull -t my-lambda:dev .
```

The result is an image that answers Oneprovider's requests with the lambda's
handler. The whole build is `build-lambda`, a script of the base image, so a
newer base image changes the build and the lambda's repository stays as it is.

## What the build does

`build-lambda` reads the lambda's `pyproject.toml` and `uv.lock` from the
build context, and stops the build with a message when a step fails:

1. It finds the lambda's package: the repository's root, or, in a uv
   workspace, the member whose project name is `LAMBDA_PACKAGE`.
2. It checks that the package declares one `onedata.lambda` entry point, and
   the `onedata-lambda-sdk` dependency.
3. It installs the OS packages that the package lists under
   `[tool.onedata.lambda]`, as `system-packages`.
4. It installs the locked dependencies and the package itself, without the
   development ones, as the user `app`. A `uv.lock` that is behind
   `pyproject.toml` stops the build: run `uv lock`.
5. It loads the handler through the entry point, as the image does on a
   request. A handler that can't be loaded stops the build: its module
   doesn't import, or the package wasn't installed for lack of a
   `[build-system]` table.

What the build asks of a lambda's `pyproject.toml`, with an example, is in
[step 2 of Single-lambda repo](https://github.com/onedata/onedata-lambda-sdk/blob/develop/docs/guides/single-lambda-repo.md#2-declare-the-lambda-in-pyprojecttoml).

At runtime the image starts a process for each request. The bootstrap loads
the handler, calls the SDK's `run()`, and writes what it returns as the
response.

## Documentation

How to write, build, and test a lambda is in the SDK's docs. Start with
[Single-lambda repo](https://github.com/onedata/onedata-lambda-sdk/blob/develop/docs/guides/single-lambda-repo.md),
which goes from an empty directory to a built image.

To change the base image itself, see
[CONTRIBUTING](https://github.com/onedata/lambda-base/blob/develop/CONTRIBUTING.md).

## Compatibility

| Of the image | Value |
|---|---|
| tag | `v3`; a newer build of the image is published under the same tag |
| platform | `linux/amd64` |
| system | Debian, as in `python:3.12-slim`, on which the image is built |
| Python | 3.12 |
| Oneprovider | the one that the [SDK](https://github.com/onedata/onedata-lambda-sdk/blob/develop/README.md#compatibility) works with |
| lambda SDK | `onedata-lambda-sdk` 1.0 or newer, which the lambda declares itself |
| Docker, to build a lambda | 23 or newer |

The tag `v3` stands for a contract: every build published under it works with
the template as lambdas copied it, reads the same keys of a lambda's
`pyproject.toml`, runs Python 3.12, and calls the SDK the same way. A change
that breaks one of these gets a new tag. The SDK is released on its own, in
versions that keep the contract.

## License

MIT; see
[LICENSE.txt](https://github.com/onedata/lambda-base/blob/develop/LICENSE.txt).

# Contributing to lambda-base

How to change the base image. To build a lambda on it, start from the
[README](README.md).

## Setup

Clone the repo, or your fork of it when you plan a pull request (see
[Submitting a change](#submitting-a-change)). You need Docker 23 or newer, and
[uv](https://docs.astral.sh/uv/) for the linters.

```bash
make lint              # ruff and mypy on index.py and build-lambda
make build-slim-dev    # build the image as docker.onedata.org/lambda-base-slim:v3
```

`make format` applies the autofixes, then the formatter. `make help` lists
every target. `make build-slim-dev` builds on your machine: it needs no access
to the registry in the image's name.

The image is published for `linux/amd64`. The Makefile builds it for that
platform on any machine. On a machine of another architecture, the build runs
under [Docker's emulation](https://docs.docker.com/build/building/multi-platform/#qemu).

## What's in the repo

| File | Is |
|---|---|
| `slim/Dockerfile` | the image: Python 3.12, the OpenFaaS watchdog, uv, gosu, the user `app`, and the environment that puts the lambda's virtual environment first on `PATH` |
| `index.py` | the bootstrap that the watchdog starts for each request |
| `build-lambda` | the script that a lambda's Dockerfile calls to install the lambda |
| `templates/Dockerfile` | the Dockerfile that every lambda copies; it isn't part of the image |

## What a change reaches

Whatever changes in the image reaches every lambda at its next build with
[`--pull`](https://docs.docker.com/build/building/best-practices/#use---pull-to-get-fresh-base-images).
That build still runs the copy of the template that the lambda's repository
holds. So what can change without a new copy of the template goes
into `build-lambda`.

The tag `v3` stands for a contract with the lambdas and with the SDK:

| A change published under `v3` keeps | Namely |
|---|---|
| the template working as lambdas hold it | `build-lambda` with its one optional argument, the build context at `/build`, the uv cache at `/home/app/.cache/uv`, the user `app` |
| the keys read from a lambda's `pyproject.toml` | the `onedata.lambda` entry point, and `system-packages` under `[tool.onedata.lambda]` |
| the Python version | 3.12 |
| what the bootstrap uses of the SDK | `run(handler, raw)` of `onedata-lambda-sdk` 1.x, whose return value it writes as the response, and the variable `ONEDATA_LAMBDA_DEV` |

A change that breaks one of these gets a new tag. The SDK is developed and
released on its own, as long as it keeps its side.

## Changing the template

A change to `templates/Dockerfile` has three copies to keep in step:

- [ ] the one under "Installation" in this repo's `README.md` matches the
      new template
- [ ] step 6 of the SDK's
      [Single-lambda repo](https://github.com/onedata/onedata-lambda-sdk/blob/develop/docs/guides/single-lambda-repo.md#6-add-the-dockerfile)
      matches it
- [ ] the
      [Dockerfile of `automation-examples`](https://github.com/onedata/automation-examples/blob/develop/Dockerfile)
      matches it

Your pull request changes the first. A maintainer changes the two in other
repos when merging it.

## Trying a change

The repo has no tests. Build the image with `make build-slim-dev`, and build a
lambda on it as
[Single-lambda repo](https://github.com/onedata/onedata-lambda-sdk/blob/develop/docs/guides/single-lambda-repo.md)
describes, with two changes: the dev image's name in the `FROM` line, and no
[`--pull`](https://docs.docker.com/build/building/best-practices/#use---pull-to-get-fresh-base-images).
The flag would fetch the image from the registry instead of the one you
built.

## Publishing the image

For maintainers, with the right to push to both registries.
`make publish-slim-dev` pushes the image that `make build-slim-dev` built
last:

```bash
make publish-slim-dev       # push docker.onedata.org/lambda-base-slim:v3
make build-slim-public      # build onedata/lambda-base-slim:v3
make publish-slim-public    # push it to Docker Hub
```

The tag stays `v3`: lambdas get the new image the next time they build with
[`--pull`](https://docs.docker.com/build/building/best-practices/#use---pull-to-get-fresh-base-images).

## Submitting a change

The image is developed in Onedata's internal repository. GitHub mirrors it.
A change from outside the team comes through GitHub:

1. Fork the [repo](https://github.com/onedata/lambda-base) and create a branch
   from `develop`.
2. Make your change, and run `make lint`.
3. Open a pull request against `develop`.

A maintainer reviews the pull request and merges it on GitHub.

## Reporting issues

Open an [issue on GitHub](https://github.com/onedata/lambda-base/issues) with
what you were doing, what happened instead, and the steps to reproduce it.

## License

By contributing you agree that your contributions are licensed under the
[MIT license](LICENSE.txt).

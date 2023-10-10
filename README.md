# Mono

Mono is a tool built on top of Git.  Mono helps manage many Git repositories,
does the uploads to revision control systems, and automates parts of the
development workflow.  Mono is not meant to replace Git, only to make it
easier to work with Git.  The mono command is an executable Python script
that you can put anywhere in your path.

Mono is based on [gerrit / git-repo](https://gerrit.googlesource.com/git-repo).

* Homepage: <https://jihulab.com/gitlab-cn/mono-client>
* Bug reports: <https://jihulab.com/gitlab-cn/mono-client/-/issues>

## Install

You can install it manually as well as it's a single script.
```sh
$ mkdir -p ~/.bin
$ PATH="${HOME}/.bin:${PATH}"
$ curl https://jihulab.com/gitlab-cn/mono-client/-/raw/main-jh/mono?inline=false > ~/.bin/mono
$ chmod a+rx ~/.bin/mono
```

## Contributing

This repository is mainly a collection of Python scripts, and you can easily build a development environment locally.

1. Download the source code

    ```bash
    $ git clone git@jihulab.com:gitlab-cn/mono-client.git
    $ cd mono-client
    ```

2. Initialization of the development environment

    ```bash
    # Expected Python version: 3.6 ~ 3.10
    $ python3 -m venv venv
    $ source venv/bin/activate
    $ pip install pre-commit pytest && pre-commit install
    ```

3. Feel free to edit the code

4. Perform testing

    ```bash
    $ mkdir $HOME/.pytest # Only created at the first execution
    $ TMPDIR=$HOME/.pytest ./run_tests

    # Or run a single test
    TMPDIR=$HOME/.pytest ./run_tests tests/test_project.py::ProjectTest::test_start_branch
    ```

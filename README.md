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
$ curl https://jihulab.com/gitlab-cn/mono-client/-/raw/main-jh/repo?inline=false > ~/.bin/mono
$ chmod a+rx ~/.bin/mono
```

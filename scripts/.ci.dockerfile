ARG BASE_PYTHON_IMAGE

FROM $BASE_PYTHON_IMAGE

SHELL ["/bin/bash", "-c"]

LABEL maintainer="zylu@jihulab.com"

ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

RUN python -m pip install --upgrade pip -i $PIP_INDEX_URL && \
    python -m pip install pytest pytest-timeout -i $PIP_INDEX_URL && \
    git clone https://github.com/torokmark/assert.sh.git && \
    command -v ssh-agent >/dev/null || ( apt-get update -y && apt-get install openssh-client -y )

#!/bin/bash

for python_version in 2.7 3.6 3.7 3.8 3.9 3.10 3.11 3.12 3.13; do
    base_python_image=python:$python_version
    image_name=registry.jihulab.com/gitlab-cn/mono-client/python$python_version
    docker buildx build \
      --platform linux/amd64 \
      --tag $image_name \
      --file scripts/.ci.dockerfile \
      --build-arg BASE_PYTHON_IMAGE=$base_python_image \
      .
    docker push $image_name
    echo "base_python_image $base_python_image"
done

#!/usr/binenv bash

set -euo pipefail

# NOTE: 当前目录已经有代码了，为什么还要 git clone 一下？
#       当前目录下 git blame 显示异常，Upstream 的作者全部显示为项目创建者（Martin）了
mono_client_repo=~/mono-client-for-copyright-check
git clone git@jihulab.com:gitlab-cn/mono-client.git $mono_client_repo
cd $mono_client_repo
git checkout $CI_COMMIT_SHA

python scripts/license/update_jihu_license.py
git diff

if [[ $(git status -s) ]]; then
  echo "❌ 请执行此命令更新 Copyright 信息："
  echo
  echo "  $ python scripts/license/update_jihu_license.py"
  echo
  exit 1
else
  echo "✅ Nice!"
fi

python scripts/license/deprecated_update_jihu_license.py
git diff

if [[ $(git status -s) ]]; then
  echo "❌ 新旧 license 脚本的运行结果不一致，请联系 @luzhiyuan.deer"
  exit 1
else
  echo "✅ Nice!"
fi

#!/usr/binenv bash

set -euxo pipefail

source /assert.sh/assert.sh

# mono install
mkdir -p ~/.bin
PATH="${HOME}/.bin:${PATH}"
curl https://jihulab.com/gitlab-cn/mono-client/-/raw/main-jh/mono?inline=false > ~/.bin/mono
chmod a+rx ~/.bin/mono
mono_help_output=$(mono help)
assert_contain "$mono_help_output" 'mono is not yet installed'

# mono init
mkdir -p ~/test-mono && cd ~/test-mono
mono init -u git@jihulab.com:test-mono/root-group.git -b main
mono_help_output=$(mono help)
assert_contain "$mono_help_output" 'upload'
assert_contain "$mono_help_output" 'Upload changes for code review'

# mono sync
mono sync
ls_output=$(ls local-test-mono)
assert_contain "$ls_output" 'repo1'
assert_contain "$ls_output" 'repo2'

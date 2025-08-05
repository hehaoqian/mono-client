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
echo CI_COMMIT_SHA = $CI_COMMIT_SHA
cd .repo/repo && git checkout $CI_COMMIT_SHA && cd ../..
cp .repo/repo/mono ~/.bin/mono # Update mono launcher to latest version
mono_help_output=$(mono help)
assert_contain "$mono_help_output" 'upload'
assert_contain "$mono_help_output" 'Upload changes for code review'

# mono sync
mono sync
ls_output=$(ls local-test-mono)
assert_contain "$ls_output" 'repo1'
assert_contain "$ls_output" 'repo2'

# mono status
mono_status_output=$(mono status)
assert_contain "$mono_status_output" 'nothing to commit'

# mono start
TEST_BRANCH=testing-e2e-test
mono start $TEST_BRANCH --all
cd local-test-mono/repo1
mono_help_output=$(git status)
assert_contain "$mono_help_output" $TEST_BRANCH

# mono upload
git config --global user.email "e2e@example.com"
git config --global user.name "e2e-in-pipeline"
git reset --hard 5d0c9501c1ad0c9f69e3f325742f3a8a7be4144f && git push -f origin $TEST_BRANCH # 避免 Pipeline 产生大量 commits
git commit -m "commit on $(date)" --allow-empty
mono upload -y

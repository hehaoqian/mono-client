# Copyright (C) 2022 The Android Open Source Project
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Unittests for the subcmds/upload.py module."""

import unittest

from subcmds import upload


class UploadTests(unittest.TestCase):
    def test_gitlab_push_options(self):
        merge_request_target_branch = "main"

        self.assertEqual(
            upload.Upload._GitlabPushOptions(merge_request_target_branch),
            [
                "merge_request.label=monorepo",
                "merge_request.create",
                f"merge_request.target={merge_request_target_branch}",
            ],
        )

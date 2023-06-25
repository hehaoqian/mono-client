# Copyright (C) 2008 The Android Open Source Project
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

import re
import sys

from command import Command
from error import GitError, NoSuchProjectError
from project import Project

CHANGE_RE = re.compile(r"^([1-9][0-9]*)(?:[/\.-]([1-9][0-9]*))?$")
MERGE_REQUEST_RE = re.compile(r"^([1-9][0-9]*)?$")


class Download(Command):
    COMMON = True
    helpSummary = "Download and checkout a change"
    helpUsage = """
%prog {[project] change[/patchset]}...
"""
    helpDescription = """
The '%prog' command downloads a change from the review system and
makes it available in your project's local working directory.
If no project is specified try to use current directory as a project.
"""
    def _ParseMergeRequestIID(self, opt, args):
        if not args:
            self.Usage()

        to_get = []
        project = None

        for a in args:
            m = MERGE_REQUEST_RE.match(a)
            if m:
                if not project:
                    project = self.GetProjects(".")[0]
                    print("Defaulting to cwd project", project.name)
                merge_request_iid = int(m.group(1))
                to_get.append((project, merge_request_iid))
            else:
                projects = self.GetProjects(
                    [a], all_manifests=not opt.this_manifest_only
                )
                if len(projects) > 1:
                    # If the cwd is one of the projects, assume they want that.
                    try:
                        project = self.GetProjects(".")[0]
                    except NoSuchProjectError:
                        project = None
                    if project not in projects:
                        print(
                            "error: %s matches too many projects; please "
                            "re-run inside the project checkout." % (a,),
                            file=sys.stderr,
                        )
                        for project in projects:
                            print(
                                "  %s/ @ %s"
                                % (
                                    project.RelPath(
                                        local=opt.this_manifest_only
                                    ),
                                    project.revisionExpr,
                                ),
                                file=sys.stderr,
                            )
                        sys.exit(1)
                else:
                    project = projects[0]
                    print("Defaulting to cwd project", project.name)
        return to_get

    def Execute(self, opt, args):
        project: Project
        for project, merge_request_iid in self._ParseMergeRequestIID(opt, args):
            merge_request = project.DownloadMergeRequest(merge_request_iid)
            if not merge_request:
                print(
                    "[%s] merge request %d not found"
                    % (project.name, merge_request_iid),
                    file=sys.stderr,
                )
                sys.exit(1)

            try:
                project.UpdateCode(branch_name=merge_request.source_branch)
                print(f"[{project.name}] The branch has been switched to '{merge_request.source_branch}'.")
                print(f"[{project.name}] Successfully downloaded merge request {merge_request_iid} !")
            except GitError:
                print(
                    "[%s] Could not complete the download" % (project.name),
                    file=sys.stderr,
                )
                sys.exit(1)

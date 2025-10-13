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

# This file has been modified by Jihu GitLab.
# These modified lines (line number) are:
#
#     15 16 17 18 19 20 21 22 23 24
#     25 26 27 28 29 30 31 32 33 34
#     35 36 37 38 39 40 41 42 43 44
#     45 46 47 48 51 55 56 64 65 66
#     69 70 138 139 140 141 142 143 144 145
#     146 147 148 149 150 151 152 153 154 155
#     156 157 158 159 160 161 162 163 164 165
#     166 167 168 169 170 171 172 173 174 175
#     176 177 178 179 180 181 182 183 184 185
#     186 187 188 189 190 191 192 193 194 195
#     196 197 198 199 200 201 202 203 204 205
#     206 207 208 209 210 211 212 213 214 215
#     216 217 218 219 220 221 222 223 224 225
#     226 227 228 229 230 231 232 233 234 235
#     236 237 238 239 240 241 242 243 244 245
#     246 247 248 249 250 251 252 253 254 255
#     256 257 258 259 260 261 262 263 264 265
#     266 267 268 269 270 271 272 273 274 275
#     276 277 278 279 280 281 282 283 284 285
#     286 287 288 289 290 291 292 293 294 295
#     296 297 298 299 300 301 302 303 304 305
#     306 307 308 309 310 311 312 313 314 315
#     316 317 318 319 320 321 322 330 331 332
#     333 334 348 349 365 463 467 483 569 585
#     586 587 588 589 590 591 592 593 594 595
#     596 597 598 599 711 712 713 837 872 884
#     885 886 887 888 889 890 891 892 893 894
#     895 938 962 966
#
# These modified lines apply to the `JIHU_LICENSE` file in the current repository.

import copy
import functools
import json
import optparse
import re
import sys
from typing import List, Set, Optional
from urllib.parse import urlparse

from command import DEFAULT_LOCAL_JOBS, InteractiveCommand
from editor import Editor
from error import UploadError
from git_command import GitCommand
from git_refs import R_HEADS
from hooks import RepoHook
from project import ReviewableBranch, ManifestProject
from manifest_xml import XmlManifest
from gitlab import GitlabAPI


_DEFAULT_UNUSUAL_COMMIT_THRESHOLD = 30
PipelineUrl = str


def _VerifyPendingCommits(branches: List[ReviewableBranch]) -> bool:
    """Perform basic safety checks on the given set of branches.

    Ensures that each branch does not have a "large" number of commits
    and, if so, prompts the user to confirm they want to proceed with
    the upload.

    Returns true if all branches pass the safety check or the user
    confirmed. Returns false if the upload should be aborted.
    """

    # Determine if any branch has a suspicious number of commits.
    many_commits = False
    for branch in branches:
        # Get the user's unusual threshold for the branch.
        #
        # Each branch may be configured to have a different threshold.
        remote = branch.project.GetBranch(branch.name).remote
        key = f"review.{remote.review}.uploadwarningthreshold"
        threshold = branch.project.config.GetInt(key)
        if threshold is None:
            threshold = _DEFAULT_UNUSUAL_COMMIT_THRESHOLD

        # If the branch has more commits than the threshold, show a warning.
        if len(branch.commits) > threshold:
            many_commits = True
            break

    # If any branch has many commits, prompt the user.
    if many_commits:
        if len(branches) > 1:
            print(
                "ATTENTION: One or more branches has an unusually high number "
                "of commits."
            )
        else:
            print(
                "ATTENTION: You are uploading an unusually high number of "
                "commits."
            )
        print(
            "YOU PROBABLY DO NOT MEAN TO DO THIS. (Did you rebase across "
            "branches?)"
        )
        answer = input(
            "If you are sure you intend to do this, type 'yes': "
        ).strip()
        return answer == "yes"

    return True


def _die(fmt, *args):
    msg = fmt % args
    print("error: %s" % msg, file=sys.stderr)
    sys.exit(1)


def _SplitEmails(values):
    result = []
    for value in values:
        result.extend([s.strip() for s in value.split(",")])
    return result


class GitlabCentralCiHelper:
    CI_PROJECT_NAME = "monorepo-ci-project"

    def __init__(self, manifest: XmlManifest):
        self.manifest = manifest
        self.manifest_project: ManifestProject = manifest.manifestProject

        # NOTE: .git/config does not allow keys to have underscores :(
        self.access_token_config_key = "manifest.gitlab-personal-access-token"

        gitlab_url = urlparse(self.manifest.default.gitlab_url)
        self.gitlab_api = GitlabAPI(
            gitlab_url.netloc, gitlab_url.scheme == "https"
        )

        root_group_of_projects: str = self.manifest.projects[0].RootGroup
        self.ci_project_path = (
            f"{root_group_of_projects}/{self.CI_PROJECT_NAME}"
        )

    def TriggerPipelines(self, branches: List[ReviewableBranch]) -> None:
        topics = self._FetchTopics(branches)
        if not topics:
            print("No central ci pipeline triggered as no topics found.")
            return

        for topic in topics:
            self.TriggerPipeline(topic)
    
    # TODO(luzhiyuan.deer): Add cache
    def _FetchTopics(self, branches: List[ReviewableBranch]) -> Set[str]:
        topics: Set[str] = set()
        for branch in branches:
            mr_source_branch = branch.name
            topics_of_source_branch = self._GetTopicsFromGitLabMRs(branch.project.GitlabPath, mr_source_branch)
            if topics_of_source_branch:
                topics.update(topics_of_source_branch)

        return topics

    def TriggerPipeline(self, topic_name: str) -> None:
        access_token = self._GetAccessToken()
        if not access_token:
            return

        # Start with default variables
        variables = {
            "MONOREPO_TOPIC_LABEL": topic_name,
            "MANIFEST_FILE": self.manifest.RawManifestFileName(),
        }
        
        # Add variables from manifest push_options.central_ci_project
        if self.manifest.push_options:
            variables.update(self.manifest.push_options.fetch_central_ci_project_variables())
        
        # Add CENTRAL_CI_PIPELINE_MUST_SUCCESS variable if configured
        if self.manifest.default.central_ci_pipeline_must_success:
            variables["CENTRAL_CI_PIPELINE_MUST_SUCCESS"] = "true"

        # TODO(luzhiyuan.deer) Add E2E test (really trigger pipeline)
        pipeline_url = self.gitlab_api.TriggerPipeline(
            token=access_token,
            project_path=self.ci_project_path,
            branch="main",
            variables=variables,
        )
        print(f"✅ Triggered pipeline: {pipeline_url} ({topic_name})")

    def CreateMRForCentralCiProject(self, branches: List[ReviewableBranch]) -> None:
        topics = self._FetchTopics(branches)
        # TODO(luzhiyuan.deer): Add debug level log
        if not topics:
            print("No central ci project MR created as no topics found.")
            return

        access_token = self._GetAccessToken()
        if not access_token:
            return

        central_ci_project_mr_options = {}
        if self.manifest.push_options:
            central_ci_project_mr_options = self.manifest.push_options.fetch_central_ci_project_mr_options()

        # 确保 assignee_id 是 user_id 而不是 username
        assignee_id = GitlabCentralCiHelper(self.manifest).GetUserIdByUsername(
            central_ci_project_mr_options.get("assignee_id")
        )

        for topic_name in topics:
            source_branch_name = f"temp-branch-for-topic-{topic_name.replace('topic::', '')}"
            target_branch = "main"
            self.gitlab_api.CreateBranch(
                token=access_token,
                project_path=self.ci_project_path,
                branch_name=source_branch_name,
                ref=target_branch,
            )

            title = central_ci_project_mr_options.get("title") or f"Auto MR for topic `{topic_name}`"
            if (self.manifest.mr_title_suffix and self.manifest.mr_title_suffix.central_ci_project):
                title += f" {self.manifest.mr_title_suffix.central_ci_project}"

            mr_web_url: str = self.gitlab_api.CreateMR(
                token=access_token,
                project_path=self.ci_project_path,
                source_branch=source_branch_name,
                target_branch=target_branch,
                title=title,
                description=central_ci_project_mr_options.get("description") or (
                    "此 MR 由 Mono Client 自动创建，用于在当前仓库操作 Merge all。\n\n"
                    "由于不包含实际代码改动，创建后会立即自动关闭，以避免影响其他项目的代码合并。"
                ),
                labels=[topic_name] + (central_ci_project_mr_options.get("labels") or []),
                assignee_id=assignee_id,
                squash=central_ci_project_mr_options.get("squash") or False,
            )
            is_success = bool(mr_web_url)
            if is_success:
                print(f"✅ Created MR: {mr_web_url} ({topic_name})")
                mr_iid = mr_web_url.split("/")[-1]
                # 创建后立刻关闭 MR，因为此 MR 没有 Commit，会导致 "Merge all" 不能启用
                self.gitlab_api.CloseMR(
                    token=access_token,
                    project_path=self.ci_project_path,
                    merge_request_iid=mr_iid,
                )
            else:
                print(f"❌ Failed to create MR for topic `{topic_name}`")

    def _GetAccessToken(self) -> str:
        access_token: str = self.manifest_project.config.GetString(
            self.access_token_config_key
        )
        if not access_token:
            prompt = (
                "Personal Access Token is required for central ci project operations.\n"
                "Documentation: https://docs.gitlab.cn/jh/user/profile/personal_access_tokens.html\n"
                "Please enter your Token (Press Enter to skip): "
            )
            access_token = input(prompt).strip()

        while access_token and not self.gitlab_api.AccessTokenIsValid(
            access_token
        ):
            prompt = (
                "Your Personal Access Token is unavailable (expired or deleted).\n"
                "Please enter your new Token (Press Enter to skip): "
            )
            access_token = input(prompt).strip()

        # NOTE: Even if the user enters a null value, we save it.
        self.manifest_project.config.SetString(
            self.access_token_config_key, access_token or None
        )
        return access_token

    def _GetTopicsFromGitLabMRs(self, project_path: str, source_branch: str) -> List[str]:
        access_token = self._GetAccessToken()
        if not access_token:
            return

        labels = self.gitlab_api.GetLabelsOfMRs(
            token=access_token,
            project_path=project_path,
            source_branch=source_branch,
        )
        return [label for label in labels if label.startswith("topic::")]
    
    def GetUserIdByUsername(self, username: str) -> Optional[int]:
        if not username:
            return None

        if username.isdigit():
            return int(username)

        access_token = self._GetAccessToken()
        if not access_token:
            return None

        user_info = self.gitlab_api.GetUser(token=access_token, username=username)
        if user_info:
            return user_info.get("id")
        return None


class Upload(InteractiveCommand):
    COMMON = True
    helpSummary = "Upload changes for code review"
    helpUsage = """
%prog [--re --cc] [<project>]...
"""
    helpDescription = """
The '%prog' command is used to send changes to the GitLab.  It
searches for topic branches in local projects that have not yet
been published for review.  If multiple topic branches are found,
'%prog' opens an editor to allow the user to select which branches
to upload.

'%prog' searches for uploadable changes in all projects listed at
the command line.  Projects can be specified either by name, or by
a relative or absolute path to the project's local directory. If no
projects are specified, '%prog' will search for uploadable changes
in all projects listed in the manifest.

# Configuration

review.URL.autoupload:

To disable the "Upload ... (y/N)?" prompt, you can set a per-project
or global Git configuration option.  If review.URL.autoupload is set
to "true" then mono will assume you always answer "y" at the prompt,
and will not prompt you further.  If it is set to "false" then mono
will assume you always answer "n", and will abort.

The URL must match the review URL listed in the manifest XML file,
or in the .git/config within the project.  For example:

  [remote "origin"]
    url = git://git.example.com/project.git
    review = http://review.example.com/

  [review "http://review.example.com/"]
    autoupload = true
    autocopy = johndoe@company.com,my-team-alias@company.com

review.URL.uploadwarningthreshold:

Mono will warn you if you are attempting to upload a large number
of commits in one or more branches. By default, the threshold
is five commits. This option allows you to override the warning
threshold to a different value.
"""
    PARALLEL_JOBS = DEFAULT_LOCAL_JOBS

    def _Options(self, p):
        p.add_option(
            "-t",
            dest="auto_topic",
            action="store_true",
            help="send local branch name to Gerrit Code Review",
        )
        p.add_option(
            "--hashtag",
            "--ht",
            dest="hashtags",
            action="append",
            default=[],
            help="add hashtags (comma delimited) to the review",
        )
        p.add_option(
            "--hashtag-branch",
            "--htb",
            action="store_true",
            help="add local branch name as a hashtag",
        )
        p.add_option(
            "-l",
            "--label",
            dest="labels",
            action="append",
            default=[],
            help="add a label when uploading",
        )
        p.add_option(
            "--re",
            "--reviewers",
            type="string",
            action="append",
            dest="reviewers",
            help="request reviews from these people",
        )
        p.add_option(
            "--cc",
            type="string",
            action="append",
            dest="cc",
            help="also send email to these email addresses",
        )
        p.add_option(
            "--br",
            "--branch",
            type="string",
            action="store",
            dest="branch",
            help="(local) branch to upload",
        )
        p.add_option(
            "-c",
            "--current-branch",
            dest="current_branch",
            action="store_true",
            help="upload current git branch",
        )
        p.add_option(
            "--no-current-branch",
            dest="current_branch",
            action="store_false",
            help="upload all git branches",
        )
        # Turn this into a warning & remove this someday.
        p.add_option(
            "--cbr",
            dest="current_branch",
            action="store_true",
            help=optparse.SUPPRESS_HELP,
        )
        p.add_option(
            "--ne",
            "--no-emails",
            action="store_false",
            dest="notify",
            default=True,
            help="do not send e-mails on upload",
        )
        p.add_option(
            "-p",
            "--private",
            action="store_true",
            dest="private",
            default=False,
            help="upload as a private change (deprecated; use --wip)",
        )
        p.add_option(
            "-w",
            "--wip",
            "--draft",
            action="store_true",
            dest="wip",
            default=False,
            help="upload as a work-in-progress(draft) merge request",
        )
        p.add_option(
            "-r",
            "--ready",
            action="store_true",
            default=False,
            help="mark change as ready (clears work-in-progress setting)",
        )
        p.add_option(
            "-o",
            "--push-option",
            type="string",
            action="append",
            dest="push_options",
            default=[],
            help="additional push options to transmit (e.g., -o topic=your-topic-name)",
        )
        p.add_option(
            "-D",
            "--destination",
            "--dest",
            type="string",
            action="store",
            dest="dest_branch",
            metavar="BRANCH",
            help="submit for review on this target branch",
        )
        p.add_option(
            "-n",
            "--dry-run",
            dest="dryrun",
            default=False,
            action="store_true",
            help="do everything except actually upload the CL",
        )
        p.add_option(
            "-y",
            "--yes",
            default=False,
            action="store_true",
            help="answer yes to all safe prompts",
        )
        p.add_option(
            "--ignore-untracked-files",
            action="store_true",
            default=False,
            help="ignore untracked files in the working copy",
        )
        p.add_option(
            "--no-ignore-untracked-files",
            dest="ignore_untracked_files",
            action="store_false",
            help="always ask about untracked files in the working copy",
        )
        p.add_option(
            "--no-cert-checks",
            dest="validate_certs",
            action="store_false",
            default=True,
            help="disable verifying ssl certs (unsafe)",
        )
        RepoHook.AddOptionGroup(p, "pre-upload")

    def _SingleBranch(self, opt, branch, people):
        project = branch.project
        name = branch.name
        remote = project.GetBranch(name).remote

        key = "review.%s.autoupload" % remote.review
        answer = project.config.GetBoolean(key)

        if answer is False:
            _die("upload blocked by %s = false" % key)

        if answer is None:
            date = branch.date
            commit_list = branch.commits

            destination = (
                opt.dest_branch or project.dest_branch or project.revisionExpr
            )
            print(
                "Upload project %s/ to remote branch %s%s:"
                % (
                    project.RelPath(local=opt.this_manifest_only),
                    destination,
                    " (private)" if opt.private else "",
                )
            )
            print(
                "  branch %s (%2d commit%s, %s):"
                % (
                    name,
                    len(commit_list),
                    len(commit_list) != 1 and "s" or "",
                    date,
                )
            )
            for commit in commit_list:
                print("         %s" % commit)

            print("to %s (y/N)? " % remote.url, end="", flush=True)
            if opt.yes:
                print("<--yes>")
                answer = True
            else:
                answer = sys.stdin.readline().strip().lower()
                answer = answer in ("y", "yes", "1", "true", "t")
            if not answer:
                _die("upload aborted by user")

        # Perform some basic safety checks prior to uploading.
        if not opt.yes and not _VerifyPendingCommits([branch]):
            _die("upload aborted by user")

        self._UploadAndReport(opt, [branch], people)

    def _AbandonedOptDests(self):
        return (
            "auto_topic",
            "hashtags",
            "hashtag_branch",
            "labels",
            "reviewers",
            "cc",
            "notify",
            "private",
            "ready",
            "dest_branch",
            "validate_certs",
        )

    def _MultipleBranches(self, opt, pending, people):
        projects = {}
        branches = {}

        script = []
        script.append("# Uncomment the branches to upload:")
        for project, avail in pending:
            project_path = project.RelPath(local=opt.this_manifest_only)
            script.append("#")
            script.append(f"# project {project_path}/:")

            b = {}
            for branch in avail:
                if branch is None:
                    continue
                name = branch.name
                date = branch.date
                commit_list = branch.commits

                if b:
                    script.append("#")
                destination = (
                    opt.dest_branch
                    or project.dest_branch
                    or project.revisionExpr
                )
                script.append(
                    "#  branch %s (%2d commit%s, %s) to remote branch %s:"
                    % (
                        name,
                        len(commit_list),
                        len(commit_list) != 1 and "s" or "",
                        date,
                        destination,
                    )
                )
                for commit in commit_list:
                    script.append("#         %s" % commit)
                b[name] = branch

            projects[project_path] = project
            branches[project_path] = b
        script.append("")

        script = Editor.EditString("\n".join(script)).split("\n")

        project_re = re.compile(r"^#?\s*project\s*([^\s]+)/:$")
        branch_re = re.compile(r"^\s*branch\s*([^\s(]+)\s*\(.*")

        project = None
        todo = []

        for line in script:
            m = project_re.match(line)
            if m:
                name = m.group(1)
                project = projects.get(name)
                if not project:
                    _die("project %s not available for upload", name)
                continue

            m = branch_re.match(line)
            if m:
                name = m.group(1)
                if not project:
                    _die("project for branch %s not in script", name)
                project_path = project.RelPath(local=opt.this_manifest_only)
                branch = branches[project_path].get(name)
                if not branch:
                    _die("branch %s not in %s", name, project_path)
                todo.append(branch)
        if not todo:
            _die("nothing uncommented for upload")

        # Perform some basic safety checks prior to uploading.
        if not opt.yes and not _VerifyPendingCommits(todo):
            _die("upload aborted by user")

        self._UploadAndReport(opt, todo, people)

    def _AppendAutoList(self, branch, people):
        """
        Appends the list of reviewers in the git project's config.
        Appends the list of users in the CC list in the git project's config if
        a non-empty reviewer list was found.
        """
        name = branch.name
        project = branch.project

        key = "review.%s.autoreviewer" % project.GetBranch(name).remote.review
        raw_list = project.config.GetString(key)
        if raw_list is not None:
            people[0].extend([entry.strip() for entry in raw_list.split(",")])

        key = "review.%s.autocopy" % project.GetBranch(name).remote.review
        raw_list = project.config.GetString(key)
        if raw_list is not None and len(people[0]) > 0:
            people[1].extend([entry.strip() for entry in raw_list.split(",")])

    def _FindGerritChange(self, branch):
        last_pub = branch.project.WasPublished(branch.name)
        if last_pub is None:
            return ""

        refs = branch.GetPublishedRefs()
        try:
            # refs/changes/XYZ/N --> XYZ
            return refs.get(last_pub).split("/")[-2]
        except (AttributeError, IndexError):
            return ""

    def _UploadAndReport(
        self, opt, todo: List[ReviewableBranch], original_people
    ):
        have_errors = False
        for branch in todo:
            try:
                people = copy.deepcopy(original_people)
                self._AppendAutoList(branch, people)

                # Check if there are local changes that may have been forgotten.
                changes = branch.project.UncommitedFiles()
                if opt.ignore_untracked_files:
                    untracked = set(branch.project.UntrackedFiles())
                    changes = [x for x in changes if x not in untracked]

                if changes:
                    key = "review.%s.autoupload" % branch.project.remote.review
                    answer = branch.project.config.GetBoolean(key)

                    # If they want to auto upload, let's not ask because it
                    # could be automated.
                    if answer is None:
                        print()
                        print(
                            "Uncommitted changes in %s (did you forget to "
                            "amend?):" % branch.project.name
                        )
                        print("\n".join(changes))
                        print("Continue uploading? (y/N) ", end="", flush=True)
                        if opt.yes:
                            print("<--yes>")
                            a = "yes"
                        else:
                            a = sys.stdin.readline().strip().lower()
                        if a not in ("y", "yes", "t", "true", "on"):
                            print("skipping upload", file=sys.stderr)
                            branch.uploaded = False
                            branch.error = "User aborted"
                            continue

                # Check if topic branches should be sent to the server during
                # upload.
                if opt.auto_topic is not True:
                    key = "review.%s.uploadtopic" % branch.project.remote.review
                    opt.auto_topic = branch.project.config.GetBoolean(key)

                def _ExpandCommaList(value):
                    """Split |value| up into comma delimited entries."""
                    if not value:
                        return
                    for ret in value.split(","):
                        ret = ret.strip()
                        if ret:
                            yield ret

                # Check if hashtags should be included.
                key = "review.%s.uploadhashtags" % branch.project.remote.review
                hashtags = set(
                    _ExpandCommaList(branch.project.config.GetString(key))
                )
                for tag in opt.hashtags:
                    hashtags.update(_ExpandCommaList(tag))
                if opt.hashtag_branch:
                    hashtags.add(branch.name)

                # Check if labels should be included.
                key = "review.%s.uploadlabels" % branch.project.remote.review
                labels = set(
                    _ExpandCommaList(branch.project.config.GetString(key))
                )
                for label in opt.labels:
                    labels.update(_ExpandCommaList(label))

                # Handle e-mail notifications.
                if opt.notify is False:
                    notify = "NONE"
                else:
                    key = (
                        "review.%s.uploadnotify" % branch.project.remote.review
                    )
                    notify = branch.project.config.GetString(key)

                destination = opt.dest_branch or branch.project.dest_branch

                if branch.project.dest_branch and not opt.dest_branch:
                    merge_branch = self._GetMergeBranch(
                        branch.project, local_branch=branch.name
                    )

                    full_dest = destination
                    if not full_dest.startswith(R_HEADS):
                        full_dest = R_HEADS + full_dest

                    # If the merge branch of the local branch is different from
                    # the project's revision AND destination, this might not be
                    # intentional.
                    if (
                        merge_branch
                        and merge_branch != branch.project.revisionExpr
                        and merge_branch != full_dest
                    ):
                        print(
                            f"For local branch {branch.name}: merge branch "
                            f"{merge_branch} does not match destination branch "
                            f"{destination}"
                        )
                        print("skipping upload.")
                        print(
                            f"Please use `--destination {destination}` if this "
                            "is intentional"
                        )
                        branch.uploaded = False
                        continue

                branch.UploadForReview(
                    people,
                    dryrun=opt.dryrun,
                    auto_topic=opt.auto_topic,
                    hashtags=hashtags,
                    labels=labels,
                    private=opt.private,
                    notify=notify,
                    wip=opt.wip,
                    ready=opt.ready,
                    dest_branch=destination,
                    validate_certs=opt.validate_certs,
                    push_options=opt.push_options,
                )

                branch.uploaded = True
            except UploadError as e:
                self.git_event_log.ErrorEvent(f"upload error: {e}")
                branch.error = e
                branch.uploaded = False
                have_errors = True

        print(file=sys.stderr)
        print("-" * 70, file=sys.stderr)

        if have_errors:
            for branch in todo:
                if not branch.uploaded:
                    if len(str(branch.error)) <= 30:
                        fmt = " (%s)"
                    else:
                        fmt = "\n       (%s)"
                    print(
                        ("[FAILED] %-15s %-15s" + fmt)
                        % (
                            branch.project.RelPath(local=opt.this_manifest_only)
                            + "/",
                            branch.name,
                            str(branch.error),
                        ),
                        file=sys.stderr,
                    )
            print()

        for branch in todo:
            if branch.uploaded:
                print(
                    "✅ %-15s %s"
                    % (
                        branch.project.RelPath(local=opt.this_manifest_only)
                        + "/",
                        branch.name,
                    ),
                    file=sys.stderr,
                )

        if have_errors:
            sys.exit(1)

        if not opt.dryrun:
            gitlab_central_ci_helper = GitlabCentralCiHelper(self.manifest)

            # 自动创建 central ci project MR 后，为什么还需要手动触发 Pipeline？
            # 因为 MR 自己触发的 Pipeline 无法写入我们需要的 CI Variables。
            if self.manifest.default.mono_upload_create_mr_for_central_ci_project:
                print("\nCreating central ci project MR...")
                gitlab_central_ci_helper.CreateMRForCentralCiProject(todo)
            if self.manifest.default.enable_central_ci_pipeline:
                print("\nTriggering central ci pipeline...")
                gitlab_central_ci_helper.TriggerPipelines(todo)

    def _GetMergeBranch(self, project, local_branch=None):
        if local_branch is None:
            p = GitCommand(
                project,
                ["rev-parse", "--abbrev-ref", "HEAD"],
                capture_stdout=True,
                capture_stderr=True,
            )
            p.Wait()
            local_branch = p.stdout.strip()
        p = GitCommand(
            project,
            ["config", "--get", "branch.%s.merge" % local_branch],
            capture_stdout=True,
            capture_stderr=True,
        )
        p.Wait()
        merge_branch = p.stdout.strip()
        return merge_branch

    @staticmethod
    def _GatherOne(opt, project):
        """Figure out the upload status for |project|."""
        if opt.current_branch:
            cbr = project.CurrentBranch
            up_branch = project.GetUploadableBranch(cbr)
            avail = [up_branch] if up_branch else None
        else:
            avail = project.GetUploadableBranches(opt.branch)
        return (project, avail)

    def Execute(self, opt, args):
        projects = self.GetProjects(
            args, all_manifests=not opt.this_manifest_only
        )

        def _ProcessResults(_pool, _out, results):
            pending = []
            for result in results:
                project, avail = result
                if avail is None:
                    print(
                        'mono: error: %s: Unable to upload branch "%s". '
                        "You might be able to fix the branch by running:\n"
                        "  git branch --set-upstream-to m/%s"
                        % (
                            project.RelPath(local=opt.this_manifest_only),
                            project.CurrentBranch,
                            project.manifest.branch,
                        ),
                        file=sys.stderr,
                    )
                elif avail:
                    pending.append(result)
            return pending

        pending = self.ExecuteInParallel(
            opt.jobs,
            functools.partial(self._GatherOne, opt),
            projects,
            callback=_ProcessResults,
        )

        if not pending:
            if opt.branch is None:
                print(
                    "mono: error: no branches ready for upload", file=sys.stderr
                )
            else:
                print(
                    'mono: error: no branches named "%s" ready for upload'
                    % (opt.branch,),
                    file=sys.stderr,
                )
            return 1

        manifests = {
            project.manifest.topdir: project.manifest
            for (project, available) in pending
        }
        ret = 0
        for manifest in manifests.values():
            pending_proj_names = [
                project.name
                for (project, available) in pending
                if project.manifest.topdir == manifest.topdir
            ]
            pending_worktrees = [
                project.worktree
                for (project, available) in pending
                if project.manifest.topdir == manifest.topdir
            ]
            hook = RepoHook.FromSubcmd(
                hook_type="pre-upload",
                manifest=manifest,
                opt=opt,
                abort_if_user_denies=True,
            )
            if not hook.Run(
                project_list=pending_proj_names, worktree_list=pending_worktrees
            ):
                ret = 1
        if ret:
            return ret

        reviewers = _SplitEmails(opt.reviewers) if opt.reviewers else []
        cc = _SplitEmails(opt.cc) if opt.cc else []
        people = (reviewers, cc)

        if len(pending) == 1 and len(pending[0][1]) == 1:
            self._SingleBranch(opt, pending[0][1][0], people)
        else:
            self._MultipleBranches(opt, pending, people)

# Copyright (C) 2019 The Android Open Source Project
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
#     53 54 62 100 101 102 103 104 105 106
#     107 108 109 110 111 112 113 114 115 116
#     117 118 119 120 121 122 123 124 125 126
#     127 128 129 130 131 132 133 134 135 136
#     137 138 139 140 141 142 143 144 145 146
#     147 148 149 150 151 152 153 154 155 156
#     157 158 159 160 161 162 163 164 165 166
#     167 168 169 170 171 172 173 174 175 176
#     177 178 179 180 181 182 183 184 185 186
#     187 188 189 190 191 192 193 194 195 196
#     197 198 199 296 297 298 299 300 301 302
#     303 304 305 306 307 308 309 310 311 312
#     313 314 315 316 317 318 319 320 321 322
#     323 569 570 571 684 685 686 687 688 689
#     690 691 692 693 694 695 696 697 698 699
#     700 701 702 703 704 705 706 707 708 709
#     710 711 712 713 714 715 716 717 718 719
#     720 721 722 723 724 725 726 727 728 729
#     730 731 732 733 734 735 736 737 738 739
#     740 741 742 743 744 745 746 747 748 749
#     750 751 752 753 754 755 756 757 758
#
# These modified lines apply to the `JIHU_LICENSE` file in the current repository.

"""Unittests for the project.py module."""

import contextlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
from typing import List

import error
import manifest_xml
import git_command
import git_config
import platform_utils
import project
from git_command import GitCommand


@contextlib.contextmanager
def TempGitTree():
    """Create a new empty git checkout for testing."""
    with tempfile.TemporaryDirectory(prefix="repo-tests") as tempdir:
        # Tests need to assume, that main is default branch at init,
        # which is not supported in config until 2.28.
        cmd = ["git", "init"]
        if git_command.git_require((2, 28, 0)):
            cmd += ["--initial-branch=main"]
        else:
            # Use template dir for init.
            templatedir = tempfile.mkdtemp(prefix=".test-template")
            with open(os.path.join(templatedir, "HEAD"), "w") as fp:
                fp.write("ref: refs/heads/main\n")
            cmd += ["--template", templatedir]
        subprocess.check_call(cmd, cwd=tempdir)
        yield tempdir


class FakeProject(object):
    """A fake for Project for basic functionality."""

    def __init__(self, worktree):
        self.worktree = worktree
        self.gitdir = os.path.join(worktree, ".git")
        self.name = "fakeproject"
        self.work_git = project.Project._GitGetByExec(
            self, bare=False, gitdir=self.gitdir
        )
        self.bare_git = project.Project._GitGetByExec(
            self, bare=True, gitdir=self.gitdir
        )
        self.config = git_config.GitConfig.ForRepository(gitdir=self.gitdir)


class ProjectTests(unittest.TestCase):
    def test_gitlab_push_options(self):
        merge_request_target_branch = "main"

        # Test basic functionality
        self.assertEqual(
            project.Project._GitlabMRCreationPushOptions(
                target_branch=merge_request_target_branch,
            ),
            [
                "merge_request.create",
                f"merge_request.target={merge_request_target_branch}",
                "merge_request.skip_mono_central_pipeline",
            ],
        )

        # Test with draft flag
        self.assertEqual(
            project.Project._GitlabMRCreationPushOptions(
                target_branch=merge_request_target_branch,
                draft=True,
            ),
            [
                "merge_request.create",
                f"merge_request.target={merge_request_target_branch}",
                "merge_request.skip_mono_central_pipeline",
                "merge_request.draft",
            ],
        )

        # Test title parameter with various scenarios
        test_cases = [
            ("Fix bug in authentication", 'merge_request.title=Fix bug in authentication'),
            ('Fix "critical" bug', 'merge_request.title=Fix \\"critical\\" bug'),
            ("Fix bug\nwith newlines", 'merge_request.title=Fix bug with newlines'),
            ("", None),  # Empty title should be ignored
            ("   \n\t   ", None),  # Whitespace-only title should be ignored
        ]
        
        for title, expected_title_option in test_cases:
            result = project.Project._GitlabMRCreationPushOptions(
                target_branch=merge_request_target_branch,
                title=title,
            )
            expected = [
                "merge_request.create",
                f"merge_request.target={merge_request_target_branch}",
                "merge_request.skip_mono_central_pipeline",
            ]
            if expected_title_option:
                expected.append(expected_title_option)
            self.assertEqual(result, expected)

        # Test all parameters combined
        self.assertEqual(
            project.Project._GitlabMRCreationPushOptions(
                target_branch=merge_request_target_branch,
                draft=True,
                title="Draft: Fix authentication bug",
            ),
            [
                "merge_request.create",
                f"merge_request.target={merge_request_target_branch}",
                "merge_request.skip_mono_central_pipeline",
                "merge_request.draft",
                'merge_request.title=Draft: Fix authentication bug',
            ],
        )

        self.assertEqual(
            project.Project._AdjustOptionFormatOfTopic([
                "option1",
                "option2",
                "topic=your-topic-name",
                "option3",
            ]),
            [
                "option1",
                "option2",
                "merge_request.label=topic::your-topic-name",
                "option3",
            ],
        )

        self.assertEqual(
            project.Project._AdjustOptionFormatOfTopic([
                "option1",
                "option2",
                "topic::your-topic-name",
                "option3",
            ]),
            [
                "option1",
                "option2",
                "merge_request.label=topic::your-topic-name",
                "option3",
            ],
        )


class ReviewableBranchTests(unittest.TestCase):
    """Check ReviewableBranch behavior."""

    def test_smoke(self):
        """A quick run through everything."""
        with TempGitTree() as tempdir:
            fakeproj = FakeProject(tempdir)

            # Generate some commits.
            with open(os.path.join(tempdir, "readme"), "w") as fp:
                fp.write("txt")
            fakeproj.work_git.add("readme")
            fakeproj.work_git.commit("-mAdd file")
            fakeproj.work_git.checkout("-b", "work")
            fakeproj.work_git.rm("-f", "readme")
            fakeproj.work_git.commit("-mDel file")

            # Start off with the normal details.
            rb = project.ReviewableBranch(
                fakeproj, fakeproj.config.GetBranch("work"), "main"
            )
            self.assertEqual("work", rb.name)
            self.assertEqual(1, len(rb.commits))
            self.assertIn("Del file", rb.commits[0])
            d = rb.unabbrev_commits
            self.assertEqual(1, len(d))
            short, long = next(iter(d.items()))
            self.assertTrue(long.startswith(short))
            self.assertTrue(rb.base_exists)
            # Hard to assert anything useful about this.
            self.assertTrue(rb.date)

            # Now delete the tracking branch!
            fakeproj.work_git.branch("-D", "main")
            rb = project.ReviewableBranch(
                fakeproj, fakeproj.config.GetBranch("work"), "main"
            )
            self.assertEqual(0, len(rb.commits))
            self.assertFalse(rb.base_exists)
            # Hard to assert anything useful about this.
            self.assertTrue(rb.date)


class CopyLinkTestCase(unittest.TestCase):
    """TestCase for stub repo client checkouts.

    It'll have a layout like this:
      tempdir/          # self.tempdir
        checkout/       # self.topdir
          git-project/  # self.worktree

    Attributes:
      tempdir: A dedicated temporary directory.
      worktree: The top of the repo client checkout.
      topdir: The top of a project checkout.
    """

    def setUp(self):
        self.tempdirobj = tempfile.TemporaryDirectory(prefix="repo_tests")
        self.tempdir = self.tempdirobj.name
        self.topdir = os.path.join(self.tempdir, "checkout")
        self.worktree = os.path.join(self.topdir, "git-project")
        os.makedirs(self.topdir)
        os.makedirs(self.worktree)

    def tearDown(self):
        self.tempdirobj.cleanup()

    @staticmethod
    def touch(path):
        with open(path, "w"):
            pass

    def assertExists(self, path, msg=None):
        """Make sure |path| exists."""
        if os.path.exists(path):
            return

        if msg is None:
            msg = ["path is missing: %s" % path]
            while path != "/":
                path = os.path.dirname(path)
                if not path:
                    # If we're given something like "foo", abort once we get to
                    # "".
                    break
                result = os.path.exists(path)
                msg.append("\tos.path.exists(%s): %s" % (path, result))
                if result:
                    msg.append("\tcontents: %r" % os.listdir(path))
                    break
            msg = "\n".join(msg)

        raise self.failureException(msg)


class ProjectRevisionExprTestCase(unittest.TestCase):
    def metaProjectArgs(self, tempdir) -> List:
        repodir = os.path.join(tempdir, ".repo")
        manifest_dir = os.path.join(repodir, "manifests")
        manifest_file = os.path.join(repodir, manifest_xml.MANIFEST_FILE_NAME)
        os.makedirs(manifest_dir)
        manifest = manifest_xml.XmlManifest(repodir, manifest_file)

        return [
            manifest,
            "test/manifest",
            os.path.join(tempdir, ".git"),
            tempdir,
        ]

    def test_revision_expr(self):
        with TempGitTree() as tempdir:
            init_args = self.metaProjectArgs(tempdir)

            meta_project = project.MetaProject(*init_args)
            repo_project = project.RepoProject(*init_args)
            manifest_project = project.ManifestProject(*init_args)

            self.assertEqual(meta_project.revisionExpr, "refs/heads/master")
            self.assertEqual(repo_project.revisionExpr, "refs/heads/main-jh")
            self.assertEqual(manifest_project.revisionExpr, "refs/heads/main")


class CopyFile(CopyLinkTestCase):
    """Check _CopyFile handling."""

    def CopyFile(self, src, dest):
        return project._CopyFile(self.worktree, src, self.topdir, dest)

    def test_basic(self):
        """Basic test of copying a file from a project to the toplevel."""
        src = os.path.join(self.worktree, "foo.txt")
        self.touch(src)
        cf = self.CopyFile("foo.txt", "foo")
        cf._Copy()
        self.assertExists(os.path.join(self.topdir, "foo"))

    def test_src_subdir(self):
        """Copy a file from a subdir of a project."""
        src = os.path.join(self.worktree, "bar", "foo.txt")
        os.makedirs(os.path.dirname(src))
        self.touch(src)
        cf = self.CopyFile("bar/foo.txt", "new.txt")
        cf._Copy()
        self.assertExists(os.path.join(self.topdir, "new.txt"))

    def test_dest_subdir(self):
        """Copy a file to a subdir of a checkout."""
        src = os.path.join(self.worktree, "foo.txt")
        self.touch(src)
        cf = self.CopyFile("foo.txt", "sub/dir/new.txt")
        self.assertFalse(os.path.exists(os.path.join(self.topdir, "sub")))
        cf._Copy()
        self.assertExists(os.path.join(self.topdir, "sub", "dir", "new.txt"))

    def test_update(self):
        """Make sure changed files get copied again."""
        src = os.path.join(self.worktree, "foo.txt")
        dest = os.path.join(self.topdir, "bar")
        with open(src, "w") as f:
            f.write("1st")
        cf = self.CopyFile("foo.txt", "bar")
        cf._Copy()
        self.assertExists(dest)
        with open(dest) as f:
            self.assertEqual(f.read(), "1st")

        with open(src, "w") as f:
            f.write("2nd!")
        cf._Copy()
        with open(dest) as f:
            self.assertEqual(f.read(), "2nd!")

    def test_src_block_symlink(self):
        """Do not allow reading from a symlinked path."""
        src = os.path.join(self.worktree, "foo.txt")
        sym = os.path.join(self.worktree, "sym")
        self.touch(src)
        platform_utils.symlink("foo.txt", sym)
        self.assertExists(sym)
        cf = self.CopyFile("sym", "foo")
        self.assertRaises(error.ManifestInvalidPathError, cf._Copy)

    def test_src_block_symlink_traversal(self):
        """Do not allow reading through a symlink dir."""
        realfile = os.path.join(self.tempdir, "file.txt")
        self.touch(realfile)
        src = os.path.join(self.worktree, "bar", "file.txt")
        platform_utils.symlink(self.tempdir, os.path.join(self.worktree, "bar"))
        self.assertExists(src)
        cf = self.CopyFile("bar/file.txt", "foo")
        self.assertRaises(error.ManifestInvalidPathError, cf._Copy)

    def test_src_block_copy_from_dir(self):
        """Do not allow copying from a directory."""
        src = os.path.join(self.worktree, "dir")
        os.makedirs(src)
        cf = self.CopyFile("dir", "foo")
        self.assertRaises(error.ManifestInvalidPathError, cf._Copy)

    def test_dest_block_symlink(self):
        """Do not allow writing to a symlink."""
        src = os.path.join(self.worktree, "foo.txt")
        self.touch(src)
        platform_utils.symlink("dest", os.path.join(self.topdir, "sym"))
        cf = self.CopyFile("foo.txt", "sym")
        self.assertRaises(error.ManifestInvalidPathError, cf._Copy)

    def test_dest_block_symlink_traversal(self):
        """Do not allow writing through a symlink dir."""
        src = os.path.join(self.worktree, "foo.txt")
        self.touch(src)
        platform_utils.symlink(
            tempfile.gettempdir(), os.path.join(self.topdir, "sym")
        )
        cf = self.CopyFile("foo.txt", "sym/foo.txt")
        self.assertRaises(error.ManifestInvalidPathError, cf._Copy)

    def test_src_block_copy_to_dir(self):
        """Do not allow copying to a directory."""
        src = os.path.join(self.worktree, "foo.txt")
        self.touch(src)
        os.makedirs(os.path.join(self.topdir, "dir"))
        cf = self.CopyFile("foo.txt", "dir")
        self.assertRaises(error.ManifestInvalidPathError, cf._Copy)


class LinkFile(CopyLinkTestCase):
    """Check _LinkFile handling."""

    def LinkFile(self, src, dest):
        return project._LinkFile(self.worktree, src, self.topdir, dest)

    def test_basic(self):
        """Basic test of linking a file from a project into the toplevel."""
        src = os.path.join(self.worktree, "foo.txt")
        self.touch(src)
        lf = self.LinkFile("foo.txt", "foo")
        lf._Link()
        dest = os.path.join(self.topdir, "foo")
        self.assertExists(dest)
        self.assertTrue(os.path.islink(dest))
        self.assertEqual(
            os.path.join("git-project", "foo.txt"), os.readlink(dest)
        )

    def test_src_subdir(self):
        """Link to a file in a subdir of a project."""
        src = os.path.join(self.worktree, "bar", "foo.txt")
        os.makedirs(os.path.dirname(src))
        self.touch(src)
        lf = self.LinkFile("bar/foo.txt", "foo")
        lf._Link()
        self.assertExists(os.path.join(self.topdir, "foo"))

    def test_src_self(self):
        """Link to the project itself."""
        dest = os.path.join(self.topdir, "foo", "bar")
        lf = self.LinkFile(".", "foo/bar")
        lf._Link()
        self.assertExists(dest)
        self.assertEqual(os.path.join("..", "git-project"), os.readlink(dest))

    def test_dest_subdir(self):
        """Link a file to a subdir of a checkout."""
        src = os.path.join(self.worktree, "foo.txt")
        self.touch(src)
        lf = self.LinkFile("foo.txt", "sub/dir/foo/bar")
        self.assertFalse(os.path.exists(os.path.join(self.topdir, "sub")))
        lf._Link()
        self.assertExists(os.path.join(self.topdir, "sub", "dir", "foo", "bar"))

    def test_src_block_relative(self):
        """Do not allow relative symlinks."""
        BAD_SOURCES = (
            "./",
            "..",
            "../",
            "foo/.",
            "foo/./bar",
            "foo/..",
            "foo/../foo",
        )
        for src in BAD_SOURCES:
            lf = self.LinkFile(src, "foo")
            self.assertRaises(error.ManifestInvalidPathError, lf._Link)

    def test_update(self):
        """Make sure changed targets get updated."""
        dest = os.path.join(self.topdir, "sym")

        src = os.path.join(self.worktree, "foo.txt")
        self.touch(src)
        lf = self.LinkFile("foo.txt", "sym")
        lf._Link()
        self.assertEqual(
            os.path.join("git-project", "foo.txt"), os.readlink(dest)
        )

        # Point the symlink somewhere else.
        os.unlink(dest)
        platform_utils.symlink(self.tempdir, dest)
        lf._Link()
        self.assertEqual(
            os.path.join("git-project", "foo.txt"), os.readlink(dest)
        )


class MigrateWorkTreeTests(unittest.TestCase):
    """Check _MigrateOldWorkTreeGitDir handling."""

    _SYMLINKS = {
        "config",
        "description",
        "hooks",
        "info",
        "logs",
        "objects",
        "packed-refs",
        "refs",
        "rr-cache",
        "shallow",
        "svn",
    }
    _FILES = {
        "COMMIT_EDITMSG",
        "FETCH_HEAD",
        "HEAD",
        "index",
        "ORIG_HEAD",
        "unknown-file-should-be-migrated",
    }
    _CLEAN_FILES = {
        "a-vim-temp-file~",
        "#an-emacs-temp-file#",
    }

    @classmethod
    @contextlib.contextmanager
    def _simple_layout(cls):
        """Create a simple repo client checkout to test against."""
        with tempfile.TemporaryDirectory() as tempdir:
            tempdir = Path(tempdir)

            gitdir = tempdir / ".repo/projects/src/test.git"
            gitdir.mkdir(parents=True)
            cmd = ["git", "init", "--bare", str(gitdir)]
            subprocess.check_call(cmd)

            dotgit = tempdir / "src/test/.git"
            dotgit.mkdir(parents=True)
            for name in cls._SYMLINKS:
                (dotgit / name).symlink_to(
                    f"../../../.repo/projects/src/test.git/{name}"
                )
            for name in cls._FILES | cls._CLEAN_FILES:
                (dotgit / name).write_text(name)

            yield tempdir

    def test_standard(self):
        """Migrate a standard checkout that we expect."""
        with self._simple_layout() as tempdir:
            dotgit = tempdir / "src/test/.git"
            project.Project._MigrateOldWorkTreeGitDir(str(dotgit))

            # Make sure the dir was transformed into a symlink.
            self.assertTrue(dotgit.is_symlink())
            # Check that the symlink points to a path ending with the expected target
            link_target = os.readlink(str(dotgit))
            self.assertTrue(link_target.endswith(".repo/projects/src/test.git"))

            # Make sure files were moved over.
            gitdir = tempdir / ".repo/projects/src/test.git"
            for name in self._FILES:
                self.assertEqual(name, (gitdir / name).read_text())
            # Make sure files were removed.
            for name in self._CLEAN_FILES:
                self.assertFalse((gitdir / name).exists())

    def test_unknown(self):
        """A checkout with unknown files should abort."""
        with self._simple_layout() as tempdir:
            dotgit = tempdir / "src/test/.git"
            (tempdir / ".repo/projects/src/test.git/random-file").write_text(
                "one"
            )
            (dotgit / "random-file").write_text("two")
            with self.assertRaises(error.GitError):
                project.Project._MigrateOldWorkTreeGitDir(str(dotgit))

            # Make sure no content was actually changed.
            self.assertTrue(dotgit.is_dir())
            for name in self._FILES:
                self.assertTrue((dotgit / name).is_file())
            for name in self._CLEAN_FILES:
                self.assertTrue((dotgit / name).is_file())
            for name in self._SYMLINKS:
                self.assertTrue((dotgit / name).is_symlink())


class ManifestPropertiesFetchedCorrectly(unittest.TestCase):
    """Ensure properties are fetched properly."""

    def setUpManifest(self, tempdir):
        repodir = os.path.join(tempdir, ".repo")
        manifest_dir = os.path.join(repodir, "manifests")
        manifest_file = os.path.join(repodir, manifest_xml.MANIFEST_FILE_NAME)
        os.mkdir(repodir)
        os.mkdir(manifest_dir)
        manifest = manifest_xml.XmlManifest(repodir, manifest_file)

        return project.ManifestProject(
            manifest, "test/manifest", os.path.join(tempdir, ".git"), tempdir
        )

    def test_manifest_config_properties(self):
        """Test we are fetching the manifest config properties correctly."""

        with TempGitTree() as tempdir:
            fakeproj = self.setUpManifest(tempdir)

            # Set property using the expected Set method, then ensure
            # the porperty functions are using the correct Get methods.
            fakeproj.config.SetString(
                "manifest.standalone", "https://chicken/manifest.git"
            )
            self.assertEqual(
                fakeproj.standalone_manifest_url, "https://chicken/manifest.git"
            )

            fakeproj.config.SetString(
                "manifest.groups", "test-group, admin-group"
            )
            self.assertEqual(
                fakeproj.manifest_groups, "test-group, admin-group"
            )

            fakeproj.config.SetString("repo.reference", "mirror/ref")
            self.assertEqual(fakeproj.reference, "mirror/ref")

            fakeproj.config.SetBoolean("repo.dissociate", False)
            self.assertFalse(fakeproj.dissociate)

            fakeproj.config.SetBoolean("repo.archive", False)
            self.assertFalse(fakeproj.archive)

            fakeproj.config.SetBoolean("repo.mirror", False)
            self.assertFalse(fakeproj.mirror)

            fakeproj.config.SetBoolean("repo.worktree", False)
            self.assertFalse(fakeproj.use_worktree)

            fakeproj.config.SetBoolean("repo.clonebundle", False)
            self.assertFalse(fakeproj.clone_bundle)

            fakeproj.config.SetBoolean("repo.submodules", False)
            self.assertFalse(fakeproj.submodules)

            fakeproj.config.SetBoolean("repo.git-lfs", False)
            self.assertFalse(fakeproj.git_lfs)

            fakeproj.config.SetBoolean("repo.superproject", False)
            self.assertFalse(fakeproj.use_superproject)

            fakeproj.config.SetBoolean("repo.partialclone", False)
            self.assertFalse(fakeproj.partial_clone)

            fakeproj.config.SetString("repo.depth", "48")
            self.assertEqual(fakeproj.depth, "48")

            fakeproj.config.SetString("repo.clonefilter", "blob:limit=10M")
            self.assertEqual(fakeproj.clone_filter, "blob:limit=10M")

            fakeproj.config.SetString(
                "repo.partialcloneexclude", "third_party/big_repo"
            )
            self.assertEqual(
                fakeproj.partial_clone_exclude, "third_party/big_repo"
            )

            fakeproj.config.SetString("manifest.platform", "auto")
            self.assertEqual(fakeproj.manifest_platform, "auto")


class ProjectTest(ManifestPropertiesFetchedCorrectly):
    def test_start_branch(self):
        """
        When the branch created is exist in remote,
        use the remote branch directly instead of creating a new branch.
        """
        with TempGitTree() as tempdir:
            project = self.setUpManifest(tempdir)
            self._setFakeRemoteBranch(project.bare_git._gitdir)

            with mock.patch.object(
                GitCommand,
                "Wait",
                return_value=1,
            ), mock.patch.object(
                GitCommand,
                "__init__",
                return_value=None,
            ) as mock_git_command:
                project.StartBranch("remote_branch")
                mock_git_command.assert_called_once_with(
                    project, ["checkout", "-q", "remote_branch", "--"]
                )

    def _setFakeRemoteBranch(self, gitDir: str) -> None:
        branch_name = "remote_branch"
        branch_sha = "4a24ee8ed1218a9c06db30fe294fc0b0f6fd1a77"

        with open(os.path.join(gitDir, "packed-refs"), "w") as f:
            f.write(f"{branch_sha} refs/remotes/origin/{branch_name}\n")

    def test_root_group(self):
        testcases = {
            "http://jihulab.com/rootgroup/subgroup/repo1.git": "rootgroup",
            "https://jihulab.com/rootgroup/subgroup/repo1.git": "rootgroup",
            "ssh://jihulab.com:29418/rootgroup/subgroup/repo1.git": "rootgroup",
            "git@jihulab.com:rootgroup/subgroup/repo1.git": "rootgroup",
            "http://jihulab.com/jihulab/subgroup/repo1.git": "jihulab",
            "https://jihulab.com/jihulab/subgroup/repo1.git": "jihulab",
            "git@jihulab.com:jihulab/subgroup/repo1.git": "jihulab",
            "http://aaaaaa.cam/a/subgroup/repo1.git": "a",
            "https://aaaaaa.cam/a/subgroup/repo1.git": "a",
            "git@aaaaaa.cam:a/subgroup/repo1.git": "a",
        }
        with TempGitTree() as tempdir:
            project = self.setUpManifest(tempdir)

            for url, root_group in testcases.items():
                project.remote.url = url
                self.assertEqual(project.RootGroup, root_group)
    
    def test_project_path(self):
        testcases = {
            "http://jihulab.com/rootgroup/subgroup/repo1": "rootgroup/subgroup/repo1",
            "https://jihulab.com/rootgroup/subgroup/repo1": "rootgroup/subgroup/repo1",
            "ssh://jihulab.com:29418/rootgroup/subgroup/repo1": "rootgroup/subgroup/repo1",
            "http://jihulab.com/rootgroup/subgroup/repo1.git": "rootgroup/subgroup/repo1",
            "https://jihulab.com/rootgroup/subgroup/repo1.git": "rootgroup/subgroup/repo1",
            "ssh://jihulab.com:29418/rootgroup/subgroup/repo1.git": "rootgroup/subgroup/repo1",
            "git@jihulab.com:rootgroup/subgroup/repo1": "rootgroup/subgroup/repo1",
            "http://jihulab.com/jihulab/subgroup/repo1": "jihulab/subgroup/repo1",
            "https://jihulab.com/jihulab/subgroup/repo1": "jihulab/subgroup/repo1",
            "git@jihulab.com:jihulab/subgroup/repo1": "jihulab/subgroup/repo1",
            "http://aaaaaa.cam/a/subgaroup/repao1": "a/subgaroup/repao1",
            "https://aaaaaa.cam/a/subgaroup/repao1": "a/subgaroup/repao1",
            "git@aaaaaa.cam:a/subgroup/repo1": "a/subgroup/repo1",
        }
        with TempGitTree() as tempdir:
            project = self.setUpManifest(tempdir)

            for url, gitlab_path in testcases.items():
                project.remote.url = url
                self.assertEqual(project.GitlabPath, gitlab_path)

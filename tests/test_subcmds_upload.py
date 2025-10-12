"""Unittests for the subcmds/upload.py module."""

from unittest import mock
import unittest

from subcmds import upload
from manifest_xml import XmlManifest
from project import Project, ReviewableBranch
from git_command import GitCommand
from tests.test_manifest_xml import ManifestParseTestCase
from tests import test_manifest_xml


AUTO_MR_DESCRIPTION = "此 MR 由 Mono Client 自动创建，用于在当前仓库操作 Merge all。\n\n由于不包含实际代码改动，创建后会立即自动关闭，以避免影响其他项目的代码合并。"

class GitlabCentralCiHelperTest(ManifestParseTestCase):
    def test_init(self):
        helper = self.helper()

        self.assertEqual(
            helper.access_token_config_key,
            "manifest.gitlab-personal-access-token",
        )
        self.assertEqual(helper.gitlab_api.domain, "example.com")
        self.assertEqual(helper.gitlab_api.https, True)
        self.assertEqual(
            helper.ci_project_path, "test-mono/monorepo-ci-project"
        )

    def test_trigger_pipeline(self):
        helper = self.helper()

        with mock.patch.object(
            helper, "_GetAccessToken", return_value="a-token"
        ), mock.patch.object(
            helper.gitlab_api, "TriggerPipeline"
        ) as mock_trigger_pipeline:
            helper.TriggerPipeline("topic::feature1")
            mock_trigger_pipeline.assert_called_once_with(
                token="a-token",
                project_path="test-mono/monorepo-ci-project",
                branch="main",
                variables={
                    "MONOREPO_TOPIC_LABEL": "topic::feature1",
                    "MANIFEST_FILE": "",
                },
            )

    def test_trigger_pipeline_with_central_ci_pipeline_must_success(self):
        """Test TriggerPipeline adds CENTRAL_CI_PIPELINE_MUST_SUCCESS variable when configured."""
        # Create manifest with central-ci-pipeline-must-success=true
        manifest = self.getXmlManifest(
            """
            <manifest>
                <remote name="default-remote" fetch="https://example.com/test-mono" />
                <default
                    remote="default-remote"
                    revision="refs/heads/main"
                    gitlab-url="https://example.com"
                    enable-central-ci-pipeline="true"
                    central-ci-pipeline-must-success="true"/>
                <project name="myproject" />
            </manifest>
            """
        )
        manifest.ToXml()
        helper = upload.GitlabCentralCiHelper(manifest=manifest)

        with mock.patch.object(
            helper, "_GetAccessToken", return_value="a-token"
        ), mock.patch.object(
            helper.gitlab_api, "TriggerPipeline"
        ) as mock_trigger_pipeline:
            helper.TriggerPipeline("topic::feature1")
            mock_trigger_pipeline.assert_called_once_with(
                token="a-token",
                project_path="test-mono/monorepo-ci-project",
                branch="main",
                variables={
                    "MONOREPO_TOPIC_LABEL": "topic::feature1",
                    "MANIFEST_FILE": "",
                    "CENTRAL_CI_PIPELINE_MUST_SUCCESS": "true",
                },
            )

    def test_get_access_token(self):
        helper = self.helper()

        def fakeAccessTokenIsValid(token: str) -> bool:
            return token == "valid-token"

        with mock.patch.object(
            helper.gitlab_api,
            "AccessTokenIsValid",
            side_effect=fakeAccessTokenIsValid,
        ):
            # Test: user inputs a empty token
            with mock.patch(
                "builtins.input",
                side_effect=[
                    "invalid-token1",
                    "invalid-token2",
                    "",
                    "will-not-input-me",
                ],
            ) as mock_input:
                self.assertEqual(helper._GetAccessToken(), "")
                self.assertEqual(mock_input.call_count, 3)
                self.assertEqual(
                    helper.manifest_project.config.GetString(
                        "manifest.gitlab-personal-access-token"
                    ),
                    None,
                )

            # Test: user inputs a valid token
            with mock.patch(
                "builtins.input", side_effect=["valid-token", "invalid-token2"]
            ) as mock_input:
                self.assertEqual(helper._GetAccessToken(), "valid-token")
                self.assertEqual(mock_input.call_count, 1)
                self.assertEqual(
                    helper.manifest_project.config.GetString(
                        "manifest.gitlab-personal-access-token"
                    ),
                    "valid-token",
                )

            # Test: exists a valid token in the config
            with mock.patch(
                "builtins.input", side_effect=["valid-token", "invalid-token2"]
            ) as mock_input:
                helper.manifest_project.config.SetString(
                    "manifest.gitlab-personal-access-token", "valid-token"
                )
                self.assertEqual(helper._GetAccessToken(), "valid-token")
                self.assertEqual(mock_input.call_count, 0)
                self.assertEqual(
                    helper.manifest_project.config.GetString(
                        "manifest.gitlab-personal-access-token"
                    ),
                    "valid-token",
                )

            # Test: exists a invalid token in the config
            with mock.patch(
                "builtins.input", side_effect=["invalid-token", "valid-token"]
            ) as mock_input:
                helper.manifest_project.config.SetString(
                    "manifest.gitlab-personal-access-token", "invalid-token"
                )
                self.assertEqual(helper._GetAccessToken(), "valid-token")
                self.assertEqual(mock_input.call_count, 2)
                self.assertEqual(
                    helper.manifest_project.config.GetString(
                        "manifest.gitlab-personal-access-token"
                    ),
                    "valid-token",
                )

    def manifest(self) -> XmlManifest:
        return self.getXmlManifest(
            """
            <manifest>
                <remote name="default-remote" fetch="https://example.com/test-mono" />
                <default
                    remote="default-remote"
                    revision="refs/heads/main"
                    gitlab-url="https://example.com"
                    enable-central-ci-pipeline="true"/>
                <project name="myproject" />
            </manifest>
            """
        )

    def helper(self) -> upload.GitlabCentralCiHelper:
        return upload.GitlabCentralCiHelper(manifest=self.manifest())


class UploadCommandTest(unittest.TestCase):
    """Tests for the Upload command Execute method."""

    def setUp(self):
        """Set up test fixtures."""
        self.upload_cmd = upload.Upload()
        
    @mock.patch('project.GitCommand')
    def test_upload_for_review_git_command_with_push_options(self, mock_git_command):
        """Test that UploadForReview calls GitCommand with correct push options."""
        # Mock the GitCommand instance
        mock_git_instance = mock.Mock()
        mock_git_instance.Wait.return_value = 0
        mock_git_command.return_value = mock_git_instance
        
        # Create a mock project with all necessary attributes
        mock_project = mock.Mock(spec=Project)
        mock_project.bare_git = mock.Mock()
        mock_project.bare_git.UpdateRef = mock.Mock()
        
        # Mock manifest.default.mono_upload_create_mr_for_business_projects
        mock_project.manifest = mock.Mock()
        mock_project.manifest.default = mock.Mock()
        mock_project.manifest.default.mono_upload_create_mr_for_business_projects = True
        
        # Mock push_options to avoid Mock iteration error
        mock_project.manifest.push_options = mock.Mock()
        mock_project.manifest.push_options.business_projects = []
        
        # Mock the helper methods to return lists instead of Mock objects
        mock_project._AdjustOptionFormatOfTopic.return_value = []
        mock_project._GitlabMRCreationPushOptions.return_value = ['merge_request.create', 'merge_request.target=main']
        
        # Create a simple branch object to avoid Mock issues with string concatenation
        class SimpleBranch:
            def __init__(self):
                self.name = 'test-branch'
                self.project = mock_project
                self.remote = mock.Mock()
                self.remote.url = 'https://example.com/repo.git'
        
        mock_branch = SimpleBranch()
        
        # Mock GetBranch to return our simple branch object
        mock_project.GetBranch.return_value = mock_branch
        
        # Call UploadForReview method on the mock project
        Project.UploadForReview(
            mock_project,
            branch=mock_branch,
            people=([],[]),
            dryrun=False,
            auto_topic=False,
            hashtags=[],
            labels=[],
            private=False,
            notify=None,
            wip=False,
            ready=False,
            dest_branch='main',
            validate_certs=True,
            push_options=['merge_request.create', 'merge_request.target=main']
        )
        
        # Verify GitCommand was called with push options
        mock_git_command.assert_called_once()
        call_args = mock_git_command.call_args
        cmd_args = call_args[0][1]  # Second argument is the command list
        
        # Check that push options are in the command
        self.assertIn('-o', cmd_args)
        push_option_indices = [i for i, arg in enumerate(cmd_args) if arg == '-o']
        actual_push_options = [cmd_args[i+1] for i in push_option_indices]
        
        self.assertIn('merge_request.create', actual_push_options)
        self.assertIn('merge_request.target=main', actual_push_options)
    
    @mock.patch('project.GitCommand')
    def test_upload_for_review_no_push_options_when_mono_upload_disabled(self, mock_git_command):
        """Test that UploadForReview does not add GitLab MR push options when mono_upload_create_mr_for_business_projects is False."""
        # Mock the GitCommand instance
        mock_git_instance = mock.Mock()
        mock_git_instance.Wait.return_value = 0
        mock_git_command.return_value = mock_git_instance
        
        # Create a mock project with all necessary attributes
        mock_project = mock.Mock(spec=Project)
        mock_project.bare_git = mock.Mock()
        mock_project.bare_git.UpdateRef = mock.Mock()
        
        # Mock manifest.default.mono_upload_create_mr_for_business_projects as False
        mock_project.manifest = mock.Mock()
        mock_project.manifest.default = mock.Mock()
        mock_project.manifest.default.mono_upload_create_mr_for_business_projects = False
        
        # Mock push_options to avoid Mock iteration error
        mock_project.manifest.push_options = mock.Mock()
        mock_project.manifest.push_options.business_projects = []
        
        # Mock the helper methods to return lists instead of Mock objects
        mock_project._AdjustOptionFormatOfTopic.return_value = []
        mock_project._GitlabMRCreationPushOptions.return_value = ['merge_request.create', 'merge_request.target=main']
        
        # Create a simple branch object to avoid Mock issues with string concatenation
        class SimpleBranch:
            def __init__(self):
                self.name = 'test-branch'
                self.project = mock_project
                self.remote = mock.Mock()
                self.remote.url = 'https://example.com/repo.git'
        
        mock_branch = SimpleBranch()
        
        # Mock GetBranch to return our simple branch object
        mock_project.GetBranch.return_value = mock_branch
        
        # Call UploadForReview method on the mock project
        Project.UploadForReview(
            mock_project,
            branch=mock_branch,
            people=([],[]),
            dryrun=False,
            auto_topic=False,
            hashtags=[],
            labels=[],
            private=False,
            notify=None,
            wip=False,
            ready=False,
            dest_branch='main',
            validate_certs=True,
            push_options=[]
        )
        
        # Verify GitCommand was called
        mock_git_command.assert_called_once()
        call_args = mock_git_command.call_args
        cmd_args = call_args[0][1]  # Second argument is the command list
        
        # Check that no GitLab MR push options are in the command
        if '-o' in cmd_args:
            push_option_indices = [i for i, arg in enumerate(cmd_args) if arg == '-o']
            actual_push_options = [cmd_args[i+1] for i in push_option_indices]
            
            self.assertNotIn('merge_request.create', actual_push_options)
            self.assertNotIn('merge_request.target=main', actual_push_options)
        
        # Verify that the helper methods were not called when the feature is disabled
        mock_project._AdjustOptionFormatOfTopic.assert_not_called()
        mock_project._GitlabMRCreationPushOptions.assert_not_called()


class CreateMRForCentralCiProjectTest(ManifestParseTestCase):
    """Tests for the CreateMRForCentralCiProject method."""

    def setUp(self):
        """Set up test fixtures."""
        super().setUp()
        self.helper = upload.GitlabCentralCiHelper(manifest=self.manifest())

    def manifest(self) -> XmlManifest:
        return self.getXmlManifest(
            """
            <manifest>
                <remote name="default-remote" fetch="https://example.com/test-mono" />
                <default
                    remote="default-remote"
                    revision="refs/heads/main"
                    gitlab-url="https://example.com"
                    enable-central-ci-pipeline="true"/>
                <project name="myproject" />
            </manifest>
            """
        )

    def test_create_mr_success(self):
        """Test successful MR creation for central CI project."""
        # Mock branches with topics
        mock_branch1 = mock.Mock(spec=ReviewableBranch)
        mock_branch1.name = "feature-branch-1"
        mock_branch1.project = mock.Mock()
        mock_branch1.project.GitlabPath = "test-mono/project1"
        
        mock_branch2 = mock.Mock(spec=ReviewableBranch)
        mock_branch2.name = "feature-branch-2"
        mock_branch2.project = mock.Mock()
        mock_branch2.project.GitlabPath = "test-mono/project2"
        
        branches = [mock_branch1, mock_branch2]
        
        # Mock _FetchTopics to return some topics
        topics = ["topic::feature1", "topic::feature2"]
        
        with mock.patch.object(
            self.helper, "_FetchTopics", return_value=topics
        ), mock.patch.object(
            self.helper, "_GetAccessToken", return_value="valid-token"
        ), mock.patch.object(
            self.helper.gitlab_api, "CreateBranch"
        ) as mock_create_branch, mock.patch.object(
            self.helper.gitlab_api, "CreateMR", return_value="https://example.com/mr/123"
        ) as mock_create_mr, mock.patch.object(
            self.helper.gitlab_api, "CloseMR"
        ) as mock_close_mr, mock.patch("builtins.print") as mock_print:
            
            self.helper.CreateMRForCentralCiProject(branches)
            
            # Verify CreateBranch was called for each topic
            self.assertEqual(mock_create_branch.call_count, 2)
            mock_create_branch.assert_any_call(
                token="valid-token",
                project_path="test-mono/monorepo-ci-project",
                branch_name="temp-branch-for-topic-feature1",
                ref="main",
            )
            mock_create_branch.assert_any_call(
                token="valid-token",
                project_path="test-mono/monorepo-ci-project",
                branch_name="temp-branch-for-topic-feature2",
                ref="main",
            )
            
            # Verify CreateMR was called for each topic
            self.assertEqual(mock_create_mr.call_count, 2)
            mock_create_mr.assert_any_call(
                token="valid-token",
                project_path="test-mono/monorepo-ci-project",
                source_branch="temp-branch-for-topic-feature1",
                target_branch="main",
                title="Auto MR for topic `topic::feature1`",
                description=AUTO_MR_DESCRIPTION,
                labels=["topic::feature1"],
                assignee_id=None,
                squash=False,
            )
            mock_create_mr.assert_any_call(
                token="valid-token",
                project_path="test-mono/monorepo-ci-project",
                source_branch="temp-branch-for-topic-feature2",
                target_branch="main",
                title="Auto MR for topic `topic::feature2`",
                description=AUTO_MR_DESCRIPTION,
                labels=["topic::feature2"],
                assignee_id=None,
                squash=False,
            )
            
            # Verify CloseMR was called for each MR
            self.assertEqual(mock_close_mr.call_count, 2)
            mock_close_mr.assert_any_call(
                token="valid-token",
                project_path="test-mono/monorepo-ci-project",
                merge_request_iid="123",
            )
            
            # Verify success messages were printed
            mock_print.assert_any_call("✅ Created MR: https://example.com/mr/123 (topic::feature1)")
            mock_print.assert_any_call("✅ Created MR: https://example.com/mr/123 (topic::feature2)")

    def test_create_mr_with_title_suffix(self):
        """Test MR creation with mr_title_suffix configuration."""
        # Create manifest with mr_title_suffix configuration
        manifest = self.getXmlManifest(
            """
            <manifest>
                <remote name="default-remote" fetch="https://example.com/test-mono" />
                <default
                    remote="default-remote"
                    revision="refs/heads/main"
                    gitlab-url="https://example.com"
                    enable-central-ci-pipeline="true"/>
                <mr-title-suffix>
                    <central-ci-project>[CI-AUTO]</central-ci-project>
                </mr-title-suffix>
                <project name="myproject" />
            </manifest>
            """
        )
        helper = upload.GitlabCentralCiHelper(manifest=manifest)
        
        # Mock branches with topics
        mock_branch = mock.Mock(spec=ReviewableBranch)
        mock_branch.name = "feature-branch"
        mock_branch.project = mock.Mock()
        mock_branch.project.GitlabPath = "test-mono/project1"
        
        branches = [mock_branch]
        topics = ["topic::feature1"]
        
        with mock.patch.object(
            helper, "_FetchTopics", return_value=topics
        ), mock.patch.object(
            helper, "_GetAccessToken", return_value="valid-token"
        ), mock.patch.object(
            helper.gitlab_api, "CreateBranch"
        ), mock.patch.object(
            helper.gitlab_api, "CreateMR", return_value="https://example.com/mr/123"
        ) as mock_create_mr, mock.patch.object(
            helper.gitlab_api, "CloseMR"
        ), mock.patch("builtins.print"):
            
            helper.CreateMRForCentralCiProject(branches)
            
            # Verify CreateMR was called with title suffix
            mock_create_mr.assert_called_once_with(
                token="valid-token",
                project_path="test-mono/monorepo-ci-project",
                source_branch="temp-branch-for-topic-feature1",
                target_branch="main",
                title="Auto MR for topic `topic::feature1` [CI-AUTO]",
                description=AUTO_MR_DESCRIPTION,
                labels=["topic::feature1"],
                assignee_id=None,
                squash=False,
            )

    def test_create_mr_with_push_options(self):
        """Test MR creation uses values from <push-options>."""
        manifest = self.getXmlManifest(
            """
            <manifest>
                <remote name="default-remote" fetch="https://example.com/test-mono" />
                <default
                    remote="default-remote"
                    revision="refs/heads/main"
                    gitlab-url="https://example.com"
                    enable-central-ci-pipeline="true"/>
                <project name="myproject" />
                <push-options>
                    <central-ci-project>
                        <option>merge_request.assign=root</option>
                        <option>merge_request.title=my-title</option>
                        <option>merge_request.description=my-description</option>
                        <option>merge_request.label=l1</option>
                        <option>merge_request.label=l2</option>
                    </central-ci-project>
                </push-options>
            </manifest>
            """
        )
        helper = upload.GitlabCentralCiHelper(manifest=manifest)

        # Prepare mock branch and topics
        mock_branch = mock.Mock(spec=ReviewableBranch)
        mock_branch.name = "feature-branch"
        mock_branch.project = mock.Mock()
        mock_branch.project.GitlabPath = "test-mono/project1"
        branches = [mock_branch]
        topics = ["topic::feature1"]

        with mock.patch.object(
            helper, "_FetchTopics", return_value=topics
        ), mock.patch.object(
            helper, "_GetAccessToken", return_value="valid-token"
        ), mock.patch.object(
            upload.GitlabCentralCiHelper, "GetUserIdByUsername", return_value="123"
        ), mock.patch.object(
            helper.gitlab_api, "CreateBranch"
        ), mock.patch.object(
            helper.gitlab_api, "CreateMR", return_value="https://example.com/mr/123"
        ) as mock_create_mr, mock.patch.object(
            helper.gitlab_api, "CloseMR"
        ), mock.patch("builtins.print"):

            helper.CreateMRForCentralCiProject(branches)

            # Validate CreateMR parameters come from push-options
            mock_create_mr.assert_called_once_with(
                token="valid-token",
                project_path="test-mono/monorepo-ci-project",
                source_branch="temp-branch-for-topic-feature1",
                target_branch="main",
                title="my-title",
                description="my-description",
                labels=["topic::feature1", "l1", "l2"],
                assignee_id="123",
                squash=False,
            )

    def test_create_mr_no_topics(self):
        """Test when no topics are found."""
        mock_branch = mock.Mock(spec=ReviewableBranch)
        mock_branch.name = "feature-branch"
        mock_branch.project = mock.Mock()
        mock_branch.project.GitlabPath = "test-mono/project1"
        
        branches = [mock_branch]
        
        with mock.patch.object(
            self.helper, "_FetchTopics", return_value=set()
        ), mock.patch("builtins.print") as mock_print:
            
            self.helper.CreateMRForCentralCiProject(branches)
            
            # Verify the "no topics" message was printed
            mock_print.assert_called_once_with("No central ci project MR created as no topics found.")

    def test_create_mr_no_access_token(self):
        """Test when no access token is available."""
        mock_branch = mock.Mock(spec=ReviewableBranch)
        mock_branch.name = "feature-branch"
        mock_branch.project = mock.Mock()
        mock_branch.project.GitlabPath = "test-mono/project1"
        
        branches = [mock_branch]
        topics = ["topic::feature1"]
        
        with mock.patch.object(
            self.helper, "_FetchTopics", return_value=topics
        ), mock.patch.object(
            self.helper, "_GetAccessToken", return_value=""
        ), mock.patch.object(
            self.helper.gitlab_api, "CreateBranch"
        ) as mock_create_branch:
            
            self.helper.CreateMRForCentralCiProject(branches)
            
            # Verify no GitLab API calls were made
            mock_create_branch.assert_not_called()

    def test_create_mr_failed(self):
        """Test when MR creation fails."""
        mock_branch = mock.Mock(spec=ReviewableBranch)
        mock_branch.name = "feature-branch"
        mock_branch.project = mock.Mock()
        mock_branch.project.GitlabPath = "test-mono/project1"
        
        branches = [mock_branch]
        topics = ["topic::feature1"]
        
        with mock.patch.object(
            self.helper, "_FetchTopics", return_value=topics
        ), mock.patch.object(
            self.helper, "_GetAccessToken", return_value="valid-token"
        ), mock.patch.object(
            self.helper.gitlab_api, "CreateBranch"
        ), mock.patch.object(
            self.helper.gitlab_api, "CreateMR", return_value=""  # Empty string indicates failure
        ) as mock_create_mr, mock.patch.object(
            self.helper.gitlab_api, "CloseMR"
        ) as mock_close_mr, mock.patch("builtins.print") as mock_print:
            
            self.helper.CreateMRForCentralCiProject(branches)
            
            # Verify CreateMR was called
            mock_create_mr.assert_called_once()
            
            # Verify CloseMR was not called since MR creation failed
            mock_close_mr.assert_not_called()
            
            # Verify failure message was printed
            mock_print.assert_called_with("❌ Failed to create MR for topic `topic::feature1`")

    def test_create_mr_topic_name_formatting(self):
        """Test that topic names are properly formatted in branch names."""
        mock_branch = mock.Mock(spec=ReviewableBranch)
        mock_branch.name = "feature-branch"
        mock_branch.project = mock.Mock()
        mock_branch.project.GitlabPath = "test-mono/project1"
        
        branches = [mock_branch]
        topics = ["topic::complex-feature-name"]
        
        with mock.patch.object(
            self.helper, "_FetchTopics", return_value=topics
        ), mock.patch.object(
            self.helper, "_GetAccessToken", return_value="valid-token"
        ), mock.patch.object(
            self.helper.gitlab_api, "CreateBranch"
        ) as mock_create_branch, mock.patch.object(
            self.helper.gitlab_api, "CreateMR", return_value="https://example.com/mr/456"
        ), mock.patch.object(
            self.helper.gitlab_api, "CloseMR"
        ):
            
            self.helper.CreateMRForCentralCiProject(branches)
            
            # Verify the branch name was properly formatted (topic:: prefix removed)
            mock_create_branch.assert_called_once_with(
                token="valid-token",
                project_path="test-mono/monorepo-ci-project",
                branch_name="temp-branch-for-topic-complex-feature-name",
                ref="main",
            )

"""Unittests for the subcmds/upload.py module."""

from unittest import mock

from subcmds import upload
from manifest_xml import XmlManifest
from tests.test_manifest_xml import ManifestParseTestCase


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
        return upload.GitlabCentralCiHelper(self.manifest())

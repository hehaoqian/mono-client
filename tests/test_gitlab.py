"""Unittests for the subcmds/upload.py module."""

import json
from unittest import mock
from io import StringIO
import http.client
import ssl

from tests.test_manifest_xml import ManifestParseTestCase
from gitlab import GitlabAPI


class GitlabCentralCiHelperTest(ManifestParseTestCase):
    def test_request(self):
        gitlab_api = GitlabAPI("example.com", True)

        testcases = [
            {
                "response_status": 200,
                "retry": 1,
                "expected_call_count": 1,
            },
            {
                "response_status": 200,
                "retry": 5,
                "expected_call_count": 1,
            },
            {
                "response_status": 400,
                "retry": 1,
                "expected_call_count": 1,
            },
            {
                "response_status": 400,
                "retry": 5,
                "expected_call_count": 5,
            },
        ]

        for testcase in testcases:
            mock_reponse = mock.Mock()
            mock_reponse.status = testcase["response_status"]

            with mock.patch.object(
                http.client.HTTPSConnection, "request"
            ), mock.patch.object(
                http.client.HTTPSConnection,
                "getresponse",
                return_value=mock_reponse,
            ):
                gitlab_api.Request("GET", "path", testcase["retry"])
                self.assertEqual(
                    http.client.HTTPSConnection.request.call_count,
                    testcase["expected_call_count"],
                )

    def test_request_with_exception(self):
        gitlab_api = GitlabAPI("example.com", True)

        testcases = [
            {
                "exception": ssl.SSLError,
                "expected_output": "❌ Failed to connect to 'https://example.com'\n"
                "Possible reasons are that the ssl certificate has expired or the domain does not exist.",
                "expected_exit_code": 1,
            },
            {
                "exception": ssl.SSLEOFError,
                "expected_output": "❌ Failed to connect to 'https://example.com'\n"
                "Possible reasons are that the ssl certificate has expired or the domain does not exist.",
                "expected_exit_code": 1,
            },
            {
                "exception": http.client.RemoteDisconnected,
                "expected_output": "❌ Failed to connect to 'https://example.com'\n"
                "Possible reason is that the domain does not exist.",
                "expected_exit_code": 1,
            },
            {
                "exception": Exception("error message"),
                "expected_output": "❌ Failed to connect to 'https://example.com'\n"
                "error message",
                "expected_exit_code": 1,
            },
        ]

        for testcase in testcases:
            with mock.patch.object(
                http.client.HTTPSConnection,
                "request",
                side_effect=testcase["exception"],
            ), mock.patch("sys.stdout", new_callable=StringIO) as mock_stdout:
                with self.assertRaises(SystemExit) as exit_context:
                    gitlab_api.Request("GET", "path")
                output = mock_stdout.getvalue().strip()
                self.assertEqual(output, testcase["expected_output"])
                self.assertEqual(exit_context.exception.code, 1)

    def test_trigger_pipeline_successful(self):
        gitlab_api = GitlabAPI("example.com", True)

        mock_response = mock.Mock()
        mock_response.status = 200
        mock_response.read.return_value = (
            b'{"web_url": "https://example.com/pipelines/123"}'
        )
        with mock.patch.object(
            gitlab_api,
            "Request",
            return_value=mock_response,
        ) as mock_request:
            self.assertEqual(
                gitlab_api.TriggerPipeline(
                    token="fake-token",
                    project_path="test-mono/monorepo-ci-project",
                    branch="main",
                    variables={
                        "VAR1": "VALUE1",
                        "VAR2": "VALUE2",
                    },
                ),
                "https://example.com/pipelines/123",
            )
            mock_request.assert_called_with(
                "POST",
                "/api/v4/projects/test-mono%2Fmonorepo-ci-project/pipeline",
                headers={
                    "Content-Type": "application/json",
                    "PRIVATE-TOKEN": "fake-token",
                },
                body=json.dumps(
                    {
                        "ref": "main",
                        "variables": [
                            {
                                "key": "VAR1",
                                "value": "VALUE1",
                            },
                            {
                                "key": "VAR2",
                                "value": "VALUE2",
                            },
                        ],
                    }
                ),
                retry=3,
            )

    def test_trigger_pipeline_failed(self):
        gitlab_api = GitlabAPI("example.com", True)

        testcases = [
            {
                "response_status": 401,
                "expected_output": "fake-response\n❌ Failed to trigger pipeline on 'test-mono/monorepo-ci-project'.",
            },
            {
                "response_status": 404,
                "expected_output": "fake-response\n❌ Failed to trigger pipeline on 'test-mono/monorepo-ci-project'.\n"
                "Possible reasons: the project does not exist, or you do not have permission to access it.\n"
                "Please contact the administrator to invite you into the project 'test-mono/monorepo-ci-project'.",
            },
        ]

        mock_response = mock.Mock()
        mock_response.read.return_value = b"fake-response"

        for testcase in testcases:
            mock_response.status = testcase["response_status"]
            with mock.patch.object(
                gitlab_api, "Request", return_value=mock_response
            ), mock.patch(
                "sys.stdout", new_callable=StringIO
            ) as mock_stdout, mock.patch(
                "sys.exit"
            ) as mock_exit:
                gitlab_api.TriggerPipeline(
                    token="fake-token",
                    project_path="test-mono/monorepo-ci-project",
                    branch="main",
                    variables={},
                )
                output = mock_stdout.getvalue().strip()

                self.assertEqual(
                    output,
                    testcase["expected_output"],
                )
                mock_exit.assert_called_with(1)

    def test_access_token_is_valid(self):
        gitlab_api = GitlabAPI("example.com", True)

        testcases = [
            {
                "response_status": 200,
                "response_body": b'{"active": true}',
                "expected": True,
            },
            {
                "response_status": 401,
                "response_body": b'{"active": true}',
                "expected": False,
            },
            {
                "response_status": 200,
                "response_body": b'{"active": false}',
                "expected": False,
            },
            {
                "response_status": 200,
                "response_body": b"a invalid json",
                "expected": False,
            },
        ]

        mock_response = mock.Mock()
        for testcase in testcases:
            mock_response.status = testcase["response_status"]
            mock_response.read.return_value = testcase["response_body"]
            with mock.patch.object(
                gitlab_api,
                "Request",
                return_value=mock_response,
            ):
                self.assertEqual(
                    gitlab_api.AccessTokenIsValid("token"), testcase["expected"]
                )

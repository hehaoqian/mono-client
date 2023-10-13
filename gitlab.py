from typing import Dict
import sys
import json
import http.client
import urllib.parse
import ssl
from http.client import HTTPResponse

VariableKey = str
VariableValue = str
PipelineUrl = str


class GitlabAPI:
    def __init__(self, domain: str, https: bool) -> None:
        self.domain = domain
        self.https = https
        self.url = f"https://{domain}" if https else f"http://{domain}"

    def Request(self, method, path, retry=1, **kwargs) -> HTTPResponse:
        if self.https:
            http_conntection = http.client.HTTPSConnection
        else:
            http_conntection = http.client.HTTPConnection

        while retry > 0:
            try:
                conn = http_conntection(self.domain)
                conn.request(method, path, **kwargs)
                response = conn.getresponse()
                if self._HttpStatusSuccess(response.status) or retry <= 1:
                    return response
            except (ssl.SSLError, ssl.SSLCertVerificationError):
                print(f"❌ Failed to connect to '{self.url}'")
                print(
                    "Possible reasons are that the ssl certificate has expired or the domain does not exist."
                )
                sys.exit(1)
            except http.client.RemoteDisconnected:
                print(f"❌ Failed to connect to '{self.url}'")
                print("Possible reason is that the domain does not exist.")
                sys.exit(1)
            except Exception:
                continue
            finally:
                retry -= 1
        return response

    def AccessTokenIsValid(self, token: str) -> bool:
        path = "/api/v4/personal_access_tokens/self"
        headers = self._GetHeaders(token)
        response = self.Request("GET", path, headers=headers)

        if not self._HttpStatusSuccess(response.status):
            return False

        try:
            return json.load(response)["active"] is True
        except json.decoder.JSONDecodeError:
            return False

    def TriggerPipeline(
        self,
        token: str,
        project_path: str,
        branch: str,
        variables: Dict[VariableKey, VariableValue],
    ) -> PipelineUrl:
        encode_project_path = urllib.parse.quote_plus(project_path.strip("/"))
        path = f"/api/v4/projects/{encode_project_path}/pipeline"
        headers = self._GetHeaders(token)
        payload = {
            "ref": branch,
            "variables": [
                {
                    "key": key,
                    "value": value,
                }
                for key, value in variables.items()
            ],
        }

        response = self.Request(
            "POST", path, headers=headers, body=json.dumps(payload), retry=3
        )
        result = response.read().decode("utf-8")

        if self._HttpStatusSuccess(response.status):
            return json.loads(result)["web_url"]

        print(result)
        print(f"❌ Failed to trigger pipeline on '{project_path}'.")
        if response.status == 404:
            print(
                "Possible reasons: the project does not exist, or you do not have permission to access it.\n"
                f"Please contact the administrator to invite you into the project '{project_path}'."
            )
        sys.exit(1)

    def _GetHeaders(
        self, token: str, content_type: str = "application/json"
    ) -> Dict:
        return {"PRIVATE-TOKEN": token, "Content-Type": content_type}

    def _HttpStatusSuccess(self, status: int) -> bool:
        return 200 <= status < 300

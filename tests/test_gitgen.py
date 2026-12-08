import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import requests

from gitgen.cli import main, parser
from gitgen.generation import GenerationError, normalize, render, request_draft
from gitgen.git import GitError, collect
from gitgen.safety import excluded, limit_diff, redact


class RepoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = Path.cwd()
        os.chdir(self.tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        Path("app.py").write_text("value = 1\n")
        self.git("add", "app.py")
        self.git("commit", "-qm", "initial")

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", *args], check=True, capture_output=True)

    def invoke(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_clean_repository_needs_no_key_or_api(self):
        with patch.dict(os.environ, {"AI_API_KEY": ""}), patch("gitgen.cli.request_draft") as api:
            code, _, log = self.invoke("commit")
        self.assertEqual(code, 0)
        self.assertIn("변경 사항이 없습니다", log)
        api.assert_not_called()

    def test_staged_and_unstaged_are_both_collected(self):
        Path("app.py").write_text("value = 2\n")
        self.git("add", "app.py")
        Path("app.py").write_text("value = 3\n")
        result = collect("all", 10, [])
        self.assertIn("+value = 2", result.diff)
        self.assertIn("+value = 3", result.diff)
        self.assertNotIn("+value = 3", collect("staged", 10, []).diff)
        self.assertNotIn("[STAGED", collect("worktree", 10, []).diff)

    def test_untracked_is_reported_without_reading(self):
        Path("new.py").write_text("untracked content")
        result = collect("all", 10, [])
        self.assertEqual(result.untracked, 1)
        self.assertEqual(result.diff, "")

    def test_unborn_repository_staged_file(self):
        Path("nested").mkdir()
        os.chdir("nested")
        self.git("init", "-q")
        Path("new.py").write_text("print('hello')\n")
        self.git("add", "new.py")
        self.assertIn("+print('hello')", collect("staged", 10, []).diff)

    def test_rename_and_deletion(self):
        self.git("mv", "app.py", "한글 file.py")
        result = collect("staged", 10, [])
        self.assertEqual(result.selected, 1)
        self.assertIn("rename from app.py", result.diff)
        self.git("commit", "-qm", "rename")
        Path("한글 file.py").unlink()
        self.assertIn("deleted file", collect("worktree", 10, []).diff)

    def test_secret_files_excluded_even_if_staged(self):
        Path(".env").write_text("SECRET=do-not-send\n")
        self.git("add", ".env")
        result = collect("all", 10, [])
        self.assertEqual(result.omitted, 1)
        self.assertNotIn("do-not-send", result.diff)

    def test_file_limit_and_exclusions(self):
        Path("app.py").write_text("value = 2\n")
        Path("other.py").write_text("hello\n")
        self.git("add", "other.py")
        result = collect("all", 1, [])
        self.assertEqual(result.selected, 1)
        self.assertEqual(result.omitted, 1)
        self.assertNotIn("app.py", collect("all", 10, ["app.*"]).status)

    def test_subdirectory_rejected(self):
        Path("src").mkdir()
        os.chdir("src")
        with self.assertRaises(GitError):
            collect("all", 10, [])

    def test_preview_masks_diff_and_context_and_never_calls_api(self):
        Path("app.py").write_text('password = "private value"\n')
        with patch("gitgen.cli.request_draft") as api:
            code, out, log = self.invoke("pr", "--preview", "--reason", "ask user@example.com")
        self.assertEqual(code, 0)
        self.assertNotIn("private value", out)
        self.assertNotIn("user@example.com", out)
        self.assertIn("[REDACTED]", out)
        self.assertIn("호출 횟수: 0", log)
        api.assert_not_called()
        json.loads(out)

    def test_no_key_fails_without_request(self):
        Path("app.py").write_text("value = 2\n")
        with patch.dict(os.environ, {"AI_API_KEY": ""}), patch("gitgen.cli.request_draft") as api:
            code, _, log = self.invoke("commit")
        self.assertEqual(code, 1)
        self.assertIn("AI_API_KEY", log)
        api.assert_not_called()

    def test_dotenv_loading_and_environment_precedence(self):
        Path("app.py").write_text("value = 2\n")
        Path(".env").write_text("AI_API_KEY='local-${LITERAL}-test-key'\n")
        for environment, expected in [({}, "local-${LITERAL}-test-key"),
                                      ({"AI_API_KEY": "shell-test-key"}, "shell-test-key")]:
            with patch.dict(os.environ, environment, clear=True), patch(
                "gitgen.cli.request_draft", return_value='{"title":"fix: 기본값 수정","body":["기본값 변경"]}'
            ) as api:
                code, out, log = self.invoke("commit")
            self.assertEqual(code, 0)
            self.assertEqual(api.call_args.args[1], expected)
            self.assertNotIn(expected, out + log)

    def test_empty_environment_key_is_not_overwritten_by_dotenv(self):
        Path("app.py").write_text("value = 2\n")
        Path(".env").write_text("AI_API_KEY=local-test-key\n")
        with patch.dict(os.environ, {"AI_API_KEY": ""}), patch("gitgen.cli.request_draft") as api:
            code, _, log = self.invoke("commit")
        self.assertEqual(code, 1)
        self.assertIn("AI_API_KEY", log)
        api.assert_not_called()

    def test_cli_end_to_end_one_request_and_required_headers(self):
        Path("app.py").write_text("value = 2\n")
        response = Mock(status_code=200)
        response.json.return_value = {"choices": [{"message": {"content": json.dumps({
            "title": "fix: 기본값 수정", "summary": ["기본값 변경"], "why": ["요구사항 반영"],
            "what": ["value를 2로 변경"], "how_to_test": ["미실행: 기본값 확인"]})}, "finish_reason": "stop"}]}
        with patch.dict(os.environ, {"AI_API_KEY": "fake-test-credential"}), patch("requests.post", return_value=response) as api:
            code, out, log = self.invoke("pr")
        self.assertEqual(code, 0)
        for header in ("## Why\n- ", "## What\n- ", "## How to Test\n- "):
            self.assertIn(header, out)
        self.assertIn("호출 횟수: 1", log)
        api.assert_called_once()
        self.assertFalse(api.call_args.kwargs["allow_redirects"])
        self.assertNotIn("fake-test-credential", out + log)

    def test_conflicts_are_rejected(self):
        with patch("gitgen.git.run_git", return_value="## main\0UU app.py\0"):
            with self.assertRaisesRegex(GitError, "충돌"):
                collect("all", 10, [])


class SafetyAndOutputTests(unittest.TestCase):
    def test_common_secret_patterns_and_private_key(self):
        source = ("sk-example-secret-value user@example.com\n"
                  "token = 'a secret with spaces'\n"
                  "-----BEGIN RSA PRIVATE KEY-----\nprivate material\n-----END RSA PRIVATE KEY-----\n")
        result = redact(source)
        for secret in ("sk-example", "user@example.com", "secret with spaces", "private material"):
            self.assertNotIn(secret, result)

    def test_exact_key_redaction_and_truncation_order(self):
        result, truncated = limit_diff(redact("+my-current-credential", "my-current-credential"), 10, 8)
        self.assertNotIn("my-current", result)
        self.assertTrue(truncated)

    def test_sensitive_names_and_custom_globs(self):
        self.assertTrue(excluded("nested/.env.production", []))
        self.assertTrue(excluded("config/cert.pem", []))
        self.assertTrue(excluded("data/personal.csv", ["data/*"]))
        self.assertFalse(excluded("src/app.py", []))

    def test_titles_and_missing_sections_are_repaired(self):
        for command, maximum in [("commit", 72), ("pr", 80)]:
            data, warnings = normalize(json.dumps({"title": "가" * 100 + "\nsecond line"}), command)
            self.assertLessEqual(len(data["title"]), maximum)
            self.assertNotIn("\n", data["title"])
            self.assertTrue(warnings)
            if command == "pr":
                output = render(data, command)
                for header in ("Why", "What", "How to Test"):
                    self.assertIn("## " + header + "\n- ", output)

    def test_bad_json_or_missing_title_fails(self):
        for raw in ("invalid", "[]", '{"title": 1}', '{"title": ""}'):
            with self.assertRaises(GenerationError):
                normalize(raw, "pr")

    def test_fenced_json_and_no_control_or_multiline_injection(self):
        raw = '```json\n{"title":"feat: test", "body":["hello\\n## injected\\u001b[31m"]}\n```'
        data, _ = normalize(raw, "commit")
        self.assertEqual(data["body"], ["hello ## injected"])

    def test_options_validate_numbers(self):
        for option, value in [("--temperature", "nan"), ("--temperature", "3"),
                              ("--max-files", "0"), ("--timeout", "inf")]:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                parser().parse_args(["commit", option, value])


class APITests(unittest.TestCase):
    def call(self, response=None, error=None, temperature=None):
        with patch("requests.post", return_value=response, side_effect=error) as post:
            result = request_draft([], "dummy", "gpt-5-mini", temperature, 4096, 90)
            return result, post.call_args.kwargs["json"]

    def test_supported_parameter_mapping(self):
        response = Mock(status_code=200)
        response.json.return_value = {"choices": [{"message": {"content": "hello"}, "finish_reason": "stop"}]}
        _, payload = self.call(response)
        self.assertEqual(payload["max_completion_tokens"], 4096)
        self.assertNotIn("temperature", payload)
        _, payload = self.call(response, temperature=1)
        self.assertEqual(payload["temperature"], 1)

    def test_http_errors_do_not_echo_sensitive_server_body(self):
        for status in (400, 401, 403, 404, 429, 500, 302):
            response = Mock(status_code=status, text="sensitive server body")
            with self.assertRaises(GenerationError) as ctx:
                self.call(response)
            self.assertIn(str(status), str(ctx.exception))
            self.assertNotIn("sensitive", str(ctx.exception))

    def test_network_and_timeout(self):
        for error in (requests.ConnectionError(), requests.Timeout()):
            with self.assertRaises(GenerationError):
                self.call(error=error)

    def test_bad_envelope_empty_content_and_truncated_generation(self):
        for body in ({}, {"choices": []}, {"choices": [{"message": {"content": None}}]},
                     {"choices": [{"finish_reason": "length"}]}):
            response = Mock(status_code=200)
            response.json.return_value = body
            with self.assertRaises(GenerationError):
                self.call(response)


if __name__ == "__main__":
    unittest.main()

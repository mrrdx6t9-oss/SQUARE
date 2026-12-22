"""Offline private skill tests; all Google responses and consent are simulated."""
import base64
import contextlib
from datetime import datetime
from email import policy
from email.parser import BytesParser
import io
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from skills import build_registry
from skills.core import SkillUnavailableError
from skills import google_session as gs

OWNER = "owner@example.com"
OTHER = "other@example.com"
IDENTITY = {"email": OWNER, "email_verified": True}
ADD = "add 2030-03-05T10:00+05:30 | 2030-03-05T11:00+05:30 | Study"
SEND = "send recipient@example.org | Meeting | Hello there!"


def credential(capability, valid=True):
    return SimpleNamespace(valid=valid, token="fake-" + capability, scopes=[gs.SCOPES[capability]],
                           granted_scopes=[gs.SCOPES[capability]])


class GoogleSkillsTests(unittest.TestCase):
    def setUp(self):
        self.owner = OWNER
        self.unlocked = True
        self.ctx = gs.GoogleSkillSession(self.authorized_user)
        self.registry = build_registry(self.ctx)

    def authorized_user(self):
        if not self.unlocked:
            raise SkillUnavailableError("Vault locked.")
        return self.owner

    def connect(self, capability):
        with patch("skills.google_session._browser_consent", return_value=credential(capability)), \
             patch("skills.google_session._request_json", return_value=IDENTITY):
            self.ctx.connect(capability)

    def test_standalone_cannot_access_private_skills(self):
        registry = build_registry()
        with patch("skills.google_session._browser_consent") as browser, patch("skills.google_session._request_json") as api:
            self.assertIn("unlocked Vault", registry.execute("calendar", "connect").message)
            self.assertEqual(registry.execute("gmail", "inbox").status, "failed")
            browser.assert_not_called()
            api.assert_not_called()
        self.assertTrue(registry.execute("time").ok)

    def test_locked_vault_blocks_consent_and_api(self):
        self.unlocked = False
        with patch("skills.google_session._browser_consent") as browser, patch("skills.google_session._request_json") as api:
            self.assertEqual(self.registry.execute("calendar", "connect").status, "failed")
            self.assertEqual(self.registry.execute("gmail", "inbox").status, "failed")
            browser.assert_not_called()
            api.assert_not_called()

    def test_consent_requires_same_account_and_granted_scope(self):
        for info in [{"email": OTHER, "email_verified": True}, {"email": OWNER, "email_verified": False},
                     {"email": OWNER}, {}]:
            with self.subTest(info=info), patch("skills.google_session._browser_consent", return_value=credential("calendar")), \
                 patch("skills.google_session._request_json", return_value=info):
                result = self.registry.execute("calendar", "connect")
            self.assertEqual(result.status, "failed")
            self.assertEqual(self.ctx.status("calendar"), "not connected")
        c = credential("calendar")
        c.granted_scopes = []
        with patch("skills.google_session._browser_consent", return_value=c), \
             patch("skills.google_session._request_json") as api:
            self.assertEqual(self.registry.execute("calendar", "connect").status, "failed")
            api.assert_not_called()

    def test_vault_lock_account_change_and_logout_clear_grants(self):
        self.connect("calendar")
        self.connect("gmail-read")
        self.unlocked = False
        self.assertEqual(self.registry.execute("calendar", "list").status, "failed")
        self.unlocked = True
        self.assertEqual(self.ctx.status("gmail-read"), "not connected")
        self.connect("calendar")
        self.owner = OTHER
        self.assertEqual(self.ctx.status("calendar"), "not connected")
        self.owner = OWNER
        self.connect("gmail-send")
        self.ctx.clear()
        self.assertEqual(self.ctx.status("gmail-send"), "not connected")

    def test_expired_token_and_401_require_reconnect(self):
        self.connect("gmail-read")
        self.ctx._grants["gmail-read"][1].valid = False
        with patch("skills.google_session._request_json") as api:
            self.assertIn("Connect this permission", self.registry.execute("gmail", "inbox").message)
            api.assert_not_called()
        self.connect("gmail-read")
        with patch("skills.google_session._request_json", side_effect=gs.GoogleRequestError("Reconnect.", 401)):
            self.assertEqual(self.registry.execute("gmail", "inbox").status, "failed")
        self.assertEqual(self.ctx.status("gmail-read"), "not connected")
        self.assertTrue(self.registry.execute("time").ok)

    def test_scope_separation_and_unsafe_endpoint(self):
        self.connect("gmail-read")
        with patch("skills.google_session._request_json") as api, patch("builtins.input") as prompt:
            self.assertEqual(self.registry.execute("gmail", SEND).status, "failed")
            prompt.assert_not_called()
            api.assert_not_called()
        with patch("skills.google_session._request_json") as api:
            with self.assertRaises(ValueError):
                self.ctx.request("gmail-read", gs.GMAIL_URL + "/send")
            with self.assertRaises(ValueError):
                self.ctx.request("gmail-read", "https://evil.example")
            api.assert_not_called()
        self.connect("gmail-send")
        self.ctx.disconnect("gmail-read")
        with patch("skills.google_session._request_json") as api:
            self.assertEqual(self.registry.execute("gmail", "inbox").status, "failed")
            api.assert_not_called()

    def test_calendar_list_primary_and_dates(self):
        self.connect("calendar")
        events = {"items": [
            {"summary": "Physics\x1b[2J", "start": {"dateTime": "2030-03-05T10:00:00+05:30"},
             "end": {"dateTime": "2030-03-05T11:00:00+05:30"}},
            {"summary": "Holiday", "start": {"date": "2030-03-06"}, "end": {"date": "2030-03-07"}},
        ], "nextPageToken": "opaque"}
        with patch("skills.google_session._request_json", return_value=events) as api:
            result = self.registry.execute("calendar", "list 7")
        self.assertTrue(result.ok)
        self.assertIn("Physics", result.message)
        self.assertNotIn("\x1b", result.message)
        self.assertIn("all-day date", result.message)
        self.assertIn("first page", result.message)
        url, token, params, payload = api.call_args.args
        self.assertEqual(url, gs.CALENDAR_URL)
        self.assertEqual(params["singleEvents"], "true")
        self.assertEqual(params["orderBy"], "startTime")
        self.assertEqual(params["maxResults"], 10)
        self.assertEqual((datetime.fromisoformat(params["timeMax"]) - datetime.fromisoformat(params["timeMin"])).days, 7)
        self.assertIsNone(payload)

    def test_calendar_create_validates_and_never_posts_without_confirmation(self):
        self.connect("calendar")
        for value in ["add 2030-03-05T10:00 | 2030-03-05T11:00 | A",
                      "add 2030-03-05T10:00+05:99 | 2030-03-05T11:00+05:30 | A",
                      "add 2030-03-05T11:00Z | 2030-03-05T10:00Z | A",
                      "add 2030-02-30T10:00Z | 2030-03-05T10:00Z | A", "list 31"]:
            with self.subTest(value=value), patch("skills.google_session._request_json") as api, patch("builtins.input") as prompt:
                self.assertEqual(self.registry.execute("calendar", value).status, "invalid_input")
                prompt.assert_not_called()
                api.assert_not_called()
        with patch("skills.google_session._request_json") as api, patch("builtins.input", return_value="no"), contextlib.redirect_stdout(io.StringIO()):
            result = self.registry.execute("calendar", ADD)
            self.assertIn("Cancelled", result.message)
            api.assert_not_called()

    def test_calendar_create_after_exact_confirmation(self):
        self.connect("calendar")
        output = io.StringIO()
        with patch("skills.google_session._request_json", return_value={"id": "created-id", "status": "confirmed"}) as api, \
             patch("builtins.input", return_value="CREATE"), contextlib.redirect_stdout(output):
            result = self.registry.execute("calendar", ADD)
        self.assertIn("Event created: Study", result.message)
        self.assertIn(OWNER, output.getvalue())
        self.assertIn("no guests", output.getvalue())
        api.assert_called_once()
        url, token, params, payload = api.call_args.args
        self.assertEqual(url, gs.CALENDAR_URL)
        self.assertEqual(payload["summary"], "Study")
        self.assertEqual(payload["start"]["dateTime"], "2030-03-05T10:00:00+05:30")
        self.assertNotIn("attendees", payload)
        self.assertRegex(payload["id"], r"^[0-9a-f]{32}$")

    def test_confirmation_timeout_or_account_change_prevents_write(self):
        self.connect("calendar")
        with patch("skills.google_session._request_json") as api, patch("builtins.input", return_value="CREATE"), \
             patch("skills.google_session.time.monotonic", side_effect=[1, 62]), contextlib.redirect_stdout(io.StringIO()):
            self.assertIn("Cancelled", self.registry.execute("calendar", ADD).message)
            api.assert_not_called()
        self.assertEqual(self.ctx.status("calendar"), "not connected")
        self.connect("calendar")
        def switch_account(_):
            self.owner = OTHER
            return "CREATE"
        with patch("skills.google_session._request_json") as api, patch("builtins.input", side_effect=switch_account), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.registry.execute("calendar", ADD).status, "failed")
            api.assert_not_called()

    def test_gmail_inbox_search_and_preview(self):
        self.connect("gmail-read")
        data = {"id": "abc123", "payload": {"headers": [
            {"name": "From", "value": "sender@example.com"},
            {"name": "Subject", "value": "Sample subject"},
            {"name": "Date", "value": "2030-03-01"},
        ]}, "snippet": "A sample preview."}
        for command, param, value in [("inbox", "labelIds", "INBOX"), ("search from:sender@example.com", "q", "from:sender@example.com")]:
            with self.subTest(command=command), patch("skills.google_session._request_json", side_effect=[{"messages": [{"id": "abc123"}]}, data]) as api:
                result = self.registry.execute("gmail", command)
            self.assertTrue(result.ok)
            self.assertIn("abc123", result.message)
            self.assertIn("Sample subject", result.message)
            self.assertNotIn("A sample preview", result.message)
            self.assertEqual(api.call_args_list[0].args[2][param], value)
            self.assertEqual(api.call_args_list[1].args[2]["format"], "metadata")
        with patch("skills.google_session._request_json", return_value=data) as api:
            result = self.registry.execute("gmail", "preview abc123")
        self.assertIn("A sample preview", result.message)
        self.assertIn("Attachments are not downloaded", result.message)
        self.assertEqual(api.call_args.args[2]["fields"], "id,payload(headers),snippet")

    def test_gmail_bad_id_and_header_injection_are_rejected(self):
        self.connect("gmail-read")
        self.connect("gmail-send")
        for command in ["preview ../../profile", "send first@example.org,second@example.org | Subject | Body",
                        "send first@example.org | Subject\r\nBcc: other@example.org | Body"]:
            with self.subTest(command=command), patch("skills.google_session._request_json") as api:
                self.assertEqual(self.registry.execute("gmail", command).status, "invalid_input")
                api.assert_not_called()

    def test_gmail_send_cancel_and_confirm_encodes_exact_mime(self):
        self.connect("gmail-send")
        with patch("skills.google_session._request_json") as api, patch("builtins.input", return_value="send"), contextlib.redirect_stdout(io.StringIO()):
            self.assertIn("Cancelled", self.registry.execute("gmail", SEND).message)
            api.assert_not_called()
        with patch("skills.google_session._request_json", return_value={"id": "msg-sent"}) as api, \
             patch("builtins.input", return_value="SEND"), contextlib.redirect_stdout(io.StringIO()) as output:
            result = self.registry.execute("gmail", SEND)
        self.assertEqual(result.message, "Email sent to recipient@example.org.")
        self.assertIn("Hello there!", output.getvalue())
        api.assert_called_once()
        url, token, params, payload = api.call_args.args
        self.assertEqual(url, gs.GMAIL_URL + "/send")
        mail = BytesParser(policy=policy.default).parsebytes(base64.urlsafe_b64decode(payload["raw"]))
        self.assertEqual(str(mail["From"]), OWNER)
        self.assertEqual(str(mail["To"]), "recipient@example.org")
        self.assertEqual(mail["Subject"], "Meeting")
        self.assertEqual(mail.get_content().strip(), "Hello there!")
        self.assertIsNone(mail["Bcc"])
        self.assertFalse(mail.is_multipart())

    def test_uncertain_write_is_not_reported_as_success(self):
        self.connect("gmail-send")
        with patch("skills.google_session._request_json", return_value={}), patch("builtins.input", return_value="SEND"), contextlib.redirect_stdout(io.StringIO()):
            result = self.registry.execute("gmail", SEND)
        self.assertFalse(result.ok)
        self.assertIn("Check Sent", result.message)

    def test_malformed_lists_fail_without_breaking_other_skills(self):
        self.connect("calendar")
        self.connect("gmail-read")
        with patch("skills.google_session._request_json", return_value={"items": "wrong", "messages": "wrong"}):
            self.assertEqual(self.registry.execute("calendar", "list").status, "failed")
            self.assertEqual(self.registry.execute("gmail", "inbox").status, "failed")
        self.assertTrue(self.registry.execute("time", "utc").ok)


class TransportTests(unittest.TestCase):
    def test_google_request_bearer_and_json_post_no_redirect(self):
        with patch("skills.google_session.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.read.return_value = b'{"id":"created"}'
            result = gs._request_json(gs.GMAIL_URL + "/send", "fake-secret", {"fields": "id"}, {"raw": "sample"})
        self.assertEqual(result, {"id": "created"})
        opener.open.assert_called_once()
        req = opener.open.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.get_header("Authorization"), "Bearer fake-secret")
        self.assertNotIn("fake-secret", req.full_url)
        self.assertEqual(json.loads(req.data), {"raw": "sample"})
        self.assertEqual(opener.open.call_args.kwargs["timeout"], gs.TIMEOUT)
        self.assertIsNone(factory.call_args.args[0].redirect_request(None, None, 302, "", {}, "https://example.org/"))

    def test_google_errors_and_timeouts_are_sanitized_without_retry(self):
        for failure in [URLError("raw-secret"), TimeoutError("raw-secret"),
                        HTTPError("https://example.org", 503, "raw-secret", {}, io.BytesIO(b"private body"))]:
            with self.subTest(failure=failure), patch("skills.google_session.build_opener") as factory:
                opener = factory.return_value
                opener.open.side_effect = failure
                with self.assertRaises(gs.GoogleRequestError) as ex:
                    gs._request_json(gs.GMAIL_URL + "/send", "fake", payload={"raw": "private"})
                self.assertIn("Check Calendar or Sent mail", str(ex.exception))
                self.assertNotIn("raw-secret", str(ex.exception))
                opener.open.assert_called_once()

    def test_oauth_requests_one_capability_with_pkce_and_loopback(self):
        flow = ModuleType("google_auth_oauthlib.flow")
        calls = {}
        class Flow:
            @classmethod
            def from_client_secrets_file(cls, path, **kwargs):
                calls.update(kwargs)
                return cls()
            def run_local_server(self, timeout_seconds=None, **kwargs):
                calls["timeout"] = timeout_seconds
                calls.update(kwargs)
                return credential("gmail-send")
        flow.InstalledAppFlow = Flow
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "client_secret.json"
            path.write_text("{}")
            with patch.object(gs, "CLIENT_FILE", path), patch.dict(sys.modules, {"google_auth_oauthlib.flow": flow}), contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(gs._browser_consent("gmail-send", OWNER).valid)
        self.assertIn(gs.SCOPES["gmail-send"], calls["scopes"])
        self.assertNotIn(gs.SCOPES["gmail-read"], calls["scopes"])
        self.assertNotIn(gs.SCOPES["calendar"], calls["scopes"])
        self.assertTrue(calls["autogenerate_code_verifier"])
        self.assertEqual(calls["host"], "127.0.0.1")
        self.assertEqual(calls["port"], 0)
        self.assertEqual(calls["timeout"], 120)
        self.assertEqual(calls["access_type"], "online")


if __name__ == "__main__":
    unittest.main()

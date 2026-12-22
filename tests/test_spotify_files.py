"""Step 4.4 offline tests: fake OAuth/API data and temporary folder metadata."""
import contextlib
import io
import json
import stat
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from skills import build_registry
from skills.core import SkillUnavailableError
from skills import google_session as gs, spotify_session as ss, local_files as lf
from skills.private_session import PrivateSkillSession

OWNER = "owner@example.com"
CLIENT = "a" * 32
TRACK = "A1b2C3d4E5f6G7h8I9j0K1"
TOKEN = {"access_token": "fake-token", "refresh_token": "not-saved",
         "expires_in": 3600, "scope": " ".join(ss.SCOPES), "token_type": "Bearer"}
IDENTITY = {"email": OWNER, "email_verified": True}


class VaultSkillTests(unittest.TestCase):
    def setUp(self):
        self.owner = OWNER
        self.unlocked = True
        self.ctx = PrivateSkillSession(self.authorize, self.authorize)
        self.registry = build_registry(self.ctx)

    def authorize(self):
        if not self.unlocked:
            raise SkillUnavailableError("Vault locked.")
        return self.owner

    def connect_spotify(self):
        with patch("skills.spotify_session.get_api_key", return_value=CLIENT), \
             patch("skills.spotify_session._browser_consent", return_value=TOKEN):
            self.assertTrue(self.registry.execute("spotify", "connect").ok)

    def connect_drive(self):
        creds = SimpleNamespace(valid=True, token="fake-drive-token",
                                granted_scopes=[gs.SCOPES["drive-metadata"]])
        with patch("skills.google_session._browser_consent", return_value=creds) as consent, \
             patch("skills.google_session._request_json", return_value=IDENTITY):
            self.assertTrue(self.registry.execute("files", "connect drive").ok)
            consent.assert_called_once_with("drive-metadata", OWNER)

    def add_folder(self, folder, answer="ADD"):
        with patch("builtins.input", return_value=answer), contextlib.redirect_stdout(io.StringIO()):
            return self.registry.execute("files", "add " + str(folder))

    def test_standalone_and_locked_vault_block_both_skills(self):
        registry = build_registry()
        with patch("skills.spotify_session._browser_consent") as spotify, \
             patch("skills.google_session._browser_consent") as google, \
             patch("skills.local_files._selected_path") as local:
            self.assertFalse(registry.execute("spotify", "connect").ok)
            self.assertFalse(registry.execute("files", "add C:/Documents").ok)
            self.unlocked = False
            self.assertFalse(self.registry.execute("spotify", "connect").ok)
            self.assertFalse(self.registry.execute("files", "connect drive").ok)
            self.assertFalse(self.registry.execute("files", "add C:/Documents").ok)
            spotify.assert_not_called()
            google.assert_not_called()
            local.assert_not_called()
        self.assertTrue(self.registry.execute("time").ok)

    def test_spotify_requires_config_and_granted_scopes(self):
        with patch("skills.spotify_session.get_api_key", return_value="not-an-id"), \
             patch("skills.spotify_session._browser_consent") as browser:
            self.assertIn("Client ID", self.registry.execute("spotify", "connect").message)
            browser.assert_not_called()
        for bad in [dict(TOKEN, scope="user-read-playback-state"), dict(TOKEN, expires_in=0), None]:
            with self.subTest(bad=bad), patch("skills.spotify_session.get_api_key", return_value=CLIENT), \
                 patch("skills.spotify_session._browser_consent", return_value=bad):
                self.assertFalse(self.registry.execute("spotify", "connect").ok)
            self.assertEqual(self.ctx.spotify.status(), "not connected")
        self.connect_spotify()
        self.assertEqual(self.ctx.spotify.status(), "connected")
        self.assertNotIn("not-saved", repr(self.ctx.spotify._grant))

    def test_spotify_search_and_player_requests(self):
        self.connect_spotify()
        search = {"tracks": {"items": [{"id": TRACK, "name": "Example track\x1b[2J", "artists": [{"name": "Example artist"}]},
                                       {"id": "bad", "name": "invalid track"}]}}
        with patch("skills.spotify_session._http", return_value=search) as api:
            result = self.registry.execute("spotify", "search Example title")
        self.assertTrue(result.ok)
        self.assertIn("Example artist", result.message)
        self.assertIn("spotify:track:" + TRACK, result.message)
        self.assertIn("https://open.spotify.com/track/" + TRACK, result.message)
        self.assertNotIn("\x1b", result.message)
        self.assertNotIn("invalid track", result.message)
        self.assertEqual(api.call_args.args, ("GET", ss.API_BASE + "/search"))
        self.assertEqual(api.call_args.kwargs["params"], {"q": "Example title", "type": "track", "limit": 5})
        active = {"is_playing": True, "currently_playing_type": "track",
                  "item": {"name": "A tune", "id": TRACK}, "device": {"name": "My device"}}
        with patch("skills.spotify_session._http", return_value=active):
            self.assertIn("A tune", self.registry.execute("spotify", "now").message)
        with patch("skills.spotify_session._http", return_value=None):
            self.assertIn("No active Spotify playback", self.registry.execute("spotify", "now").message)
        for cmd, method, path, payload in [
            ("play spotify:track:" + TRACK, "PUT", "/me/player/play", {"uris": ["spotify:track:" + TRACK]}),
            ("play", "PUT", "/me/player/play", None),
            ("pause", "PUT", "/me/player/pause", None),
            ("next", "POST", "/me/player/next", None),
            ("previous", "POST", "/me/player/previous", None),
        ]:
            with self.subTest(cmd=cmd), patch("skills.spotify_session._http", return_value=None) as api:
                self.assertTrue(self.registry.execute("spotify", cmd).ok)
            api.assert_called_once()
            self.assertEqual(api.call_args.args, (method, ss.API_BASE + path))
            self.assertEqual(api.call_args.kwargs["payload"], payload)

    def test_spotify_invalid_and_unauthorized_actions_do_not_request(self):
        with patch("skills.spotify_session._http") as api:
            self.assertFalse(self.registry.execute("spotify", "play").ok)
            api.assert_not_called()
        self.connect_spotify()
        with patch("skills.spotify_session._http") as api:
            for value in ["play https://evil.example/track", "play invalid", "next extra", "search "]:
                self.assertEqual(self.registry.execute("spotify", value).status, "invalid_input")
            with self.assertRaises(ValueError):
                self.ctx.spotify.request("delete")
            api.assert_not_called()

    def test_spotify_expiry_revocation_and_account_switch(self):
        self.connect_spotify()
        owner, token, _ = self.ctx.spotify._grant
        self.ctx.spotify._grant = (owner, token, 0)
        with patch("skills.spotify_session._http") as api:
            self.assertFalse(self.registry.execute("spotify", "now").ok)
            api.assert_not_called()
        self.connect_spotify()
        with patch("skills.spotify_session._http", side_effect=ss.SpotifyError("Expired", 401)):
            self.assertFalse(self.registry.execute("spotify", "now").ok)
        self.assertEqual(self.ctx.spotify.status(), "not connected")
        self.connect_spotify()
        self.owner = "other@example.org"
        self.assertEqual(self.ctx.spotify.status(), "not connected")

    def test_local_selected_folder_search_never_reads_contents_or_outside(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            selected = base / "Selected Folder"
            selected.mkdir()
            nested = selected / "Classes"
            nested.mkdir()
            (nested / "Important PROJECT  Notes.txt").write_text("SECRET_CONTENT_DO_NOT_READ")
            (nested / "unrelated.txt").write_text("PROJECT INSIDE ONLY")
            (selected / ".project-secret").write_text("hidden")
            outside = base / "outside"
            outside.mkdir()
            (outside / "project-outside.txt").write_text("Outside")
            try:
                (selected / "linkdir").symlink_to(outside, target_is_directory=True)
                (selected / "project-link.txt").symlink_to(outside / "project-outside.txt")
            except OSError:
                pass
            self.assertTrue(self.add_folder('"' + str(selected) + '"').ok)
            with patch("builtins.open", side_effect=AssertionError("Must not open content")), \
                 patch("io.open", side_effect=AssertionError("Must not read content")), \
                 patch("skills.google_session._request_json") as api:
                result = self.registry.execute("files", "local project")
                api.assert_not_called()
            self.assertTrue(result.ok)
            self.assertIn("Important PROJECT  Notes.txt", result.message)
            for absent in ["SECRET_CONTENT", "unrelated.txt", ".project-secret", "project-outside", "project-link"]:
                self.assertNotIn(absent, result.message)
            self.assertIn("no file contents", result.message)
            self.assertIn(str(selected), self.registry.execute("files", "folders").message)
            self.assertIn("No files were modified", self.registry.execute("files", "remove 1").message)
            self.assertFalse(self.registry.execute("files", "local project").ok)
            self.assertTrue((nested / "Important PROJECT  Notes.txt").exists())

    def test_windows_reparse_and_hidden_flags_are_excluded(self):
        for flag in (stat.FILE_ATTRIBUTE_REPARSE_POINT, stat.FILE_ATTRIBUTE_HIDDEN):
            self.assertTrue(lf._excluded(SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=flag), "visible"))
        self.assertFalse(lf._excluded(SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0), "visible"))

    def test_local_selection_cancel_overlap_and_root_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            child = root / "subfolder"
            child.mkdir()
            self.assertIn("Cancelled", self.add_folder(root, "NO").message)
            self.assertIn("No folders selected", self.registry.execute("files", "folders").message)
            self.assertTrue(self.add_folder(root).ok)
            self.assertFalse(self.add_folder(child).ok)
            self.assertFalse(self.add_folder(root.anchor).ok)
            self.assertFalse(self.add_folder("relative/path").ok)

    def test_local_replaced_root_skipped_and_limit_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            chosen = base / "chosen"
            chosen.mkdir()
            for index in range(4):
                (chosen / f"project-{index}.txt").touch()
            self.assertTrue(self.add_folder(chosen).ok)
            with patch.object(lf, "MAX_RESULTS", 2):
                result = self.registry.execute("files", "local project")
            self.assertIn("2 match(es)", result.message)
            self.assertIn("Partial results", result.message)
            chosen.rename(base / "old")
            chosen.mkdir()
            (chosen / "project-replaced.txt").touch()
            result = self.registry.execute("files", "local project")
            self.assertNotIn("project-replaced.txt", result.message)
            self.assertIn("changed location", result.message)

    def test_drive_filename_prefix_only_and_field_mask(self):
        self.connect_drive()
        fake_data = {"files": [
            {"name": "quinn's paper", "mimeType": "application/pdf",
             "modifiedTime": "2030-01-01T00:00:00Z", "size": "100", "content": "SECRET_BODY"},
            {"name": "Folder", "mimeType": "application/vnd.google-apps.folder"},
        ], "nextPageToken": "cursor"}
        with patch("skills.google_session._request_json", return_value=fake_data) as api:
            result = self.registry.execute("files", "drive quinn's \\ paper")
        self.assertTrue(result.ok)
        self.assertIn("quinn's paper", result.message)
        self.assertIn("100 bytes", result.message)
        self.assertNotIn("SECRET_BODY", result.message)
        self.assertIn("Partial results", result.message)
        url, token, params, payload = api.call_args.args
        self.assertEqual(url, gs.DRIVE_URL)
        self.assertEqual(params["q"], "trashed = false and name contains 'quinn\\'s \\\\ paper'")
        self.assertEqual(params["fields"], gs.DRIVE_FIELDS)
        self.assertEqual(params["spaces"], "drive")
        self.assertNotIn("fullText", params["q"])
        self.assertNotIn("alt", params)
        self.assertIsNone(payload)

    def test_drive_content_access_and_other_scopes_blocked(self):
        self.connect_drive()
        params = {"q": "trashed = false and name contains 'x'", "fields": gs.DRIVE_FIELDS, "spaces": "drive", "corpora": "user", "pageSize": 20}
        with patch("skills.google_session._request_json") as api:
            for url, query in [(gs.DRIVE_URL + "/secret", {"alt": "media"}),
                               (gs.DRIVE_URL, {**params, "alt": "media"}),
                               (gs.DRIVE_URL, {**params, "spaces": "appDataFolder"}),
                               (gs.DRIVE_URL, {**params, "fields": "*"}),
                               (gs.DRIVE_URL, {**params, "q": "trashed = false and name contains 'x' or fullText contains 'y'"})]:
                with self.assertRaises(ValueError):
                    self.ctx.request("drive-metadata", url, query)
            self.assertFalse(self.registry.execute("gmail", "inbox").ok)
            api.assert_not_called()

    def test_all_private_state_clears_on_vault_lock_and_account_change(self):
        with tempfile.TemporaryDirectory() as directory:
            self.connect_spotify()
            self.connect_drive()
            self.assertTrue(self.add_folder(directory).ok)
            self.ctx.clear()
            self.assertEqual(self.ctx.spotify.status(), "not connected")
            self.assertEqual(self.ctx.status("drive-metadata"), "not connected")
            self.assertIn("No folders selected", self.registry.execute("files", "folders").message)
            self.connect_spotify()
            self.connect_drive()
            self.assertTrue(self.add_folder(directory).ok)
            self.owner = "different@example.com"
            self.assertEqual(self.ctx.spotify.status(), "not connected")
            self.assertEqual(self.ctx.status("drive-metadata"), "not connected")
            self.assertIn("No folders selected", self.registry.execute("files", "folders").message)
            self.unlocked = False
            self.assertFalse(self.registry.execute("files", "folders").ok)


class SpotifyTransportTests(unittest.TestCase):
    def test_pkce_authorize_token_and_scopes(self):
        with patch("skills.spotify_session._local_code", return_value="fake-code") as callback, \
             patch("skills.spotify_session._http", return_value=TOKEN) as api:
            self.assertEqual(ss._browser_consent(CLIENT), TOKEN)
        auth_url, state = callback.call_args.args
        query = parse_qs(urlsplit(auth_url).query)
        self.assertEqual(query["redirect_uri"], [ss.REDIRECT_URI])
        self.assertEqual(set(query["scope"][0].split()), ss.SCOPES)
        self.assertEqual(query["state"], [state])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        form = api.call_args.kwargs["form"]
        self.assertEqual(api.call_args.args, ("POST", ss.TOKEN_URL))
        self.assertEqual(ss._challenge(form["code_verifier"]), query["code_challenge"][0])
        self.assertGreaterEqual(len(form["code_verifier"]), 43)
        self.assertNotIn("code_verifier", query)
        self.assertNotIn("client_secret", form)
        self.assertEqual(form["redirect_uri"], ss.REDIRECT_URI)

    def test_loopback_rejects_wrong_state_and_path(self):
        self.assertEqual(ss._callback_value("/callback?state=abc&code=code123", "abc"), ("ok", "code123"))
        self.assertEqual(ss._callback_value("/callback?state=abc&error=access_denied", "abc"), ("denied", None))
        for path in ["/callback?state=wrong&code=code123", "/wrong?state=abc&code=code123",
                     "/callback?state=abc&state=abc&code=c", "/callback?state=abc&code=", "/callback?state=abc&code=a&code=b",
                     "https://evil.example/callback?state=abc&code=c"]:
            self.assertIsNone(ss._callback_value(path, "abc"))

    def test_transport_handles_204_bearer_json_and_no_redirect(self):
        with patch("skills.spotify_session.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value.__enter__.return_value.status = 204
            result = ss._http("PUT", ss.API_BASE + "/me/player/play", token="fake-secret",
                              payload={"uris": ["spotify:track:" + TRACK]})
        self.assertIsNone(result)
        req = opener.open.call_args.args[0]
        self.assertEqual(req.get_method(), "PUT")
        self.assertEqual(req.get_header("Authorization"), "Bearer fake-secret")
        self.assertNotIn("fake-secret", req.full_url)
        self.assertEqual(json.loads(req.data), {"uris": ["spotify:track:" + TRACK]})
        self.assertEqual(opener.open.call_args.kwargs["timeout"], ss.TIMEOUT)
        self.assertIsNone(factory.call_args.args[0].redirect_request(None, None, 302, "", {}, "https://evil.example/"))

    def test_http_429_and_network_failure_no_retry_or_secret_leak(self):
        for failure, message in [
            (HTTPError("https://example.org", 429, "raw-secret", {"Retry-After": "12"}, io.BytesIO(b"private")), "Wait at least 12"),
            (HTTPError("https://example.org", 403, "raw-secret", {}, io.BytesIO(b"private")), "Premium"),
            (URLError("raw-secret"), "did not confirm"),
        ]:
            with self.subTest(failure=failure), patch("skills.spotify_session.build_opener") as factory:
                factory.return_value.open.side_effect = failure
                with self.assertRaises(ss.SpotifyError) as caught:
                    ss._http("POST", ss.API_BASE + "/me/player/next", token="dummy")
                self.assertIn(message, str(caught.exception))
                self.assertNotIn("raw-secret", str(caught.exception))
                factory.return_value.open.assert_called_once()


if __name__ == "__main__":
    unittest.main()

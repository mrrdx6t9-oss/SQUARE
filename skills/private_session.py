"""Tie all private skill permissions to the lifetime of SQUARE's Vault session."""
from .google_session import GoogleSkillSession
from .local_files import LocalFileSession
from .spotify_session import SpotifySkillSession


class PrivateSkillSession(GoogleSkillSession):
    def __init__(self, authorize_google, authorize_vault):
        super().__init__(authorize_google)
        self.spotify = SpotifySkillSession(authorize_vault)
        self.local_files = LocalFileSession(authorize_vault)

    def clear(self):
        super().clear()
        self.spotify.clear()
        self.local_files.clear()

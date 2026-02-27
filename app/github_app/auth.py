"""GitHub App authentication — JWT generation and installation token management."""

import logging

from github import Auth, Github, GithubIntegration

from app.config import get_settings

logger = logging.getLogger(__name__)

_integration: GithubIntegration | None = None


def _get_integration() -> GithubIntegration:
    global _integration
    if _integration is None:
        settings = get_settings()
        auth = Auth.AppAuth(settings.GITHUB_APP_ID, settings.GITHUB_PRIVATE_KEY)
        _integration = GithubIntegration(auth=auth)
    return _integration


def get_github_client() -> Github:
    """
    Get an authenticated PyGithub client for the configured installation.

    PyGithub handles token refresh automatically — the installation token
    is valid for 1 hour and is refreshed when it expires.
    """
    settings = get_settings()
    integration = _get_integration()
    return integration.get_github_for_installation(settings.GITHUB_INSTALLATION_ID)


def get_app_slug() -> str:
    """Get the app's slug (used to identify bot-authored actions)."""
    integration = _get_integration()
    return integration.get_app().slug

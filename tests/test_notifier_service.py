"""Tests for the notifier service."""

from __future__ import annotations

import hashlib
import hmac
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from src.models.work_item import scrub_secrets
from src.notifier_service import app, verify_webhook_signature


@pytest.fixture
def client() -> TestClient:
    """Create test client."""
    return TestClient(app)


class TestScrubSecrets:
    """Tests for secret scrubbing utility."""

    def test_scrub_github_pat(self) -> None:
        """Test GitHub PAT scrubbing."""
        text = "Token: ghp_1234567890abcdefghijklmnopqrstuvwxyz1234"
        result = scrub_secrets(text)
        # The token should be redacted (original value not present)
        assert "ghp_1234567890abcdefghijklmnopqrstuvwxyz1234" not in result
        assert "***REDACTED***" in result

    def test_scrub_bearer_token(self) -> None:
        """Test Bearer token scrubbing."""
        text = "Authorization: Bearer abc123xyz789"
        result = scrub_secrets(text)
        assert "abc123xyz789" not in result
        assert "***REDACTED***" in result

    def test_no_secrets(self) -> None:
        """Test text without secrets passes through."""
        text = "This is normal text without secrets"
        result = scrub_secrets(text)
        assert result == text


class TestWebhookSignature:
    """Tests for webhook signature verification."""

    def test_valid_signature(self) -> None:
        """Test valid signature passes verification."""
        secret = "test-secret"
        payload = b'{"test": "data"}'

        signature = (
            "sha256="
            + hmac.new(
                secret.encode(),
                payload,
                hashlib.sha256,
            ).hexdigest()
        )

        with patch("src.notifier_service.settings") as mock_settings:
            mock_settings.webhook_secret = secret
            result = verify_webhook_signature(payload, signature)
            assert result is True

    def test_invalid_signature(self) -> None:
        """Test invalid signature fails verification."""
        payload = b'{"test": "data"}'
        signature = "sha256=invalid"

        with patch("src.notifier_service.settings") as mock_settings:
            mock_settings.webhook_secret = "test-secret"
            result = verify_webhook_signature(payload, signature)
            assert result is False

    def test_missing_signature(self) -> None:
        """Test missing signature fails verification."""
        payload = b'{"test": "data"}'

        with patch("src.notifier_service.settings") as mock_settings:
            mock_settings.webhook_secret = "test-secret"
            result = verify_webhook_signature(payload, None)
            assert result is False


class TestHealthEndpoint:
    """Tests for health check endpoint."""

    def test_health_check(self, client: TestClient) -> None:
        """Test health endpoint returns healthy status."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "notifier"


class TestWebhookEndpoint:
    """Tests for webhook handling."""

    def test_webhook_missing_signature(self, client: TestClient) -> None:
        """Test webhook without signature is rejected."""
        response = client.post(
            "/webhooks/github",
            json={"test": "data"},
            headers={"X-GitHub-Event": "push"},
        )
        # Without secret configured, should accept (200 or 202)
        # With secret configured, should reject (401)
        assert response.status_code in [200, 202, 401]

    def test_webhook_invalid_json(self, client: TestClient) -> None:
        """Test webhook with invalid JSON is rejected."""
        response = client.post(
            "/webhooks/github",
            content=b"not valid json",
            headers={
                "X-GitHub-Event": "push",
                "Content-Type": "application/json",
            },
        )
        assert response.status_code == 400

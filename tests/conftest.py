"""Test configuration and shared fixtures."""

from __future__ import annotations

import pytest


@pytest.fixture
def sample_issue_payload() -> dict:
    """Sample GitHub issue webhook payload."""
    return {
        "action": "opened",
        "issue": {
            "id": 123456789,
            "number": 42,
            "title": "[Application Plan] Test Feature",
            "body": "This is a test issue body.",
            "state": "open",
            "html_url": "https://github.com/test-owner/test-repo/issues/42",
            "user": {
                "login": "testuser",
                "id": 987654321,
            },
            "labels": [
                {"name": "enhancement"},
            ],
            "assignees": [],
            "created_at": "2024-01-15T10:30:00Z",
            "updated_at": "2024-01-15T10:30:00Z",
        },
        "repository": {
            "id": 111222333,
            "name": "test-repo",
            "full_name": "test-owner/test-repo",
            "html_url": "https://github.com/test-owner/test-repo",
            "private": False,
        },
        "sender": {
            "login": "testuser",
            "id": 987654321,
        },
    }


@pytest.fixture
def sample_work_item() -> dict:
    """Sample work item data."""
    return {
        "id": 42,
        "title": "Test Task",
        "body": "Test task body with secret: ghp_1234567890abcdefghijklmnopqrstuvwxyz",
        "repository": "test-owner/test-repo",
        "labels": ["agent:queued", "enhancement"],
        "assignees": [],
    }

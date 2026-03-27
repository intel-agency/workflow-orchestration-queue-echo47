"""Tests for the GitHub queue implementation."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from src.models.work_item import WorkItem, WorkItemStatus
from src.queue.github_queue import GitHubQueue


@pytest.fixture
def mock_httpx_client() -> MagicMock:
    """Create mock HTTP client."""
    client = MagicMock(spec=httpx.AsyncClient)
    client.get = AsyncMock()
    client.post = AsyncMock()
    client.patch = AsyncMock()
    client.aclose = AsyncMock()
    return client


@pytest.fixture
def github_queue(mock_httpx_client: MagicMock) -> GitHubQueue:
    """Create GitHubQueue with mocked client."""
    queue = GitHubQueue(
        token="test-token",
        repository="owner/repo",
    )
    queue._client = mock_httpx_client
    return queue


@pytest.mark.asyncio
class TestGitHubQueue:
    """Tests for GitHubQueue implementation."""

    async def test_discover_queued_tasks(
        self, github_queue: GitHubQueue, mock_httpx_client: MagicMock
    ) -> None:
        """Test discovering queued tasks from GitHub."""
        mock_response = MagicMock()
        mock_response.json.return_value = [
            {
                "number": 42,
                "title": "Test Task",
                "body": "Test body",
                "labels": [{"name": "agent:queued"}],
                "assignees": [],
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z",
                "html_url": "https://github.com/owner/repo/issues/42",
            }
        ]
        mock_response.raise_for_status = MagicMock()
        mock_httpx_client.get.return_value = mock_response

        tasks = await github_queue.discover_queued_tasks()

        assert len(tasks) == 1
        assert tasks[0].id == 42
        assert tasks[0].title == "Test Task"
        assert tasks[0].has_label("agent:queued")

    async def test_discover_empty_queue(
        self, github_queue: GitHubQueue, mock_httpx_client: MagicMock
    ) -> None:
        """Test empty queue returns empty list."""
        mock_response = MagicMock()
        mock_response.json.return_value = []
        mock_response.raise_for_status = MagicMock()
        mock_httpx_client.get.return_value = mock_response

        tasks = await github_queue.discover_queued_tasks()

        assert len(tasks) == 0

    async def test_claim_task_success(
        self, github_queue: GitHubQueue, mock_httpx_client: MagicMock
    ) -> None:
        """Test successful task claim with verify."""
        work_item = WorkItem(
            id=42,
            title="Test",
            repository="owner/repo",
        )

        # Mock assign call
        assign_response = MagicMock()
        assign_response.raise_for_status = MagicMock()
        mock_httpx_client.patch.return_value = assign_response

        # Mock verify call
        verify_response = MagicMock()
        verify_response.json.return_value = {"assignees": [{"login": "sentinel-001"}]}
        verify_response.raise_for_status = MagicMock()
        mock_httpx_client.get.return_value = verify_response

        result = await github_queue.claim_task(work_item, "sentinel-001")

        assert result is True

    async def test_claim_task_race_condition(
        self, github_queue: GitHubQueue, mock_httpx_client: MagicMock
    ) -> None:
        """Task claim fails when another sentinel claims first."""
        work_item = WorkItem(
            id=42,
            title="Test",
            repository="owner/repo",
        )

        # Mock assign call
        assign_response = MagicMock()
        assign_response.raise_for_status = MagicMock()
        mock_httpx_client.patch.return_value = assign_response

        # Mock verify call - different assignee
        verify_response = MagicMock()
        verify_response.json.return_value = {"assignees": [{"login": "sentinel-002"}]}
        verify_response.raise_for_status = MagicMock()
        mock_httpx_client.get.return_value = verify_response

        result = await github_queue.claim_task(work_item, "sentinel-001")

        assert result is False

    async def test_update_status(
        self, github_queue: GitHubQueue, mock_httpx_client: MagicMock
    ) -> None:
        """Test status update via label management."""
        work_item = WorkItem(
            id=42,
            title="Test",
            repository="owner/repo",
            labels=["agent:queued", "enhancement"],
        )

        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_httpx_client.patch.return_value = mock_response
        mock_httpx_client.post.return_value = mock_response

        result = await github_queue.update_status(
            work_item,
            WorkItemStatus.IN_PROGRESS,
            message="Starting",
        )

        assert result is True
        assert work_item.status == WorkItemStatus.IN_PROGRESS

    async def test_add_comment_scrubs_secrets(
        self, github_queue: GitHubQueue, mock_httpx_client: MagicMock
    ) -> None:
        """Test that comments have secrets scrubbed."""
        work_item = WorkItem(
            id=42,
            title="Test",
            repository="owner/repo",
        )

        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_httpx_client.post.return_value = mock_response

        # Comment with secret
        original_token = "ghp_1234567890abcdefghijklmnopqrstuvwxyz1234"
        await github_queue.add_comment(
            work_item,
            f"Token: {original_token}",
        )

        # Verify the posted body was scrubbed - original token should not be present
        call_args = mock_httpx_client.post.call_args
        posted_body = call_args[1]["json"]["body"]
        assert original_token not in posted_body
        assert "***REDACTED***" in posted_body

    async def test_close(self, github_queue: GitHubQueue) -> None:
        """Test client cleanup."""
        await github_queue.close()
        # Should not raise

"""Tests for the orchestrator sentinel."""

from __future__ import annotations

import asyncio
import contextlib
from unittest.mock import AsyncMock, patch

import pytest

from src.models.work_item import TaskType, WorkItem, WorkItemStatus
from src.orchestrator_sentinel import SentinelOrchestrator, Settings


class TestWorkItem:
    """Tests for WorkItem model."""

    def test_work_item_creation(self) -> None:
        """Test basic work item creation."""
        item = WorkItem(
            id=42,
            title="Test Task",
            body="Test body",
            repository="owner/repo",
        )
        assert item.id == 42
        assert item.status == WorkItemStatus.QUEUED

    def test_classify_application_plan(self) -> None:
        """Test classification of application plan tasks."""
        item = WorkItem(
            id=1,
            title="[Application Plan] New Feature",
            repository="owner/repo",
        )
        assert item.classify_task_type() == TaskType.APPLICATION_PLAN

    def test_classify_bugfix(self) -> None:
        """Test classification of bugfix tasks."""
        item = WorkItem(
            id=1,
            title="Fix the bug in login",
            repository="owner/repo",
        )
        assert item.classify_task_type() == TaskType.BUGFIX

    def test_has_label(self) -> None:
        """Test label checking."""
        item = WorkItem(
            id=1,
            title="Test",
            repository="owner/repo",
            labels=["agent:queued", "enhancement"],
        )
        assert item.has_label("agent:queued") is True
        assert item.has_label("bug") is False

    def test_to_safe_dict(self) -> None:
        """Test safe export with secrets scrubbed."""
        original_token = "ghp_1234567890abcdefghijklmnopqrstuvwxyz1234"
        original_key = "sk-abcdefghijklmnopqrst"
        item = WorkItem(
            id=1,
            title=f"Test with {original_token}",
            body=f"Body with secret: {original_key}",
            repository="owner/repo",
        )
        safe = item.to_safe_dict()
        # Original secrets should not be present
        assert original_token not in str(safe)
        assert original_key not in str(safe)
        # Redaction markers should be present
        assert "***REDACTED***" in safe["title"]
        assert "***REDACTED***" in safe["body"]


class TestSentinelSettings:
    """Tests for sentinel settings."""

    def test_default_settings(self) -> None:
        """Test default settings values."""
        settings = Settings()
        assert settings.poll_interval == 60
        assert settings.sentinel_id == "sentinel-001"
        assert settings.max_worker_timeout == 95 * 60
        assert settings.heartbeat_interval == 5 * 60


@pytest.mark.asyncio
class TestSentinelOrchestrator:
    """Tests for SentinelOrchestrator."""

    async def test_sentinel_initialization(self) -> None:
        """Test sentinel initializes correctly."""
        with patch("src.orchestrator_sentinel.settings") as mock_settings:
            mock_settings.github_token = "test-token"
            mock_settings.repository = "owner/repo"
            mock_settings.poll_interval = 60

            sentinel = SentinelOrchestrator()
            assert sentinel.queue is not None
            assert sentinel.running is False

    async def test_heartbeat_loop(self) -> None:
        """Test heartbeat posting."""
        work_item = WorkItem(
            id=1,
            title="Test",
            repository="owner/repo",
        )

        with patch("src.orchestrator_sentinel.settings") as mock_settings:
            mock_settings.github_token = "test-token"
            mock_settings.repository = "owner/repo"
            mock_settings.heartbeat_interval = 0.1  # Fast for testing

            sentinel = SentinelOrchestrator()
            sentinel.current_task = work_item

            # Mock the queue
            sentinel.queue.add_comment = AsyncMock(return_value=True)

            # Run heartbeat loop briefly then cancel
            task = asyncio.create_task(sentinel._heartbeat_loop(work_item))
            await asyncio.sleep(0.15)  # Let it run once
            sentinel.current_task = None  # Stop the loop
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

            # Should have called add_comment at least once
            assert sentinel.queue.add_comment.called

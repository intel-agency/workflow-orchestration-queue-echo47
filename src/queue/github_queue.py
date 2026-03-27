"""Task queue abstraction and GitHub implementation.

This module defines the ITaskQueue interface for provider-agnostic
task management and the GitHubQueue implementation using GitHub Issues
as the backing store ("Markdown as a Database" philosophy).
"""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

import httpx

from src.models.work_item import WorkItem, WorkItemStatus, scrub_secrets

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class ITaskQueue(ABC):
    """Abstract base class for task queue implementations.

    This interface provides a provider-agnostic abstraction for
    task queue operations, enabling future support for Linear,
    Notion, or internal queue backends.
    """

    @abstractmethod
    async def discover_queued_tasks(self) -> list[WorkItem]:
        """Retrieve all tasks currently in queued state.

        Returns:
            List of WorkItem instances with QUEUED status.
        """
        ...

    @abstractmethod
    async def claim_task(self, work_item: WorkItem, assignee: str) -> bool:
        """Attempt to claim a task for processing.

        Implements the assign-then-verify pattern to prevent
        race conditions in distributed scenarios.

        Args:
            work_item: The work item to claim.
            assignee: Identifier for the claiming agent.

        Returns:
            True if claim was successful.
        """
        ...

    @abstractmethod
    async def update_status(
        self, work_item: WorkItem, status: WorkItemStatus, message: str | None = None
    ) -> bool:
        """Update the status of a work item.

        Args:
            work_item: The work item to update.
            status: New status to apply.
            message: Optional status message/comment.

        Returns:
            True if update was successful.
        """
        ...

    @abstractmethod
    async def add_comment(self, work_item: WorkItem, body: str) -> bool:
        """Add a comment to a work item.

        Args:
            work_item: The work item to comment on.
            body: Comment body (will be scrubbed for secrets).

        Returns:
            True if comment was added successfully.
        """
        ...


class GitHubQueue(ITaskQueue):
    """GitHub Issues-based task queue implementation.

    Uses GitHub Issues as the backing store for task state,
    with labels representing status in the state machine.
    """

    API_BASE = "https://api.github.com"

    def __init__(
        self,
        token: str,
        repository: str,
        poll_interval: int = 60,
    ):
        """Initialize GitHub queue client.

        Args:
            token: GitHub API token (GitHub App installation token recommended).
            repository: Repository in owner/repo format.
            poll_interval: Seconds between polling cycles.
        """
        self.token = token
        self.repository = repository
        self.poll_interval = poll_interval
        self._client = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=30.0,
        )

    async def close(self) -> None:
        """Close the HTTP client connection."""
        await self._client.aclose()

    def _get_issue_url(self, issue_number: int | None = None) -> str:
        """Build GitHub API URL for issues endpoint.

        Args:
            issue_number: Optional specific issue number.

        Returns:
            Full API URL string.
        """
        base = f"{self.API_BASE}/repos/{self.repository}/issues"
        if issue_number:
            return f"{base}/{issue_number}"
        return base

    async def discover_queued_tasks(self) -> list[WorkItem]:
        """Query GitHub for issues with agent:queued label.

        Returns:
            List of WorkItem instances in queued state.
        """
        url = self._get_issue_url()
        params = {
            "labels": WorkItemStatus.QUEUED.value,
            "state": "open",
            "per_page": 100,
        }

        logger.info(f"Discovering queued tasks from {self.repository}")

        try:
            response = await self._client.get(url, params=params)
            response.raise_for_status()
            issues = response.json()

            work_items = []
            for issue in issues:
                work_item = WorkItem(
                    id=issue["number"],
                    title=issue["title"],
                    body=issue.get("body"),
                    repository=self.repository,
                    labels=[label["name"] for label in issue.get("labels", [])],
                    assignees=[a["login"] for a in issue.get("assignees", [])],
                    created_at=issue.get("created_at"),
                    updated_at=issue.get("updated_at"),
                    html_url=issue.get("html_url"),
                )
                work_item.task_type = work_item.classify_task_type()
                work_items.append(work_item)

            logger.info(f"Discovered {len(work_items)} queued tasks")
            return work_items

        except httpx.HTTPStatusError as e:
            logger.error(f"GitHub API error: {e}")
            return []

    async def claim_task(self, work_item: WorkItem, assignee: str) -> bool:
        """Claim a task using assign-then-verify pattern.

        Args:
            work_item: Work item to claim.
            assignee: GitHub username to assign.

        Returns:
            True if claim successful and verified.
        """
        url = self._get_issue_url(work_item.id)

        # Step 1: Assign the issue
        try:
            response = await self._client.patch(
                url,
                json={"assignees": [assignee]},
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to assign issue {work_item.id}: {e}")
            return False

        # Step 2: Verify assignment (prevent race conditions)
        await asyncio.sleep(0.5)  # Brief delay for propagation

        try:
            verify_response = await self._client.get(url)
            verify_response.raise_for_status()
            issue = verify_response.json()

            assignees = [a["login"] for a in issue.get("assignees", [])]
            if assignee in assignees:
                logger.info(f"Successfully claimed issue {work_item.id}")
                return True
            else:
                logger.warning(
                    f"Claim verification failed for issue {work_item.id}: "
                    f"expected {assignee}, got {assignees}"
                )
                return False

        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to verify claim for issue {work_item.id}: {e}")
            return False

    async def update_status(
        self, work_item: WorkItem, status: WorkItemStatus, message: str | None = None
    ) -> bool:
        """Update work item status via label management.

        Removes old status labels and applies new one.

        Args:
            work_item: Work item to update.
            status: New status to apply.
            message: Optional comment to add.

        Returns:
            True if update successful.
        """
        url = self._get_issue_url(work_item.id)

        # Remove all status labels and add new one
        status_labels = [s.value for s in WorkItemStatus]
        new_labels = [label for label in work_item.labels if label not in status_labels]
        new_labels.append(status.value)

        try:
            response = await self._client.patch(
                url,
                json={"labels": new_labels},
            )
            response.raise_for_status()
            work_item.status = status
            work_item.labels = new_labels
            logger.info(f"Updated issue {work_item.id} status to {status.value}")

            if message:
                await self.add_comment(work_item, message)

            return True

        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to update status for issue {work_item.id}: {e}")
            return False

    async def add_comment(self, work_item: WorkItem, body: str) -> bool:
        """Add a comment to a GitHub issue.

        Secrets are automatically scrubbed before posting.

        Args:
            work_item: Work item to comment on.
            body: Comment body.

        Returns:
            True if comment added successfully.
        """
        url = f"{self._get_issue_url(work_item.id)}/comments"
        safe_body = scrub_secrets(body)

        try:
            response = await self._client.post(
                url,
                json={"body": safe_body},
            )
            response.raise_for_status()
            logger.info(f"Added comment to issue {work_item.id}")
            return True

        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to add comment to issue {work_item.id}: {e}")
            return False

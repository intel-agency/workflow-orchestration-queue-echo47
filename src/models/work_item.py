"""Work item model for task orchestration.

This module defines the unified WorkItem representation used across
the orchestration system, including task types, status tracking,
and secret scrubbing utilities.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class TaskType(StrEnum):
    """Enumeration of supported task types."""

    APPLICATION_PLAN = "application_plan"
    BUGFIX = "bugfix"
    FEATURE = "feature"
    REFACTOR = "refactor"
    DOCUMENTATION = "documentation"
    UNKNOWN = "unknown"


class WorkItemStatus(StrEnum):
    """Work item status state machine.

    State transitions:
        queued -> in_progress -> success
                         |
                         v
                       error
                         |
                         v
                    infra_failure
                         |
                         v
                   stalled_budget
    """

    QUEUED = "agent:queued"
    IN_PROGRESS = "agent:in-progress"
    SUCCESS = "agent:success"
    ERROR = "agent:error"
    INFRA_FAILURE = "agent:infra-failure"
    STALLED_BUDGET = "agent:stalled-budget"


# Secret patterns to scrub from logs and public output
SECRET_PATTERNS = [
    # GitHub Personal Access Tokens (classic: 40 chars, fine-grained varies)
    (r"ghp_[A-Za-z0-9_]{35,}", "ghp_***REDACTED***"),
    (r"ghs_[A-Za-z0-9_]{35,}", "ghs_***REDACTED***"),
    (r"gho_[A-Za-z0-9_]{35,}", "gho_***REDACTED***"),
    (r"github_pat_[A-Za-z0-9_]{22}_[A-Za-z0-9_]{40,}", "github_pat_***REDACTED***"),
    # Generic API keys
    (r"sk-[A-Za-z0-9]{20,}", "sk-***REDACTED***"),
    # Bearer tokens in headers
    (r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", "Bearer ***REDACTED***"),
    (r"token\s+[A-Za-z0-9\-._~+/]+=*", "token ***REDACTED***"),
    # ZhipuAI keys
    (r"[A-Za-z0-9]{32}\.[A-Za-z0-9]{8}\.[A-Za-z0-9]{32}", "***ZHIPU_KEY_REDACTED***"),
]


def scrub_secrets(text: str) -> str:
    """Remove sensitive credentials from text.

    Args:
        text: Input string that may contain secrets.

    Returns:
        String with secrets replaced by redaction markers.
    """
    result = text
    for pattern, replacement in SECRET_PATTERNS:
        result = re.sub(pattern, replacement, result)
    return result


class WorkItem(BaseModel):
    """Unified work item representation for task orchestration.

    This model captures all relevant information about a task
    derived from GitHub Issues, including metadata for tracking
    execution state and relationships.
    """

    id: int = Field(..., description="GitHub issue number")
    title: str = Field(..., description="Issue title")
    body: str | None = Field(None, description="Issue body/description")
    repository: str = Field(..., description="Repository in owner/repo format")
    task_type: TaskType = Field(TaskType.UNKNOWN, description="Classified task type")
    status: WorkItemStatus = Field(WorkItemStatus.QUEUED, description="Current work item status")
    labels: list[str] = Field(default_factory=list, description="Applied labels")
    assignees: list[str] = Field(default_factory=list, description="Assigned users")
    created_at: str | None = Field(None, description="ISO timestamp of creation")
    updated_at: str | None = Field(None, description="ISO timestamp of last update")
    html_url: str | None = Field(None, description="GitHub issue URL")
    source_event: str | None = Field(None, description="Originating webhook event type")

    def to_safe_dict(self) -> dict[str, Any]:
        """Export work item with secrets scrubbed.

        Returns:
            Dictionary representation safe for logging.
        """
        data = self.model_dump()
        if data.get("body"):
            data["body"] = scrub_secrets(data["body"])
        if data.get("title"):
            data["title"] = scrub_secrets(data["title"])
        return data

    def has_label(self, label: str) -> bool:
        """Check if work item has a specific label.

        Args:
            label: Label name to check for.

        Returns:
            True if label is present.
        """
        return label in self.labels

    def classify_task_type(self) -> TaskType:
        """Classify task type based on title and body content.

        Returns:
            Determined TaskType based on content analysis.
        """
        content = f"{self.title} {self.body or ''}".lower()

        if "[application plan]" in content:
            return TaskType.APPLICATION_PLAN
        if "[bugfix]" in content or "bug" in content or "fix" in content:
            return TaskType.BUGFIX
        if "[feature]" in content or "feature" in content:
            return TaskType.FEATURE
        if "[refactor]" in content or "refactor" in content:
            return TaskType.REFACTOR
        if "[docs]" in content or "documentation" in content:
            return TaskType.DOCUMENTATION

        return TaskType.UNKNOWN

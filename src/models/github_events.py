"""GitHub webhook event payload schemas.

This module defines Pydantic models for parsing and validating
GitHub webhook payloads received by the notifier service.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class GitHubUser(BaseModel):
    """GitHub user information."""

    login: str = Field(..., description="Username")
    id: int = Field(..., description="User ID")
    html_url: str | None = Field(None, description="Profile URL")


class GitHubRepository(BaseModel):
    """GitHub repository information."""

    id: int = Field(..., description="Repository ID")
    name: str = Field(..., description="Repository name")
    full_name: str = Field(..., description="Full name (owner/repo)")
    owner: GitHubUser | None = Field(None, description="Repository owner")
    html_url: str | None = Field(None, description="Repository URL")
    clone_url: str | None = Field(None, description="HTTPS clone URL")
    ssh_url: str | None = Field(None, description="SSH clone URL")
    private: bool = Field(False, description="Whether repository is private")
    default_branch: str = Field("main", description="Default branch name")


class GitHubIssue(BaseModel):
    """GitHub issue information."""

    id: int = Field(..., description="Issue ID")
    number: int = Field(..., description="Issue number")
    title: str = Field(..., description="Issue title")
    body: str | None = Field(None, description="Issue body")
    state: str = Field(..., description="Issue state (open/closed)")
    html_url: str | None = Field(None, description="Issue URL")
    user: GitHubUser | None = Field(None, description="Issue author")
    labels: list[dict[str, Any]] = Field(default_factory=list, description="Applied labels")
    assignees: list[GitHubUser] = Field(default_factory=list, description="Assigned users")
    created_at: str | None = Field(None, description="Creation timestamp")
    updated_at: str | None = Field(None, description="Last update timestamp")


class GitHubPullRequest(BaseModel):
    """GitHub pull request information."""

    id: int = Field(..., description="PR ID")
    number: int = Field(..., description="PR number")
    title: str = Field(..., description="PR title")
    body: str | None = Field(None, description="PR body")
    state: str = Field(..., description="PR state (open/closed)")
    html_url: str | None = Field(None, description="PR URL")
    user: GitHubUser | None = Field(None, description="PR author")
    head: dict[str, Any] = Field(default_factory=dict, description="Head branch info")
    base: dict[str, Any] = Field(default_factory=dict, description="Base branch info")
    merged: bool = Field(False, description="Whether PR is merged")
    draft: bool = Field(False, description="Whether PR is a draft")


class GitHubComment(BaseModel):
    """GitHub comment information."""

    id: int = Field(..., description="Comment ID")
    body: str | None = Field(None, description="Comment body")
    user: GitHubUser | None = Field(None, description="Comment author")
    html_url: str | None = Field(None, description="Comment URL")
    created_at: str | None = Field(None, description="Creation timestamp")


class GitHubWebhookPayload(BaseModel):
    """GitHub webhook payload container.

    This model provides a flexible structure for parsing various
    GitHub webhook event types. Not all fields will be populated
    for every event type.
    """

    action: str | None = Field(None, description="Event action type")
    repository: GitHubRepository | None = Field(None, description="Repository info")
    sender: GitHubUser | None = Field(None, description="Event sender")
    issue: GitHubIssue | None = Field(None, description="Issue (if applicable)")
    pull_request: GitHubPullRequest | None = Field(None, description="PR (if applicable)")
    comment: GitHubComment | None = Field(None, description="Comment (if applicable)")
    ref: str | None = Field(None, description="Git ref (for push events)")
    before: str | None = Field(None, description="SHA before push")
    after: str | None = Field(None, description="SHA after push")
    created: bool | None = Field(None, description="Whether ref was created")
    deleted: bool | None = Field(None, description="Whether ref was deleted")
    commits: list[dict[str, Any]] = Field(
        default_factory=list, description="Commit list (for push events)"
    )

    # Store raw event type
    event_type: str | None = Field(None, description="X-GitHub-Event header value")

    @classmethod
    def from_webhook(cls, event_type: str, payload: dict[str, Any]) -> GitHubWebhookPayload:
        """Create payload instance from webhook data.

        Args:
            event_type: X-GitHub-Event header value.
            payload: Raw webhook payload dictionary.

        Returns:
            Parsed GitHubWebhookPayload instance.
        """
        payload["event_type"] = event_type
        return cls.model_validate(payload)

    def is_actionable(self) -> bool:
        """Determine if this event should trigger task processing.

        Returns:
            True if the event requires action.
        """
        if not self.action:
            return False

        # Issue events
        if self.event_type == "issues":
            return self.action in ("opened", "reopened", "labeled", "edited")

        # PR events
        if self.event_type == "pull_request":
            return self.action in ("opened", "synchronize", "reopened")

        # Comment events
        if self.event_type in ("issue_comment", "pull_request_review_comment"):
            return self.action == "created"

        # Push events
        if self.event_type == "push":
            return not (self.deleted or False)

        return False

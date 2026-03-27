"""FastAPI webhook receiver for GitHub events.

This service provides secure webhook ingestion at /webhooks/github,
handling cryptographic signature validation and intelligent event triage.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel
from pydantic_settings import BaseSettings

from src.models.github_events import GitHubWebhookPayload
from src.models.work_item import WorkItem

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings from environment."""

    webhook_secret: str = ""
    github_token: str = ""
    repository: str = ""
    log_level: str = "INFO"

    model_config = {"env_prefix": "", "env_file": ".env", "extra": "ignore"}


settings = Settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager."""
    logger.info("Notifier service starting up")
    logger.info(f"Repository: {settings.repository}")
    yield
    logger.info("Notifier service shutting down")


app = FastAPI(
    title="Workflow Orchestration Queue - Notifier Service",
    description="FastAPI webhook receiver for GitHub events",
    version="0.1.0",
    lifespan=lifespan,
)


class HealthResponse(BaseModel):
    """Health check response model."""

    status: str
    service: str
    version: str


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint for container orchestration."""
    return HealthResponse(
        status="healthy",
        service="notifier",
        version="0.1.0",
    )


def verify_webhook_signature(payload: bytes, signature: str | None) -> bool:
    """Verify GitHub webhook signature using HMAC SHA256.

    Args:
        payload: Raw request body bytes.
        signature: X-Hub-Signature-256 header value.

    Returns:
        True if signature is valid.
    """
    if not settings.webhook_secret:
        logger.warning("Webhook secret not configured - skipping signature verification")
        return True

    if not signature:
        logger.warning("Missing webhook signature")
        return False

    if not signature.startswith("sha256="):
        logger.warning("Invalid signature format")
        return False

    expected_sig = signature[7:]  # Remove 'sha256=' prefix

    computed_sig = hmac.new(
        settings.webhook_secret.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(computed_sig, expected_sig)


async def process_webhook_event(
    event_type: str,
    payload_data: dict[str, Any],
) -> None:
    """Process webhook event asynchronously.

    Args:
        event_type: GitHub event type from X-GitHub-Event header.
        payload_data: Parsed webhook payload.
    """
    try:
        payload = GitHubWebhookPayload.from_webhook(event_type, payload_data)

        if not payload.is_actionable():
            logger.info(f"Ignoring non-actionable event: {event_type}.{payload.action}")
            return

        logger.info(f"Processing actionable event: {event_type}.{payload.action}")

        # If this is an issue event, create work item
        if payload.issue and payload.repository:
            work_item = WorkItem(
                id=payload.issue.number,
                title=payload.issue.title,
                body=payload.issue.body,
                repository=payload.repository.full_name,
                labels=[label["name"] for label in payload.issue.labels],
                assignees=[a.login for a in payload.issue.assignees],
                created_at=payload.issue.created_at,
                updated_at=payload.issue.updated_at,
                html_url=payload.issue.html_url,
                source_event=event_type,
            )
            work_item.task_type = work_item.classify_task_type()

            logger.info(
                f"Created work item #{work_item.id}: {work_item.title} "
                f"(type: {work_item.task_type.value})"
            )

            # TODO: Initialize queue by applying agent:queued label if not present

    except Exception as e:
        logger.error(f"Error processing webhook event: {e}")


@app.post("/webhooks/github")
async def handle_github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: str | None = Header(None, alias="X-GitHub-Event"),
    x_hub_signature_256: str | None = Header(None, alias="X-Hub-Signature-256"),
    x_github_delivery: str | None = Header(None, alias="X-GitHub-Delivery"),
) -> dict[str, str]:
    """Handle GitHub webhook events.

    Validates signature, parses payload, and queues for processing.

    Returns:
        202 Accepted response immediately (within GitHub's 10s timeout).
    """
    # Capture raw body for signature verification
    payload_bytes = await request.body()

    # Verify signature
    if not verify_webhook_signature(payload_bytes, x_hub_signature_256):
        logger.warning(f"Invalid webhook signature for delivery {x_github_delivery}")
        raise HTTPException(status_code=401, detail="Invalid signature")

    # Parse payload
    try:
        payload_data = await request.json()
    except Exception as e:
        logger.error(f"Failed to parse webhook payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from None

    logger.info(f"Received webhook: event={x_github_event}, delivery={x_github_delivery}")

    # Queue background processing
    background_tasks.add_task(
        process_webhook_event,
        x_github_event or "unknown",
        payload_data,
    )

    return {"status": "accepted"}


def main() -> None:
    """Entry point for running the notifier service."""
    import uvicorn

    uvicorn.run(
        "src.notifier_service:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()

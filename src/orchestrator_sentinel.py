"""Background polling orchestrator for task discovery and dispatch.

The Sentinel is the "Brain" of the orchestration system, responsible for:
- Polling GitHub for queued tasks
- Claiming tasks using assign-then-verify pattern
- Dispatching work to DevContainer workers via shell bridge
- Managing worker lifecycle and status updates
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import subprocess
from datetime import datetime
from typing import TYPE_CHECKING

from pydantic_settings import BaseSettings

from src.models.work_item import WorkItem, WorkItemStatus
from src.queue.github_queue import GitHubQueue

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Sentinel configuration from environment."""

    github_token: str = ""
    repository: str = ""
    poll_interval: int = 60
    sentinel_id: str = "sentinel-001"
    log_level: str = "INFO"
    max_worker_timeout: int = 95 * 60  # 95 minutes
    heartbeat_interval: int = 5 * 60  # 5 minutes

    model_config = {"env_prefix": "", "env_file": ".env", "extra": "ignore"}


settings = Settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format=f"%(asctime)s [%(levelname)s] %(name)s [{settings.sentinel_id}]: %(message)s",
)


class SentinelOrchestrator:
    """Background polling orchestrator for task management.

    Implements the polling-first resiliency pattern, where webhooks
    are an optimization but polling is the primary discovery mechanism.
    """

    def __init__(self) -> None:
        """Initialize sentinel with queue client."""
        self.queue = GitHubQueue(
            token=settings.github_token,
            repository=settings.repository,
            poll_interval=settings.poll_interval,
        )
        self.running = False
        self.current_task: WorkItem | None = None
        self._heartbeat_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Start the polling loop."""
        self.running = True
        logger.info(f"Sentinel {settings.sentinel_id} starting")
        logger.info(f"Repository: {settings.repository}")
        logger.info(f"Poll interval: {settings.poll_interval}s")

        try:
            while self.running:
                await self._poll_cycle()
                await asyncio.sleep(settings.poll_interval)
        except asyncio.CancelledError:
            logger.info("Polling cancelled")
        finally:
            await self.queue.close()

    async def stop(self) -> None:
        """Stop the polling loop gracefully."""
        logger.info("Stopping sentinel...")
        self.running = False
        await self.queue.close()

    async def _poll_cycle(self) -> None:
        """Execute one polling cycle."""
        logger.debug("Starting poll cycle")

        try:
            # Discover queued tasks
            tasks = await self.queue.discover_queued_tasks()

            if not tasks:
                logger.debug("No queued tasks found")
                return

            # Process first available task
            for task in tasks:
                if await self._claim_and_execute(task):
                    break  # Only process one task per cycle

        except Exception as e:
            logger.error(f"Error in poll cycle: {e}")

    async def _claim_and_execute(self, work_item: WorkItem) -> bool:
        """Attempt to claim and execute a work item.

        Args:
            work_item: Work item to process.

        Returns:
            True if task was claimed and execution started.
        """
        # Attempt to claim
        claimed = await self.queue.claim_task(work_item, settings.sentinel_id)

        if not claimed:
            logger.info(f"Failed to claim task #{work_item.id}")
            return False

        logger.info(f"Claimed task #{work_item.id}: {work_item.title}")
        self.current_task = work_item

        # Update status to in-progress
        await self.queue.update_status(
            work_item,
            WorkItemStatus.IN_PROGRESS,
            message=f"🤖 Sentinel `{settings.sentinel_id}` starting task execution",
        )

        # Start heartbeat coroutine
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop(work_item))

        try:
            # Execute the task via shell bridge
            success = await self._execute_worker(work_item)

            # Update final status
            final_status = WorkItemStatus.SUCCESS if success else WorkItemStatus.ERROR
            await self.queue.update_status(
                work_item,
                final_status,
                message=f"{'✅' if success else '❌'} Task execution {'completed' if success else 'failed'}",
            )

            return True

        except Exception as e:
            logger.error(f"Error executing task #{work_item.id}: {e}")
            await self.queue.update_status(
                work_item,
                WorkItemStatus.INFRA_FAILURE,
                message=f"⚠️ Infrastructure error: {str(e)[:200]}",
            )
            return False

        finally:
            self.current_task = None
            if self._heartbeat_task:
                self._heartbeat_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await self._heartbeat_task

    async def _execute_worker(self, work_item: WorkItem) -> bool:
        """Execute worker via shell bridge.

        Uses the devcontainer-opencode.sh script for environment
        parity with human developers (ADR-07).

        Args:
            work_item: Work item to execute.

        Returns:
            True if execution succeeded.
        """
        script_path = "./scripts/devcontainer-opencode.sh"

        if not os.path.exists(script_path):
            logger.error(f"Shell bridge script not found: {script_path}")
            return False

        try:
            # Lifecycle: up -> start -> prompt
            commands = [
                [script_path, "up"],
                [script_path, "start"],
                [script_path, "prompt", work_item.title],
            ]

            for cmd in commands:
                logger.info(f"Executing: {' '.join(cmd)}")

                result = await asyncio.to_thread(
                    subprocess.run,
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=settings.max_worker_timeout,
                )

                if result.returncode != 0:
                    logger.error(f"Command failed: {result.stderr}")
                    return False

                logger.debug(f"Command output: {result.stdout[:500]}")

            return True

        except subprocess.TimeoutExpired:
            logger.error(f"Worker execution timed out after {settings.max_worker_timeout}s")
            return False
        except Exception as e:
            logger.error(f"Worker execution error: {e}")
            return False

    async def _heartbeat_loop(self, work_item: WorkItem) -> None:
        """Post periodic heartbeat comments during task execution.

        Args:
            work_item: Currently executing work item.
        """
        start_time = datetime.now()

        while True:
            await asyncio.sleep(settings.heartbeat_interval)

            elapsed = (datetime.now() - start_time).total_seconds()
            minutes = int(elapsed // 60)

            if self.current_task:
                await self.queue.add_comment(
                    work_item,
                    f"💓 Heartbeat: Task in progress for {minutes} minutes",
                )


async def main_async() -> None:
    """Main async entry point."""
    sentinel = SentinelOrchestrator()

    try:
        await sentinel.start()
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
    finally:
        await sentinel.stop()


def main() -> None:
    """Entry point for running the sentinel orchestrator."""
    asyncio.run(main_async())


if __name__ == "__main__":
    main()

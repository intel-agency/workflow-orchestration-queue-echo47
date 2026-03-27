"""Queue abstraction for task management."""

from src.queue.github_queue import GitHubQueue, ITaskQueue

__all__ = [
    "GitHubQueue",
    "ITaskQueue",
]

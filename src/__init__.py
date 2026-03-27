"""Workflow Orchestration Queue - Headless Agentic Orchestration Platform.

This package provides the core components for autonomous AI task execution:
- notifier_service: FastAPI webhook receiver for GitHub events
- orchestrator_sentinel: Background polling and task dispatch
- models: Data models for work items and GitHub events
- queue: Task queue abstraction and GitHub implementation
"""

__version__ = "0.1.0"

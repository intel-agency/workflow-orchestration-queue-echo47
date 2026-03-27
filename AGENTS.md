# AGENTS.md

> Project instructions for AI coding agents working on workflow-orchestration-queue

## Project Overview

**workflow-orchestration-queue** is a headless agentic orchestration platform that transforms GitHub Issues into autonomous AI-executed tasks. Unlike interactive AI coding tools, this system runs as a persistent background service that autonomously discovers, claims, and executes tasks.

### Key Features

- **Webhook Ingestion** - FastAPI-based GitHub webhook receiver with signature validation
- **Polling Discovery** - Resilient task discovery via GitHub Issues polling
- **Shell-Bridge Execution** - DevContainer-based worker execution via shell scripts
- **Distributed State** - GitHub Issues as the backing store ("Markdown as a Database")
- **Secret Scrubbing** - Automatic credential redaction from all public logs

### Four-Pillar Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  Workflow Orchestration Queue                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌───────────┐    ┌───────────┐    ┌───────────┐           │
│  │    EAR    │───▶│   STATE   │───▶│   BRAIN   │──▶ HANDS  │
│  │ (Notifier)│    │  (Queue)  │    │(Sentinel) │   (Worker)│
│  └───────────┘    └───────────┘    └───────────┘           │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

- **The Ear (Notifier)**: FastAPI webhook receiver for GitHub events
- **The State (Queue)**: GitHub Issues as distributed state
- **The Brain (Sentinel)**: Async polling orchestrator
- **The Hands (Worker)**: DevContainer + opencode CLI execution

## Tech Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.12+ |
| Framework | FastAPI |
| Package Manager | uv |
| Validation | Pydantic |
| HTTP Client | HTTPX |
| ASGI Server | Uvicorn |
| Test Framework | pytest |
| Linter | ruff |
| Containerization | Docker |

## Setup Commands

```bash
# Install dependencies (including dev dependencies)
uv sync --all-extras

# Install production dependencies only
uv sync

# Run the notifier service
uv run python -m src.notifier_service

# Run the sentinel orchestrator
uv run python -m src.orchestrator_sentinel
```

### Environment Variables

Set these before running services:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GITHUB_TOKEN` | Yes | - | GitHub API token |
| `REPOSITORY` | Yes | - | Target repo (owner/repo) |
| `WEBHOOK_SECRET` | No | - | GitHub webhook secret |
| `LOG_LEVEL` | No | INFO | Logging level |
| `POLL_INTERVAL` | No | 60 | Sentinel poll seconds |
| `SENTINEL_ID` | No | sentinel-001 | Sentinel identifier |

## Project Structure

```
workflow-orchestration-queue/
├── pyproject.toml              # Dependencies and metadata
├── uv.lock                     # Lockfile
├── .python-version             # Python version pinning (3.12)
├── Dockerfile                  # Multi-stage production build
├── docker-compose.yml          # Local development orchestration
├── README.md                   # Project documentation
├── AGENTS.md                   # This file - agent instructions
├── .ai-repository-summary.md   # AI-focused repository summary
├── src/                        # Source code
│   ├── __init__.py
│   ├── notifier_service.py     # FastAPI webhook receiver (The Ear)
│   ├── orchestrator_sentinel.py # Background polling (The Brain)
│   ├── models/                 # Data models
│   │   ├── __init__.py
│   │   ├── work_item.py        # WorkItem, TaskType, WorkItemStatus
│   │   └── github_events.py    # GitHub webhook payload schemas
│   └── queue/                  # Task queue implementations
│       ├── __init__.py
│       └── github_queue.py     # ITaskQueue ABC + GitHubQueue
├── tests/                      # Test suite
│   ├── __init__.py
│   ├── conftest.py             # Shared fixtures
│   ├── test_notifier_service.py
│   ├── test_orchestrator_sentinel.py
│   └── test_github_queue.py
├── docs/                       # Documentation
│   ├── api/                    # API documentation
│   └── architecture/           # Architecture documentation
├── plan_docs/                  # Planning documents (external)
└── scripts/                    # Utility scripts
```

### Key Files

| Path | Purpose |
|------|---------|
| `src/notifier_service.py` | FastAPI webhook receiver - handles GitHub webhooks at `/webhooks/github` |
| `src/orchestrator_sentinel.py` | Background polling engine - discovers and claims tasks |
| `src/queue/github_queue.py` | GitHub Issues-based task queue implementation |
| `src/models/work_item.py` | WorkItem model with secret scrubbing |
| `src/models/github_events.py` | Pydantic schemas for GitHub webhook payloads |
| `tests/conftest.py` | Shared pytest fixtures |

## Testing

### Run Tests

```bash
# Run all tests
uv run pytest tests/ -v

# Run with coverage
uv run pytest tests/ -v --cov=src --cov-report=term-missing

# Run specific test file
uv run pytest tests/test_notifier_service.py -v

# Run specific test
uv run pytest tests/test_notifier_service.py::TestScrubSecrets -v
```

### Testing Conventions

- Tests live in `tests/` directory
- Test files follow `test_*.py` naming pattern
- Test classes follow `Test*` naming pattern
- Use pytest fixtures from `conftest.py`
- Mark async tests with `@pytest.mark.asyncio` (auto-detection enabled)
- All new code requires tests

## Linting and Formatting

```bash
# Lint code
uv run ruff check src/ tests/

# Auto-fix lint issues
uv run ruff check --fix src/ tests/

# Format code
uv run ruff format src/ tests/

# Check formatting without changes
uv run ruff format --check src/ tests/

# Type check (optional)
uv run mypy src/
```

## Code Style

### Python Conventions

- Follow PEP 8
- Line length: 100 characters
- Use type hints everywhere
- Use Pydantic for data validation
- Use async/await for I/O operations
- Use Google-style docstrings

### Import Order

1. Standard library first
2. Third-party second
3. Local imports last
4. Use `from __future__ import annotations` for forward references

### Naming Conventions

| Type | Convention | Example |
|------|------------|---------|
| Functions/variables | snake_case | `discover_tasks()` |
| Classes | PascalCase | `GitHubQueue` |
| Constants | UPPER_CASE | `MAX_RETRIES` |
| Private attributes | _single_underscore | `_internal_state` |

### Example Code Style

```python
from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import httpx
from pydantic import BaseModel

from src.models.work_item import WorkItem

if TYPE_CHECKING:
    from collections.abc import Sequence


class TaskQueue(BaseModel):
    """Abstract task queue interface."""
    
    queue_name: str
    max_retries: int = 3
    
    async def discover_tasks(self) -> Sequence[WorkItem]:
        """Discover queued tasks from the backing store."""
        ...
```

## Docker

```bash
# Build Docker image
docker build -t workflow-orchestration-queue .

# Run with Docker Compose
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

## Architecture Notes

### State Machine

Tasks transition through these label states:

```
agent:queued → agent:in-progress → agent:success
                      ↓
                agent:error
                      ↓
                agent:infra-failure
                      ↓
               agent:stalled-budget
```

### Secret Scrubbing

The `scrub_secrets()` function removes sensitive patterns:

- `ghp_*`, `ghs_*`, `gho_*` - GitHub PATs
- `github_pat_*` - GitHub fine-grained tokens
- `sk-*` - Generic API keys
- `Bearer`, `token` - Auth headers
- ZhipuAI keys

### Provider-Agnostic Interface

The `ITaskQueue` ABC in `src/queue/github_queue.py` allows future support for Linear, Notion, or other task providers.

## PR and Commit Guidelines

### Before Committing

1. Run linting: `uv run ruff check src/ tests/`
2. Run formatting: `uv run ruff format src/ tests/`
3. Run tests: `uv run pytest tests/ -v`
4. Ensure all tests pass

### Commit Message Format

```
<type>: <short description>

[optional body]

[optional footer]
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

### PR Guidelines

- Create feature branches from `main`
- Include tests for new functionality
- Update documentation as needed
- Ensure CI passes before requesting review

## Common Pitfalls

### Async Context

- All I/O operations should use `async`/`await`
- Use `httpx.AsyncClient` for HTTP requests
- Use `asyncio.create_task()` for background operations

### Environment Variables

- Never hardcode secrets or tokens
- Use `pydantic-settings` for configuration
- Test with synthetic credentials only (e.g., `FAKE-KEY-FOR-TESTING-00000000`)

### Testing

- Use `pytest-asyncio` for async tests
- Mock external API calls in tests
- Use fixtures from `conftest.py` for common setup

### Imports

- Run `uv run ruff check --fix` to auto-sort imports
- Use explicit imports (avoid `from module import *`)

## Related Documentation

- [README.md](./README.md) - User-facing documentation
- [.ai-repository-summary.md](./.ai-repository-summary.md) - AI-focused repository summary
- [plan_docs/tech-stack.md](./plan_docs/tech-stack.md) - Technology stack details
- [plan_docs/architecture.md](./plan_docs/architecture.md) - Architecture overview
- [docs/api/](./docs/api/) - API documentation
- [docs/architecture/](./docs/architecture/) - Architecture documentation

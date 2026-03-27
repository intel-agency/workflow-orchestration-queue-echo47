# Workflow Orchestration Queue (OS-APOW)

> **Headless Agentic Orchestration Platform**

Transform GitHub Issues into autonomous AI-executed tasks without human intervention.

## Overview

workflow-orchestration-queue is a headless agentic orchestration platform that transforms standard project management artifacts (GitHub Issues) into autonomous AI-executed tasks. Unlike interactive AI coding tools, this system runs as a persistent background service that autonomously discovers, claims, and executes tasks.

### Key Features

- **Webhook Ingestion** - FastAPI-based GitHub webhook receiver with signature validation
- **Polling Discovery** - Resilient task discovery via GitHub Issues polling
- **Shell-Bridge Execution** - DevContainer-based worker execution via shell scripts
- **Distributed State** - GitHub Issues as the backing store ("Markdown as a Database")
- **Secret Scrubbing** - Automatic credential redaction from all public logs

## Architecture

The system follows a four-pillar architecture:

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
| Containerization | Docker |

## Project Structure

```
workflow-orchestration-queue/
├── pyproject.toml              # Dependencies and metadata
├── uv.lock                     # Lockfile
├── .python-version             # Python version pinning
├── src/
│   ├── __init__.py
│   ├── notifier_service.py     # FastAPI webhook receiver
│   ├── orchestrator_sentinel.py # Background polling
│   ├── models/
│   │   ├── __init__.py
│   │   ├── work_item.py        # WorkItem, TaskType, scrub_secrets()
│   │   └── github_events.py    # GitHub webhook schemas
│   └── queue/
│       ├── __init__.py
│       └── github_queue.py     # ITaskQueue ABC + GitHubQueue
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_notifier_service.py
│   ├── test_orchestrator_sentinel.py
│   └── test_github_queue.py
├── Dockerfile
├── docker-compose.yml
├── README.md
├── .ai-repository-summary.md
└── docs/
    ├── api/
    └── architecture/
```

## Quick Start

### Prerequisites

- Python 3.12+
- uv package manager
- Docker (for containerized deployment)

### Installation

```bash
# Clone the repository
git clone https://github.com/intel-agency/workflow-orchestration-queue-echo47.git
cd workflow-orchestration-queue-echo47

# Install dependencies with uv
uv pip install -e .

# Install development dependencies
uv pip install -e ".[dev]"
```

### Running the Notifier Service

```bash
# Set required environment variables
export GITHUB_TOKEN="your-github-token"
export REPOSITORY="owner/repo"
export WEBHOOK_SECRET="your-webhook-secret"

# Run the service
python -m src.notifier_service
```

The service will be available at `http://localhost:8000`.

### Running the Sentinel Orchestrator

```bash
# Set required environment variables
export GITHUB_TOKEN="your-github-token"
export REPOSITORY="owner/repo"
export SENTINEL_ID="sentinel-001"

# Run the sentinel
python -m src.orchestrator_sentinel
```

### Docker Deployment

```bash
# Build and run with Docker Compose
docker-compose up -d

# View logs
docker-compose logs -f
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check endpoint |
| `/webhooks/github` | POST | GitHub webhook receiver |
| `/docs` | GET | OpenAPI documentation |
| `/openapi.json` | GET | OpenAPI specification |

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_notifier_service.py -v
```

### Code Quality

```bash
# Lint with ruff
ruff check src/ tests/

# Format with ruff
ruff format src/ tests/

# Type check with mypy
mypy src/
```

## Configuration

Configuration is managed via environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `GITHUB_TOKEN` | GitHub API token | Required |
| `REPOSITORY` | Target repository (owner/repo) | Required |
| `WEBHOOK_SECRET` | GitHub webhook secret | Optional |
| `LOG_LEVEL` | Logging level | INFO |
| `POLL_INTERVAL` | Sentinel poll interval (seconds) | 60 |
| `SENTINEL_ID` | Unique sentinel identifier | sentinel-001 |

## Documentation

- [API Documentation](./docs/api/)
- [Architecture Documentation](./docs/architecture/)
- [Repository Summary](./.ai-repository-summary.md)

## License

MIT License - See [LICENSE](LICENSE) for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

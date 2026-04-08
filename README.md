# Zijin Platform

A distributed task orchestration and execution platform with a visual workflow editor, real-time monitoring, and multi-agent management.

## Overview

Zijin Platform is an enterprise-grade distributed system for orchestrating complex multi-step workflows. It provides:

- **Visual Plan Editor**: Drag-and-drop workflow design powered by React Flow
- **Real-time Execution Monitoring**: Live trace debugging and run history
- **Multi-Agent Management**: Register, configure, and orchestrate AI agents
- **Asynchronous Task Queue**: Celery-based distributed task processing
- **Vector Search**: Chroma-powered semantic search capabilities
- **LLM Gateway Integration**: Unified interface for multiple LLM providers

## Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | Next.js + TypeScript + React Flow + Radix UI |
| Backend | Python 3.10+ / FastAPI + SQLAlchemy + Alembic |
| Task Queue | Celery + Redis |
| Database | PostgreSQL 15 (with pgvector) |
| Vector DB | Chroma |
| Cache/State | Redis |

## Quick Start

### Prerequisites

- Docker & Docker Compose
- (Optional) Python 3.10+ for local development
- (Optional) Node.js 18+ for frontend development

### 1. Clone and configure

```bash
git clone <repository-url>
cd zijin-platform
cp .env.example .env
# Edit .env and set strong passwords/tokens
```

### 2. Launch with Docker Compose

```bash
docker compose up -d
```

Services will be available at:

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| Vector DB | http://localhost:8001 |
| PostgreSQL | localhost:5432 |
| Redis | localhost:6379 |

### 3. Default credentials (development only — change in production!)

- Username: `admin`
- Password: See `ADMIN_PASSWORD` in your `.env`

## Project Structure

```
zijin-platform/
├── zijin-backend/       # FastAPI backend service
│   ├── app/
│   │   ├── api/         # REST API endpoints
│   │   ├── core/        # Core business logic
│   │   ├── db/          # Database models & migrations
│   │   ├── executor/    # Plan execution engine
│   │   └── services/    # Domain services
│   ├── tests/           # Test suite
│   └── pyproject.toml
├── zijin-frontend/      # Next.js frontend application
│   ├── src/
│   │   ├── app/         # Next.js App Router pages
│   │   ├── components/  # React components
│   │   └── lib/         # Utilities
│   └── package.json
├── docs/                # Architecture & design documentation
│   ├── architecture/    # System design docs
│   ├── api/             # API specifications
│   ├── guides/          # User guides
│   └── adr/             # Architecture Decision Records
├── scripts/             # Utility scripts
├── docker/chroma/       # Chroma vector DB Docker image
└── docker-compose.yaml  # Service orchestration
```

## Local Development

### Backend

```bash
cd zijin-backend
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"

# Run database migrations
alembic upgrade heads

# Start dev server with hot reload
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd zijin-frontend
npm install
npm run dev
```

## Documentation

- [Architecture Overview](./docs/architecture/system-architecture.md)
- [API Reference](./docs/api/endpoints.md)
- [Plan DSL Specification](./docs/spec/plan-dsl.md)
- [Runtime Engine](./docs/architecture/runtime-engine.md)

## License

MIT

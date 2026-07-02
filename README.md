# OpenScribe

Open-source API for processing professional and academic articles.

## Flow

```
User uploads article
  → Docling converts it to Markdown
  → AI analyzes quality, structure, writing, editorial standards
  → AI proposes changes
  → AI can apply changes automatically
  → User gets an improved version of the article
```

### Modular analysis (handles long articles)

The 15 academic criteria are not evaluated in one giant conversation. They are
split into section-scoped **groups** (`app/agent/groups.py`), and each group runs
its own short, isolated tool-calling loop fed only with the relevant section(s)
of the article — pulled on demand by a lightweight Markdown indexer
(`app/agent/article_index.py`).

```
Article (Markdown)
  → split into sections by heading
  → for each criteria group (abstract, introduction, methodology, …):
       run a focused mini-analysis with ONLY its relevant section(s)
       persist each criterion immediately (resumable)
  → retry pass for any criteria a failed group left pending
  → deterministic weighted score + one final summary call
```

This keeps every AI call small and bounded, so a 30+ page article is evaluated
in full without truncating content or exceeding the model's context window. A
single failing group degrades gracefully instead of aborting the whole run.

## Stack

| Layer | Technology |
|---|---|
| Backend | Python · FastAPI |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy 2.x (async) |
| Migrations | Alembic |
| Doc conversion | Docling |
| Internal format | Markdown |
| Containers | Docker + Docker Compose |

## Getting Started

### Prerequisites

- Docker + Docker Compose
- Python 3.12+

### Run with Docker

```bash
cp .env.example .env
# Edit .env with your values
docker compose up --build
```

API docs available at: http://localhost:8000/docs

### Local development

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp ../.env.example .env

# Run migrations
alembic upgrade head

# Start dev server
uvicorn app.main:app --reload
```

## Project Structure

```
openscribe/
├── frontend/          # Frontend application
├── backend/
│   ├── app/
│   │   ├── api/v1/    # Route handlers
│   │   ├── core/      # Settings, security, dependencies
│   │   ├── db/        # Database session, base
│   │   ├── models/    # SQLAlchemy models
│   │   ├── schemas/   # Pydantic schemas
│   │   ├── repositories/  # Data access layer
│   │   ├── services/  # Business logic
│   │   └── utils/     # Helpers
│   ├── alembic/       # Migrations
│   ├── pyproject.toml
│   └── Dockerfile
├── docker-compose.yml
└── .env.example
```

## License

MIT

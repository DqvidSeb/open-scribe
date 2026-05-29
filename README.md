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

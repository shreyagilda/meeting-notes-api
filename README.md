# Meeting Notes API

A Django REST Framework backend for storing meetings and transcripts, then generating summaries and action items.
Built to be a small but production-shaped project: JWT auth, owner-scoped data, filtering/search/pagination,
OpenAPI docs, tests, Docker, CI/CD, and AWS deployment.

**Stack:** Python 3.12, Django 5.2, Django REST Framework, PostgreSQL, SimpleJWT, drf-spectacular, pytest, Docker, nginx, GitHub Actions.

## Web interface

Open the root URL (`/`) for a simple web app: a **Try the live demo** button creates a temporary guest account with a sample meeting, or you can sign up and add your own meetings, paste transcripts, generate summaries and tick off action items. Developer API docs stay at `/api/docs/`.

## Features

- JWT authentication (register, login, refresh); every query is scoped to the logged-in user
- Meetings CRUD with filters (`status`, `scheduled_after`, `scheduled_before`), search (title, summary, transcript) and ordering
- Transcript upload per meeting (`PUT` creates or replaces)
- `POST /api/meetings/{id}/summarize/` generates a summary and action items
  - `heuristic` backend: works offline with no API key
  - `llm` backend: calls an Anthropic model, and falls back to the heuristic if the call fails
- Action items API (list, filter by `meeting`/`done`/`assignee`, mark done)
- Swagger UI at `/api/docs/`, health check at `/api/health/`, rate limiting, 20 automated tests

## API overview

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health/` | Health check (public) |
| POST | `/api/auth/register/` | Create an account |
| POST | `/api/auth/token/` | Get access and refresh tokens |
| POST | `/api/auth/token/refresh/` | Refresh the access token |
| GET, POST | `/api/meetings/` | List (paginated, filterable) or create |
| GET, PUT, PATCH, DELETE | `/api/meetings/{id}/` | Retrieve, update, delete |
| GET, PUT | `/api/meetings/{id}/transcript/` | Read or upload the transcript |
| POST | `/api/meetings/{id}/summarize/` | Generate summary + action items |
| GET, POST | `/api/action-items/` | List or create action items |
| GET, PATCH, DELETE | `/api/action-items/{id}/` | Update (e.g. `{"done": true}`) or delete |
| GET | `/api/docs/` | Swagger UI |

## Run locally (no Docker)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
export DJANGO_DEBUG=True                                # uses SQLite when POSTGRES_HOST is not set
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/ (web app) or http://127.0.0.1:8000/api/docs/ (API docs)

## Try it with curl

```bash
B=http://127.0.0.1:8000/api
curl -X POST $B/auth/register/ -H 'Content-Type: application/json' -d '{"username":"demo","password":"Sup3r$ecret99"}'
TOKEN=$(curl -s -X POST $B/auth/token/ -H 'Content-Type: application/json' -d '{"username":"demo","password":"Sup3r$ecret99"}' | python -c "import sys,json;print(json.load(sys.stdin)['access'])")

curl -X POST $B/meetings/ -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"Kickoff","scheduled_at":"2026-12-22T10:00:00Z","participants":["Asha","Ravi"]}'

curl -X PUT $B/meetings/1/transcript/ -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"content":"We reviewed the roadmap. Ravi will fix the bugs by Friday. Action: send the notes"}'

curl -X POST $B/meetings/1/summarize/ -H "Authorization: Bearer $TOKEN"
```

## Run with Docker (API + PostgreSQL + nginx)

```bash
cp .env.example .env        # edit the secrets
docker compose up --build   # http://localhost/api/docs/
```

## Tests

```bash
pytest --cov=meetings --cov-report=term-missing
```

## AI summaries (optional)

Set in `.env`: `SUMMARIZER_BACKEND=llm` and `ANTHROPIC_API_KEY=...`. Never commit the key.

## Deploy

See [DEPLOY_AWS.md](DEPLOY_AWS.md) for EC2 + RDS + Docker + GitHub Actions auto-deploy.

## Project layout

```
config/            Django settings, urls, wsgi
meetings/          models, serializers, views, filters, services (summarizer), tests
nginx/             reverse proxy config
.github/workflows/ ci.yml (tests + docker build), deploy.yml (auto-deploy to EC2)
Dockerfile, docker-compose.yml, docker-compose.prod.yml, entrypoint.sh
```

## Ideas to extend

Celery/Redis for async summarization, S3 for audio uploads, calendar integration, per-meeting sharing, request logging.

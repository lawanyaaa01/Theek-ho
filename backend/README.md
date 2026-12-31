# TheekHo API

FastAPI, PostgreSQL, MongoDB, Redis, Gemini. To run it or put it online, follow [../docs/SETUP.md](../docs/SETUP.md).

```
app/
  main.py          creates the app and includes the routers
  config.py        settings from environment variables
  db.py            engine, session, get_db; MongoDB and Redis clients
  models.py        SQL tables
  schemas.py       shapes of requests and answers
  permissions.py   which role may do what
  dependencies.py  who is asking, and about which patient
  create_admin.py  makes the first admin
  errors.py        one shape for every error
  logs.py          JSON logs and security headers
  worker.py        runs queued jobs
  routers/         endpoints, one file per resource
  services/        business rules, no HTTP
  data/            the medicine and food list with sources, and the recipes
migrations/        Alembic
tests/             run against real databases; only Gemini is faked
```

## Without Docker for the API

```bash
docker compose up -d postgres mongo redis
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Put these in `.env`, along with your two secrets:

```
DATABASE_URL=postgresql://theekho:local-only@localhost:5432/theekho
MONGO_URL=mongodb://localhost:27017
REDIS_URL=redis://localhost:6379/0
```

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

## Tests

```bash
docker compose exec postgres createdb -U theekho theekho_test
export TEST_DATABASE_URL=postgresql://theekho:local-only@localhost:5432/theekho_test
pytest
```

On Windows PowerShell use `$env:TEST_DATABASE_URL = "…"`.

## Appointment reminders

`services/visits.py` holds the plan. `reminders_checked_at` on each appointment marks what has been handled, so a late round sends one reminder, never a bunch.

## Stopping a medicine

A medicine is never deleted. `stopped_at` ends its reminders, and its history stays for the doctor.

## Changing a table

```bash
alembic revision --autogenerate -m "what changed"
alembic upgrade head
```

Read the new file in `migrations/versions/` before you run it.

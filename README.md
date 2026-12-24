# shorty-ops

## Local commands

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
ruff check app alembic tests
ruff format --check app alembic tests
pytest tests/unit
pytest tests/integration -m integration
```

Integration tests require PostgreSQL and Redis configured in `.env`.

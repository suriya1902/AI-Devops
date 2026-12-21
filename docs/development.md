# Development

## Local setup
```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload
```

## Tests and lint
```bash
pytest
ruff check .
```

## Local containers
```bash
cp .env.example .env
docker compose up --build
```

The API currently exposes only health and root endpoints. Ollama starts as an optional dependency; model pull and inference integration are not implemented.

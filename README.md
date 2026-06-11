# Executive AI Assistant

A production-style agentic "chief of staff" built with FastAPI and a LangGraph ReAct supervisor agent. See [ROADMAP.md](ROADMAP.md) for the full module-by-module build plan and [docs/architecture.md](docs/architecture.md) for the system design.

## Quickstart

This project uses a standard Python virtual environment (`.venv`) and `requirements.txt`.

```bash
# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies (runtime + dev tools)
pip install -r requirements-dev.txt

# Install the package itself in editable mode
pip install -e .

# Copy the environment template and fill in your API keys
cp .env.example .env

# Run the test suite
pytest

# Run lint
ruff check .

# (Optional) install pre-commit hooks
pre-commit install
```

## Running the API

```bash
uvicorn ea_agent.app.main:app --reload
```

- `GET /health` — liveness check, returns `{"status": "ok"}`
- `POST /agent/run` — agent entrypoint, e.g. `{"message": "What does my day look like?"}`.
  Until Module 7 wires up the LangGraph supervisor, this returns a placeholder response.

Interactive API docs are available at `/docs` (Swagger UI) and `/redoc`.

## Project layout

```
src/ea_agent/
├── app/            # FastAPI application (Module 3)
├── core/           # LLM client, memory, guardrails, config (Modules 4, 8, 9)
├── tools/          # Gmail, Calendar, Tavily, Telegram, Knowledge integrations (Module 5/6)
├── rag/            # Pinecone ingestion and retrieval (Module 6)
├── agents/         # Supervisor and specialist agents (Module 7)
├── jobs/           # Scheduled background jobs (Module 10)
└── observability/  # Langfuse, Prometheus, Grafana config (Module 11)
```

## Build status

Each module is implemented on its own branch (`module-N-<name>`). See [ROADMAP.md](ROADMAP.md) for what each module delivers and its acceptance criteria.

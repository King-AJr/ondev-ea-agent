# Executive AI Assistant — Build Roadmap

A production-style agentic system: **FastAPI → LangGraph Supervisor Agent (ReAct) → Specialist Agents exposed as callable tools → each specialist owns its real tools** (Gmail, Calendar, Tavily, Pinecone, Telegram).

```
User Request
    ↓
FastAPI Endpoint
    ↓
LangGraph Supervisor Agent (ReAct)
    ↓
Specialist Selection (Calendar / Email / Research / Knowledge / Briefing)
    ↓
Specialist Agent
    ↓
Tool Execution (Gmail, Calendar, Tavily, Pinecone, Telegram)
    ↓
Result returned to Supervisor
    ↓
Final Answer / Telegram Briefing
```

**Stack:** LangGraph, Anthropic Claude, Langfuse (tracing), Prometheus + Grafana (metrics), GitHub Actions (CI/CD), Docker.

**Guardrails:** Read/research/draft/briefing actions run autonomously. Send/delete/update/share actions require human approval before execution.

---

## Module 1 — Architecture

**Goal:** Define the overall system architecture and agent contracts before writing code.

**Key concepts:** Supervisor/specialist pattern, ReAct loop, tool-as-agent boundary, request/response contracts, guardrail policy (auto vs approval-required actions).

**Deliverables:**
- `docs/architecture.md` with diagrams: request flow, agent graph, data flow for the "morning briefing" example
- List of specialist agents and the tools each one owns
- Guardrail policy table (action → auto-allowed or approval-required)

**Done when:** Architecture doc reviewed and covers all 5 specialists + supervisor + briefing flow + approval gates.

---

## Module 2 — Project Setup

**Goal:** Scaffold the repo, dependency management, env config, linting.

**Key concepts:** `uv` project structure, `.env` handling, src-layout Python package, pre-commit/lint/format.

**New files/dirs:**
- `pyproject.toml`
- `src/ea_agent/` package skeleton
- `.env.example`
- `.gitignore`
- `README.md` (quickstart)
- ruff/black config
- pre-commit hooks

**Done when:** `uv sync` installs cleanly, the package is importable, lint passes on the empty skeleton.

---

## Module 3 — FastAPI Foundation

**Goal:** Stand up the FastAPI app skeleton with health checks and the request entrypoint.

**Key concepts:** App factory pattern, routers, Pydantic request/response models, async endpoints.

**New files/dirs:**
- `src/ea_agent/app/main.py`
- `/health` endpoint
- `/agent/run` endpoint stub
- Pydantic schemas for agent request/response
- Basic error handling middleware

**Done when:** `uvicorn` runs, `/health` returns 200, `/agent/run` accepts a request and returns a placeholder response.

---

## Module 4 — LLM Setup

**Goal:** Wire up the LLM client used by all agents.

**Key concepts:** Anthropic Claude via LangChain/LangGraph model bindings, model config (model name, temperature, max tokens), prompt templates, structured output basics.

**New files/dirs:**
- `src/ea_agent/core/llm.py` — configured chat model factory
- Base system prompt templates per agent
- Config via env vars (`ANTHROPIC_API_KEY`, model id)

**Done when:** A simple LangGraph node using this LLM factory returns a real Claude response end-to-end (smoke test).

---

## Module 5 — Tool Setup (Gmail, Calendar, Tavily, Telegram)

**Goal:** Implement real integrations for each external tool, independent of agent logic.

**Key concepts:** OAuth2 for Google APIs (Gmail + Calendar), Tavily search client, Telegram Bot API, tool function schemas (LangChain `@tool` / structured tools), credential storage.

**New files/dirs:**
- `src/ea_agent/tools/gmail.py` — list/read/search emails, draft reply (no send without approval flag)
- `src/ea_agent/tools/calendar.py` — list events, check availability, create/update event (approval-gated)
- `src/ea_agent/tools/tavily.py` — web search wrapper
- `src/ea_agent/tools/telegram.py` — send message
- `src/ea_agent/tools/__init__.py` — tool registry

**Done when:** Each tool has a runnable script/test that hits the real API (or sandbox) and returns real data.

---

## Module 6 — Pinecone RAG

**Goal:** Build the knowledge base retrieval layer.

**Key concepts:** Pinecone index setup, embeddings model, document ingestion pipeline, chunking strategy, retrieval tool.

**New files/dirs:**
- `src/ea_agent/rag/ingest.py` — load + chunk + embed + upsert
- `src/ea_agent/rag/retriever.py` — query tool
- `src/ea_agent/tools/knowledge.py` — exposes retrieval as an agent tool
- Sample docs for testing

**Done when:** Ingesting a sample doc and querying it returns relevant chunks via the retrieval tool.

---

## Module 7 — Supervisor Agent

**Goal:** Build the LangGraph ReAct supervisor that routes to specialist agents. Each specialist wraps its own tools and is exposed to the supervisor as a single callable tool/function.

**Key concepts:** LangGraph `create_react_agent` (or custom graph), specialist agents as sub-agents-as-tools, routing logic, system prompt design for the supervisor, the 5 specialists (Calendar, Email, Research, Knowledge, Briefing).

**New files/dirs:**
- `src/ea_agent/agents/calendar_agent.py`
- `src/ea_agent/agents/email_agent.py`
- `src/ea_agent/agents/research_agent.py`
- `src/ea_agent/agents/knowledge_agent.py`
- `src/ea_agent/agents/briefing_agent.py`
- `src/ea_agent/agents/supervisor.py`
- Wired into the FastAPI `/agent/run` endpoint

**Done when:**
- "What does my day look like today?" routes to the Calendar Agent and returns a real schedule
- "Prepare my morning briefing" orchestrates multiple specialists and produces the formatted briefing

---

## Module 8 — Memory & State

**Goal:** Add conversation memory and persistent state across requests.

**Key concepts:** LangGraph checkpointer (Postgres/SQLite/Redis-backed), thread/session IDs, short-term vs long-term memory, user profile/preferences storage.

**New files/dirs:**
- `src/ea_agent/core/memory.py` — checkpointer config
- Session management in FastAPI (thread_id per user/conversation)
- Persisted state inspection endpoint (debug only)

**Done when:** A multi-turn conversation retains context across separate API calls using the same session/thread ID.

---

## Module 9 — Guardrails

**Goal:** Implement the approval workflow for sensitive actions.

**Key concepts:** Action classification (read vs write/send/delete), human-in-the-loop interrupts (LangGraph `interrupt`), approval queue, confirmation endpoint.

**New files/dirs:**
- `src/ea_agent/core/guardrails.py` — action classifier + policy
- LangGraph interrupt nodes for send/delete/update/share actions
- `/approvals` endpoints (list pending, approve/reject)
- Telegram-based approval prompts (optional)

**Done when:** Asking the agent to "send an email" pauses for approval; approving via the API resumes execution and the email is sent.

---

## Module 10 — Background Jobs

**Goal:** Support scheduled/recurring tasks (e.g., daily morning briefing).

**Key concepts:** Task scheduler (APScheduler or Celery + Redis), job persistence, triggering the supervisor agent programmatically, delivering results via Telegram.

**New files/dirs:**
- `src/ea_agent/jobs/scheduler.py`
- A scheduled "morning briefing" job
- Job config (cron schedule per user)
- Job status tracking

**Done when:** A scheduled job runs the briefing flow automatically and delivers it to Telegram without manual invocation.

---

## Module 11 — Observability

**Goal:** Add tracing, metrics, and dashboards for production visibility.

**Key concepts:** Langfuse tracing for LLM calls/agent runs, Prometheus metrics (request counts, latencies, tool call counts, token usage), Grafana dashboards, structured logging.

**New files/dirs:**
- Langfuse callback wired into LangGraph runs
- `/metrics` Prometheus endpoint
- `src/ea_agent/observability/grafana/` dashboard JSON
- Logging config

**Done when:** A request produces a visible Langfuse trace and Prometheus metrics scrape successfully; the Grafana dashboard renders request/latency/token panels.

---

## Module 12 — Docker & CI/CD

**Goal:** Containerize the app and automate testing/deployment.

**Key concepts:** Multi-stage Dockerfile, docker-compose (app + Prometheus + Grafana + Postgres/Redis), GitHub Actions workflows (lint/test on PR, build/push image on merge).

**New files/dirs:**
- `Dockerfile`
- `docker-compose.yml`
- `.github/workflows/ci.yml` (lint + test)
- `.github/workflows/docker.yml` (build/push)

**Done when:** `docker compose up` runs the full stack locally; the CI workflow passes on a test PR.

---

## Repo Structure (target state)

```
teach-ea-agent/
├── ROADMAP.md
├── docs/
│   └── architecture.md
├── pyproject.toml
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── docker.yml
├── src/ea_agent/
│   ├── app/            # FastAPI (Module 3)
│   ├── core/           # llm.py, memory.py, guardrails.py, config.py
│   ├── tools/          # gmail.py, calendar.py, tavily.py, telegram.py, knowledge.py
│   ├── rag/            # ingest.py, retriever.py
│   ├── agents/         # supervisor.py + 5 specialist agents
│   ├── jobs/           # scheduler.py
│   └── observability/  # langfuse, prometheus, grafana config
└── tests/
```

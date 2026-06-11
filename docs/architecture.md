# Architecture

This document defines the system architecture for the Executive AI Assistant before any code is written. It covers the request flow, the LangGraph agent graph, an end-to-end walkthrough of the "morning briefing" use case, the specialist agents and the tools each one owns, and the guardrail policy that governs which actions require human approval.

---

## 1. Request Flow

Every request enters through FastAPI, is handed to the LangGraph supervisor, and the supervisor decides which specialist(s) to call. Specialists call their own tools and return results to the supervisor, which composes the final answer.

```
┌──────────────┐
│   Client     │  (HTTP request: "Prepare my morning briefing")
└──────┬───────┘
       │ POST /agent/run
       ▼
┌──────────────────────┐
│   FastAPI Endpoint    │  validates request (Pydantic), creates/loads
│   (app/main.py)       │  a thread/session, invokes the supervisor graph
└──────┬────────────────┘
       ▼
┌──────────────────────────────┐
│  LangGraph Supervisor Agent   │  ReAct loop: reason → pick a specialist
│  (agents/supervisor.py)       │  tool → observe result → repeat → answer
└──────┬─────────────┬──────────┘
       │             │ ...
       ▼             ▼
┌─────────────┐  ┌─────────────┐
│ Specialist  │  │ Specialist  │   each specialist is itself a small
│ Agent (e.g. │  │ Agent (e.g. │   ReAct agent exposed to the supervisor
│ Calendar)   │  │ Email)      │   as a single callable tool
└──────┬──────┘  └──────┬──────┘
       ▼                ▼
┌─────────────┐  ┌─────────────┐
│ Real Tool   │  │ Real Tool   │   Google Calendar API, Gmail API,
│ (API call)  │  │ (API call)  │   Tavily, Pinecone, Telegram
└─────────────┘  └─────────────┘
       │                │
       └────────┬───────┘
                ▼
       Result bubbles back to Supervisor
                ▼
       Supervisor composes final answer
                ▼
       FastAPI returns response to client
       (or Telegram tool delivers it directly)
```

**Key idea:** the supervisor never calls Gmail/Calendar/Tavily/Pinecone/Telegram APIs directly. It only knows "this is an email task → call the Email Agent." Each specialist hides the API-specific details from the supervisor.

---

## 2. LangGraph Agent Graph

The supervisor is built with `create_react_agent` (or an equivalent LangGraph ReAct graph). Its "tools" are not raw API wrappers — they are the five specialist agents, each invoked as a callable.

```
                    ┌─────────────────────────────┐
                    │        Supervisor Node        │
                    │  (ReAct: LLM + tool-call loop) │
                    └───────────────┬────────────────┘
                                     │ tool calls
        ┌───────────┬────────────┬──┴────────┬─────────────┐
        ▼           ▼            ▼           ▼             ▼
 ┌────────────┐┌────────────┐┌────────────┐┌────────────┐┌────────────┐
 │ calendar_  ││ email_     ││ research_  ││ knowledge_ ││ briefing_  │
 │ agent      ││ agent      ││ agent      ││ agent      ││ agent      │
 │ (ReAct)    ││ (ReAct)    ││ (ReAct)    ││ (ReAct)    ││ (ReAct)    │
 └─────┬──────┘└─────┬──────┘└─────┬──────┘└─────┬──────┘└─────┬──────┘
       ▼             ▼             ▼             ▼             ▼
 ┌────────────┐┌────────────┐┌────────────┐┌────────────┐┌────────────┐
 │ Calendar   ││ Gmail      ││ Tavily     ││ Pinecone   ││ Telegram   │
 │ tool(s)    ││ tool(s)    ││ tool       ││ retriever  ││ tool       │
 └────────────┘└────────────┘└────────────┘└────────────┘└────────────┘
```

- **Supervisor node**: holds the conversation state, decides routing, and produces the final natural-language answer.
- **Specialist nodes**: each is its own small ReAct agent with a focused system prompt and only the tools relevant to its domain. This keeps the supervisor's prompt small (it only sees 5 "tools" — the specialists) and keeps each specialist's tool surface small (e.g., the email agent never sees calendar tools).
- **Tool nodes**: the actual API wrappers (Module 5/6).

---

## 3. End-to-End Example: "Prepare my morning briefing"

This walkthrough traces a single request through the whole system.

```
1. Client sends:  POST /agent/run { "message": "Prepare my morning briefing" }

2. FastAPI (app/main.py)
   - Validates the request body
   - Loads/creates a session (thread_id) for memory (Module 8)
   - Invokes supervisor_graph.invoke({"messages": [...]})

3. Supervisor Agent (agents/supervisor.py)
   - Reasons: "This requires calendar, email, research, and knowledge,
     then needs to be formatted and sent to Telegram."
   - Step 1 → calls calendar_agent("What are today's meetings?")
   - Step 2 → calls email_agent("Summarize today's important emails")
   - Step 3 → calls research_agent("Any relevant industry news today?")
   - Step 4 → calls knowledge_agent("Any pending priorities or decisions?")
   - Step 5 → calls briefing_agent(calendar_result, email_result,
                                    research_result, knowledge_result)
   - Step 6 → briefing_agent formats the briefing and calls the
              Telegram tool to send it (GUARDRAIL: send = approval-required,
              see Section 5 — for "send to Telegram" this is pre-approved
              by the user's explicit request, see policy notes)

4. Each specialist agent
   - calendar_agent → calls Calendar tool → returns today's events
   - email_agent → calls Gmail tool → returns summarized important emails
   - research_agent → calls Tavily tool → returns news summary
   - knowledge_agent → calls Pinecone retriever → returns pending items
   - briefing_agent → formats everything into the briefing template
                       → calls Telegram tool to deliver it

5. Supervisor composes the final response
   - Returns a confirmation + the briefing text to the FastAPI endpoint

6. FastAPI returns the response to the client
   - The user also receives the briefing as a Telegram message
```

This example shows why the supervisor needs only 5 tools (the specialists), while the real complexity (OAuth, API pagination, embeddings, formatting) lives inside each specialist.

---

## 4. Specialist Agents and Tool Ownership

| Specialist Agent  | Responsibilities                                                | Owns Tool(s)                          | Module |
|-------------------|------------------------------------------------------------------|----------------------------------------|--------|
| **Calendar Agent**  | Daily agenda, meeting prep, availability checks, event lookup   | Google Calendar (`tools/calendar.py`)   | 5      |
| **Email Agent**     | Inbox summaries, important email detection, draft replies, follow-ups | Gmail (`tools/gmail.py`)          | 5      |
| **Research Agent**  | Web search, competitor research, industry news, market summaries | Tavily (`tools/tavily.py`)             | 5      |
| **Knowledge Agent** | Search documents/notes, retrieve past decisions, business knowledge | Pinecone retriever (`tools/knowledge.py`) | 6   |
| **Briefing Agent**  | Format multi-source data into briefings, send via Telegram       | Telegram (`tools/telegram.py`)          | 5      |

Each specialist is a self-contained ReAct agent: its own system prompt, its own tool list, its own reasoning loop. The supervisor calls it via a single function signature, e.g. `calendar_agent.invoke({"messages": [...]})`, and only sees the final text result.

---

## 5. Guardrail Policy

The system distinguishes **read/research/draft actions** (safe, autonomous) from **write/send/destructive actions** (require human approval before execution). This policy is enforced in Module 9 via LangGraph `interrupt`.

| Action                                   | Specialist        | Classification        | Auto-allowed? |
|-------------------------------------------|-------------------|------------------------|----------------|
| Read calendar events / check availability | Calendar Agent    | Read                   | ✅ Yes |
| Create or update a calendar event          | Calendar Agent    | Write                  | ⛔ Approval required |
| Read / search / summarize emails           | Email Agent       | Read                   | ✅ Yes |
| Draft an email reply                       | Email Agent       | Draft (not sent)       | ✅ Yes |
| Send an email                              | Email Agent       | Send                   | ⛔ Approval required |
| Web search / research summary              | Research Agent    | Read                   | ✅ Yes |
| Query knowledge base                       | Knowledge Agent   | Read                   | ✅ Yes |
| Format a briefing                          | Briefing Agent    | Draft                  | ✅ Yes |
| Send a briefing/message to Telegram        | Briefing Agent    | Send (external comms)  | ⛔ Approval required* |
| Delete anything (email, event, doc)        | Any               | Destructive            | ⛔ Approval required |

\* *Note:* when the user's own request explicitly asks the agent to "send my morning briefing to Telegram," that single, user-initiated send may be treated as pre-approved for that request only. Any *additional* or *unprompted* sends (e.g., the agent deciding on its own to message someone else) always require approval. The exact rule set is finalized and implemented in Module 9.

**Enforcement mechanism (Module 9 preview):** approval-required tool calls are wrapped so that, instead of executing immediately, they raise a LangGraph `interrupt`, which pauses the graph and stores a pending action. A separate `/approvals` endpoint lets the user approve or reject; approval resumes the graph and the tool executes.

---

## 6. Summary

- The supervisor is a thin routing layer — it knows *which domain* a request belongs to, not *how* to do it.
- Specialists encapsulate domain logic and own their tools, keeping prompts and tool surfaces small and testable in isolation.
- The morning briefing example demonstrates multi-specialist orchestration: 4 specialists gather information, 1 specialist formats and delivers it.
- The guardrail table is the contract that Module 9 implements in code — every tool function will be tagged as `read`, `draft`, `send`, or `destructive`, and only `read`/`draft` run without interruption.

Next: [Module 2 — Project Setup](../ROADMAP.md#module-2--project-setup).

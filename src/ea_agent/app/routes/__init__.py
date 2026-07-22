"""Aggregates all route modules into a single router for the app factory.

Each route group (health, agent, and future ones like approvals in Module 9)
lives in its own file here. New route modules just need to be imported and
included below.
"""

from fastapi import APIRouter

from ea_agent.app.routes import agent, approvals, health, jobs, memory, rag

router = APIRouter()
router.include_router(health.router)
router.include_router(agent.router)
router.include_router(rag.router)
router.include_router(memory.router)
router.include_router(approvals.router)
router.include_router(jobs.router)

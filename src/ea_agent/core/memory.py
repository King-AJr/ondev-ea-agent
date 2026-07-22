"""LangGraph conversation checkpointer backed by SQLite.

The checkpointer persists the full message history for every thread_id.
Passing the same thread_id across requests gives the supervisor access to
previous turns, enabling genuine multi-turn conversation memory without any
changes to the agent logic itself.

Usage:
    checkpointer = get_checkpointer()
    agent = create_react_agent(..., checkpointer=checkpointer)
    agent.invoke(input, config={"configurable": {"thread_id": thread_id}})
"""

import sqlite3
from functools import lru_cache
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

_DB_PATH = Path("data/memory.db")


@lru_cache(maxsize=1)
def get_checkpointer() -> SqliteSaver:
    """Return the shared SQLite checkpointer, created once per process.

    The SQLite connection has check_same_thread=False so FastAPI worker
    threads can all share it safely (SqliteSaver uses an internal lock).
    The data/ directory and the DB file are created on first call.
    """
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return saver

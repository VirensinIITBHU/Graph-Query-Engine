"""
Neo4j access, in two roles:
- admin driver: seeding and graph analytics (write access).
- read-only driver: everything the web app does (the llm_reader account, READ mode).
Each driver is created once per process.
"""
import os
import threading

from neo4j import Driver, GraphDatabase

_lock = threading.Lock()
_admin: Driver | None = None
_readonly: Driver | None = None


def _make(user: str, password: str) -> Driver:
    return GraphDatabase.driver(os.getenv("NEO4J_URI", "bolt://localhost:7687"), auth=(user, password))


def get_admin_driver() -> Driver:
    global _admin
    with _lock:
        if _admin is None:
            _admin = _make(os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "password"))
        return _admin


def get_readonly_driver() -> Driver:
    global _readonly
    with _lock:
        if _readonly is None:
            _readonly = _make(os.getenv("NEO4J_READONLY_USER", "llm_reader"), os.getenv("NEO4J_READONLY_PASSWORD", ""))
        return _readonly


def read_session():
    """A session the server refuses to write in (READ access mode), on the read-only account."""
    return get_readonly_driver().session(default_access_mode="READ")


def close_all() -> None:
    global _admin, _readonly
    with _lock:
        for driver in (_admin, _readonly):
            if driver is not None:
                driver.close()
        _admin = _readonly = None

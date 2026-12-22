"""
One-shot setup, run by the `seed` container: make sure the read-only account exists with the
configured password, then load the graph (skipped when an up-to-date one is already present).

  python -m cli.bootstrap            # seed if the graph is empty or outdated
  FORCE_SEED=1 python -m cli.bootstrap   # rebuild the graph anyway
"""
import os
import re
import sys

from dotenv import load_dotenv

load_dotenv()

from neo4j.exceptions import ClientError  # noqa: E402

from app.db import close_all, get_admin_driver  # noqa: E402

USERNAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def ensure_readonly_user() -> None:
    user = os.getenv("NEO4J_READONLY_USER", "llm_reader")
    password = os.getenv("NEO4J_READONLY_PASSWORD", "")
    if not USERNAME.match(user):
        sys.exit(f"NEO4J_READONLY_USER has invalid characters: {user!r}")
    if not password:
        sys.exit("NEO4J_READONLY_PASSWORD is not set in .env")

    # User names cannot be parameters in Cypher, so the name is validated above and interpolated.
    with get_admin_driver().session() as session:
        session.run(f"CREATE USER {user} IF NOT EXISTS SET PASSWORD $pw CHANGE NOT REQUIRED", pw=password).consume()
        try:
            session.run(f"ALTER USER {user} SET PASSWORD $pw CHANGE NOT REQUIRED", pw=password).consume()
        except ClientError as exc:
            # Neo4j rejects a "new" password identical to the current one: that is already the desired state.
            if "cannot be the same" not in str(exc):
                raise
    print(f"Read-only account '{user}' is ready.")


def main() -> None:
    from app.services.graph_builder import DATA_VERSION, GraphBuilder

    try:
        ensure_readonly_user()
        version = GraphBuilder().current_version()
        if version == DATA_VERSION and os.getenv("FORCE_SEED") != "1":
            print("Graph is up to date; skipping seed. Set FORCE_SEED=1 to rebuild it anyway.")
            return
        if version is not None:
            print(f"Rebuilding the graph (loaded version {version}, current version {DATA_VERSION}).")
        from cli.seed_db import main as seed
        seed()
    finally:
        close_all()


if __name__ == "__main__":
    main()

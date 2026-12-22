"""
One-shot setup, run by the `seed` container: make sure the read-only account exists with the
configured password, then load the graph (skipped when data is already present).

  python -m cli.bootstrap            # seed only if the graph is empty
  FORCE_SEED=1 python -m cli.bootstrap   # re-run the seed anyway (safe: loads use MERGE)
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


def graph_is_seeded() -> bool:
    with get_admin_driver().session() as session:
        count = session.run("MATCH (so:SalesOrder) RETURN count(so) AS n").single()["n"]
    return count > 0


def main() -> None:
    try:
        ensure_readonly_user()
        if graph_is_seeded() and os.getenv("FORCE_SEED") != "1":
            print("Graph already contains data; skipping seed. Set FORCE_SEED=1 to re-run.")
            return
        from cli.seed_db import main as seed
        seed()
    finally:
        close_all()


if __name__ == "__main__":
    main()

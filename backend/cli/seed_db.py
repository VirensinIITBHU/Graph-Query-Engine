"""
Loads the sample data, plus any rows imported through the app, into Neo4j from scratch, then runs the graph analytics.
"""
from dotenv import load_dotenv

load_dotenv()

from app.services.dataset import load_all  # noqa: E402
from app.services.gds_analytics import GraphAnalyticsEngine  # noqa: E402
from app.services.graph_builder import NODES, GraphBuilder  # noqa: E402


def main():
    builder = GraphBuilder()
    tables = load_all()  # read everything first, so bad data cannot leave us empty

    print("1/2 Loading and linking records")
    builder.load(tables, clear=True)
    for table, label in NODES:
        print(f"    {label}: {len(tables[table])}")

    print("2/2 Graph analytics")
    GraphAnalyticsEngine().run_all_analytics()
    builder.stamp_version()
    print("Done.")


if __name__ == "__main__":
    main()

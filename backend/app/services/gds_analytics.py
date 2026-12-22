from app.db import get_admin_driver
from app.services.graph_builder import LABELS

RELATIONSHIPS = ["PLACED", "CONTAINS", "FULFILLS", "SHIPS_FROM", "BILLED_FOR", "BILLS_PRODUCT", "POSTED_TO", "CANCELS"]

ALGORITHMS = [
    ("wcc", "wcc_component_id", "groups of records with no link between them"),
    ("pageRank", "pagerank_score", "influence"),
    ("louvain", "community_id", "clusters"),
    ("degree", "degree_centrality", "number of direct connections"),
]


class GraphAnalyticsEngine:
    """Runs GDS algorithms and writes each result to a node property."""

    def __init__(self):
        self.driver = get_admin_driver()

    def run_all_analytics(self):
        with self.driver.session() as session:
            session.run("CALL gds.graph.drop('o2c_graph', false) YIELD graphName").consume()
            # UNDIRECTED: with directions, a product (only incoming links) would have zero connections.
            session.run(
                "CALL gds.graph.project('o2c_graph', $labels, $rels) YIELD graphName",
                labels=LABELS,
                rels={r: {"orientation": "UNDIRECTED"} for r in RELATIONSHIPS},
            ).consume()
            try:
                for algorithm, prop, meaning in ALGORITHMS:
                    session.run(
                        f"CALL gds.{algorithm}.write('o2c_graph', {{writeProperty: $prop}}) YIELD nodePropertiesWritten",
                        prop=prop,
                    ).consume()
                    print(f"    {prop}: {meaning}")
            finally:
                session.run("CALL gds.graph.drop('o2c_graph', false) YIELD graphName").consume()

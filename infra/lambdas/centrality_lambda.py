"""
Weekly centrality computation Lambda.
Triggered by EventBridge: cron(0 3 ? * SUN *)  — 03:00 UTC every Sunday.

Reads follower edges from Aurora, computes degree and approximate betweenness
centrality using NetworkX, writes results to analytics.centrality_scores.
"""
import os
import json
import asyncio
import logging
from datetime import datetime, timezone

import networkx as nx
import asyncpg

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

DATABASE_URL = os.environ["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")


async def compute_centrality():
    conn = await asyncpg.connect(DATABASE_URL)

    try:
        logger.info("Fetching follower edges from Aurora...")
        rows = await conn.fetch("SELECT follower_id, followee_id FROM follows")
        logger.info(f"Loaded {len(rows)} follow edges")

        if not rows:
            logger.info("No edges found, skipping centrality computation")
            return

        # Build directed graph
        G = nx.DiGraph()
        G.add_edges_from([(row["follower_id"], row["followee_id"]) for row in rows])

        logger.info(f"Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

        # Degree centrality (fast, O(n))
        degree_centrality = nx.degree_centrality(G)

        # Approximate betweenness (k-sample for large graphs)
        node_count = G.number_of_nodes()
        k_sample = min(node_count, 100)  # sample 100 nodes for pilot scale
        betweenness = nx.betweenness_centrality(G, k=k_sample, normalized=True)

        # Write to analytics.centrality_scores
        now = datetime.now(timezone.utc)

        # Clear old scores
        await conn.execute("DELETE FROM analytics.centrality_scores")

        # Bulk insert
        import uuid
        records = [
            (
                str(uuid.uuid4()),
                user_id,
                degree_centrality.get(user_id, 0.0),
                betweenness.get(user_id, 0.0),
                now,
            )
            for user_id in G.nodes()
        ]

        await conn.executemany(
            """
            INSERT INTO analytics.centrality_scores
                (id, user_id, degree_centrality, betweenness_approx, computed_at)
            VALUES ($1, $2, $3, $4, $5)
            """,
            records,
        )

        logger.info(f"Wrote {len(records)} centrality scores to analytics.centrality_scores")

        # Log top 5 by degree for visibility
        top5 = sorted(degree_centrality.items(), key=lambda x: x[1], reverse=True)[:5]
        logger.info(f"Top 5 by degree centrality: {top5}")

    finally:
        await conn.close()


def handler(event, context):
    """Lambda entry point."""
    logger.info("Centrality Lambda invoked")
    asyncio.run(compute_centrality())
    return {"statusCode": 200, "body": json.dumps("Centrality computation complete")}


if __name__ == "__main__":
    # Local test run
    asyncio.run(compute_centrality())

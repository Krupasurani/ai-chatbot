#!/usr/bin/env python3
"""
Template Ingestion Script for Pinecone.

This script fetches templates from DevCenter API and indexes them in Pinecone
for semantic search and recommendations.

Usage:
    python scripts/ingest_templates_to_pinecone.py [--force]

Options:
    --force    Force re-indexing of all templates (delete and recreate)
"""

import sys
import asyncio
import argparse
from pathlib import Path

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.core.pinecone_store import pinecone_store
from app.services.devcenter_client import devcenter_client
from app.utils.logger import setup_logger
from app.config import settings

logger = setup_logger(__name__)


async def fetch_templates():
    """Fetch all templates from DevCenter API."""
    logger.info("Fetching templates from DevCenter API...")
    templates = await devcenter_client.get_all_templates()
    logger.info(f"Fetched {len(templates)} templates")
    return templates


async def index_templates(templates, force=False):
    """
    Index templates in Pinecone.

    Args:
        templates: List of Template objects
        force: If True, delete existing data and re-index
    """
    if force:
        logger.warning("Force mode enabled - will re-index all templates")

    logger.info(f"Indexing {len(templates)} templates to Pinecone...")

    results = await pinecone_store.index_templates_batch(templates)

    logger.info(f"""
Template Indexing Complete:
---------------------------
Success: {results['success']}
Failed:  {results['failed']}
Total:   {len(templates)}
""")

    return results


async def verify_indexing():
    """Verify that templates were indexed correctly."""
    logger.info("Verifying indexing...")

    stats = pinecone_store.get_index_stats()

    logger.info(f"""
Pinecone Index Statistics:
-------------------------
Index Name:     {stats.get('index_name', 'N/A')}
Total Vectors:  {stats.get('total_vectors', 0)}
Dimension:      {stats.get('dimension', 0)}
Namespaces:     {stats.get('namespaces', {})}
""")

    # Test search
    logger.info("Testing search functionality...")
    test_query = "Java SpringBoot application"
    results = await pinecone_store.search_templates(test_query, top_k=3)

    if results:
        logger.info(f"✓ Search test successful - found {len(results)} results for '{test_query}':")
        for i, template in enumerate(results, 1):
            logger.info(f"  {i}. {template.displayName} (ID: {template.id})")
    else:
        logger.warning("✗ Search test returned no results")


async def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(description="Ingest templates to Pinecone")
    parser.add_argument("--force", action="store_true", help="Force re-indexing")
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("Template Ingestion to Pinecone")
    logger.info("=" * 60)

    # Check configuration
    if not settings.pinecone_api_key:
        logger.error("Pinecone API key not configured!")
        logger.error("Please set PINECONE_API_KEY in your .env file")
        sys.exit(1)

    if not settings.devcenter_oauth_token:
        logger.warning("DevCenter OAuth token not configured!")
        logger.warning("Set DEVCENTER_OAUTH_TOKEN in .env for API access")

    try:
        # Step 1: Fetch templates
        templates = await fetch_templates()

        if not templates:
            logger.error("No templates fetched from DevCenter API")
            logger.error("Please check your DevCenter API configuration and token")
            sys.exit(1)

        # Step 2: Index templates
        results = await index_templates(templates, force=args.force)

        if results['failed'] > 0:
            logger.warning(f"{results['failed']} templates failed to index")

        # Step 3: Verify indexing
        await verify_indexing()

        logger.info("=" * 60)
        logger.info("Template ingestion completed successfully!")
        logger.info("=" * 60)

    except KeyboardInterrupt:
        logger.info("\nIngestion cancelled by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Error during template ingestion: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    # Run async main
    asyncio.run(main())

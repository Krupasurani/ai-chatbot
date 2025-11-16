"""
Pinecone Vector Store Service for Template Storage and Retrieval.

This module handles all interactions with Pinecone for storing and searching
DevCenter templates using semantic similarity.
"""

import json
from typing import List, Dict, Any, Optional
from pinecone import Pinecone, ServerlessSpec
from openai import OpenAI
from app.config import settings
from app.utils.logger import setup_logger
from app.models.schemas import Template

logger = setup_logger(__name__)


class PineconeTemplateStore:
    """Service for managing templates in Pinecone vector database."""

    def __init__(self):
        """Initialize Pinecone client and OpenAI for embeddings."""
        self.openai_client = OpenAI(api_key=settings.openai_api_key)
        self.pc = None
        self.index = None

        if settings.pinecone_api_key:
            try:
                self.pc = Pinecone(api_key=settings.pinecone_api_key)
                self._initialize_index()
                logger.info("Pinecone initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Pinecone: {e}")
        else:
            logger.warning("Pinecone API key not configured. Template search will be limited.")

    def _initialize_index(self):
        """Initialize or connect to Pinecone index."""
        try:
            # Check if index exists
            existing_indexes = self.pc.list_indexes()
            index_names = [idx['name'] for idx in existing_indexes]

            if settings.pinecone_index_name not in index_names:
                logger.info(f"Creating new Pinecone index: {settings.pinecone_index_name}")
                self.pc.create_index(
                    name=settings.pinecone_index_name,
                    dimension=settings.pinecone_dimension,
                    metric='cosine',
                    spec=ServerlessSpec(
                        cloud='aws',
                        region=settings.pinecone_environment or 'us-east-1'
                    )
                )

            # Connect to index
            self.index = self.pc.Index(settings.pinecone_index_name)
            logger.info(f"Connected to Pinecone index: {settings.pinecone_index_name}")

        except Exception as e:
            logger.error(f"Error initializing Pinecone index: {e}")
            raise

    def _create_embedding(self, text: str) -> List[float]:
        """Create embedding vector for text using OpenAI."""
        try:
            response = self.openai_client.embeddings.create(
                model=settings.embedding_model,
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error creating embedding: {e}")
            raise

    def _prepare_template_text(self, template: Template) -> str:
        """
        Prepare template data as searchable text.

        Combines key template information for semantic search.
        """
        text_parts = [
            f"Template: {template.displayName}",
            f"Description: {template.description}",
            f"Category: {template.category}",
            f"Technology: {template.tech}",
            f"Build Tool: {template.buildTech}",
            f"Platform: {template.platformType}",
            f"Tags: {', '.join(template.tags)}",
            f"Use Cases: {', '.join(template.outputComponents)}",
        ]

        # Add field information
        if template.fields:
            field_names = [f.displayName for f in template.fields]
            text_parts.append(f"Fields: {', '.join(field_names)}")

        return "\n".join(text_parts)

    def _prepare_template_metadata(self, template: Template) -> Dict[str, Any]:
        """
        Prepare template metadata for Pinecone storage.

        Note: Pinecone metadata has size limits, so we store only essential info.
        Full template is stored in JSON field.
        """
        return {
            "template_id": template.id,
            "template_name": template.templateName,
            "display_name": template.displayName,
            "category": template.category,
            "tech": template.tech,
            "platform": template.platformType,
            "lifecycle_stage": template.templateLifeCycleStage,
            # Store complete template as JSON string
            "template_json": json.dumps(template.dict())
        }

    async def index_template(self, template: Template) -> bool:
        """
        Index a single template in Pinecone.

        Args:
            template: Template object to index

        Returns:
            bool: True if successful, False otherwise
        """
        if not self.index:
            logger.warning("Pinecone index not available")
            return False

        try:
            # Prepare text for embedding
            template_text = self._prepare_template_text(template)

            # Create embedding
            embedding = self._create_embedding(template_text)

            # Prepare metadata
            metadata = self._prepare_template_metadata(template)

            # Upsert to Pinecone
            self.index.upsert(
                vectors=[
                    {
                        "id": f"template_{template.id}",
                        "values": embedding,
                        "metadata": metadata
                    }
                ],
                namespace="templates"
            )

            logger.info(f"Successfully indexed template: {template.displayName} (ID: {template.id})")
            return True

        except Exception as e:
            logger.error(f"Error indexing template {template.id}: {e}")
            return False

    async def index_templates_batch(self, templates: List[Template]) -> Dict[str, int]:
        """
        Index multiple templates in batch.

        Args:
            templates: List of Template objects

        Returns:
            Dict with success/failure counts
        """
        if not self.index:
            logger.warning("Pinecone index not available")
            return {"success": 0, "failed": 0}

        results = {"success": 0, "failed": 0}

        # Process in batches of 100 (Pinecone limit)
        batch_size = 100

        for i in range(0, len(templates), batch_size):
            batch = templates[i:i + batch_size]
            vectors = []

            for template in batch:
                try:
                    template_text = self._prepare_template_text(template)
                    embedding = self._create_embedding(template_text)
                    metadata = self._prepare_template_metadata(template)

                    vectors.append({
                        "id": f"template_{template.id}",
                        "values": embedding,
                        "metadata": metadata
                    })

                except Exception as e:
                    logger.error(f"Error preparing template {template.id}: {e}")
                    results["failed"] += 1
                    continue

            # Upsert batch
            if vectors:
                try:
                    self.index.upsert(vectors=vectors, namespace="templates")
                    results["success"] += len(vectors)
                    logger.info(f"Successfully indexed batch of {len(vectors)} templates")
                except Exception as e:
                    logger.error(f"Error upserting batch: {e}")
                    results["failed"] += len(vectors)

        return results

    async def search_templates(
        self,
        query: str,
        top_k: int = None,
        filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[Template]:
        """
        Search for templates using semantic similarity.

        Args:
            query: Natural language search query
            top_k: Number of results to return (default from settings)
            filter_dict: Optional filters (e.g., {"category": "Backend"})

        Returns:
            List of Template objects matching the query
        """
        if not self.index:
            logger.warning("Pinecone index not available")
            return []

        if top_k is None:
            top_k = settings.template_search_top_k

        try:
            # Create query embedding
            query_embedding = self._create_embedding(query)

            # Search Pinecone
            search_results = self.index.query(
                vector=query_embedding,
                top_k=top_k,
                namespace="templates",
                filter=filter_dict,
                include_metadata=True
            )

            # Convert results to Template objects
            templates = []
            for match in search_results.matches:
                if match.metadata and "template_json" in match.metadata:
                    try:
                        template_dict = json.loads(match.metadata["template_json"])
                        template = Template(**template_dict)
                        templates.append(template)
                        logger.debug(f"Found template: {template.displayName} (score: {match.score:.3f})")
                    except Exception as e:
                        logger.error(f"Error parsing template from metadata: {e}")

            logger.info(f"Found {len(templates)} templates for query: '{query}'")
            return templates

        except Exception as e:
            logger.error(f"Error searching templates: {e}")
            return []

    async def get_template_by_id(self, template_id: str) -> Optional[Template]:
        """
        Retrieve a specific template by ID.

        Args:
            template_id: Template ID to retrieve

        Returns:
            Template object if found, None otherwise
        """
        if not self.index:
            logger.warning("Pinecone index not available")
            return None

        try:
            result = self.index.fetch(
                ids=[f"template_{template_id}"],
                namespace="templates"
            )

            if result.vectors and f"template_{template_id}" in result.vectors:
                vector_data = result.vectors[f"template_{template_id}"]
                if vector_data.metadata and "template_json" in vector_data.metadata:
                    template_dict = json.loads(vector_data.metadata["template_json"])
                    return Template(**template_dict)

            return None

        except Exception as e:
            logger.error(f"Error fetching template {template_id}: {e}")
            return None

    async def delete_template(self, template_id: str) -> bool:
        """
        Delete a template from the index.

        Args:
            template_id: Template ID to delete

        Returns:
            bool: True if successful
        """
        if not self.index:
            logger.warning("Pinecone index not available")
            return False

        try:
            self.index.delete(
                ids=[f"template_{template_id}"],
                namespace="templates"
            )
            logger.info(f"Deleted template: {template_id}")
            return True

        except Exception as e:
            logger.error(f"Error deleting template {template_id}: {e}")
            return False

    async def get_all_templates(self) -> List[Template]:
        """
        Get all templates from the index.

        Note: This is a fallback method. For large datasets,
        prefer using search_templates() with appropriate filters.

        Returns:
            List of all Template objects
        """
        if not self.index:
            logger.warning("Pinecone index not available")
            return []

        try:
            # Query with a dummy vector to get all results
            # Note: This is not efficient for large datasets
            # Consider using pagination for production
            stats = self.index.describe_index_stats()
            total_vectors = stats.namespaces.get("templates", {}).get("vector_count", 0)

            if total_vectors == 0:
                return []

            # For now, return empty list and log warning
            # In production, implement proper pagination
            logger.warning("get_all_templates() not fully implemented for large datasets")
            return []

        except Exception as e:
            logger.error(f"Error getting all templates: {e}")
            return []

    def get_index_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the Pinecone index.

        Returns:
            Dictionary with index statistics
        """
        if not self.index:
            return {"error": "Pinecone index not available"}

        try:
            stats = self.index.describe_index_stats()
            return {
                "total_vectors": stats.total_vector_count,
                "namespaces": stats.namespaces,
                "dimension": settings.pinecone_dimension,
                "index_name": settings.pinecone_index_name
            }
        except Exception as e:
            logger.error(f"Error getting index stats: {e}")
            return {"error": str(e)}


# Global instance
pinecone_store = PineconeTemplateStore()

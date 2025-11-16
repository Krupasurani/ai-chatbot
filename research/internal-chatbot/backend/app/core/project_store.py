"""
ChromaDB Project Store Service for Local Project Management.

This module handles all local storage and retrieval of created projects
using ChromaDB with metadata and unique project IDs.
"""

import json
from typing import List, Dict, Any, Optional
from datetime import datetime
import chromadb
from chromadb.config import Settings as ChromaSettings
from app.config import settings
from app.utils.logger import setup_logger
from app.models.schemas import (
    LocalProjectMetadata,
    LocalProjectUpdate,
    LocalProjectResponse,
    Project
)

logger = setup_logger(__name__)


class ChromaProjectStore:
    """Service for managing projects in ChromaDB."""

    def __init__(self):
        """Initialize ChromaDB client and collection."""
        try:
            self.client = chromadb.PersistentClient(
                path=settings.chroma_persist_dir,
                settings=ChromaSettings(
                    anonymized_telemetry=False,
                    allow_reset=True
                )
            )

            # Get or create projects collection
            self.collection = self.client.get_or_create_collection(
                name=settings.chroma_projects_collection,
                metadata={"description": "DevCenter created projects with metadata"}
            )

            logger.info(f"ChromaDB initialized: {settings.chroma_persist_dir}")
            logger.info(f"Projects collection: {settings.chroma_projects_collection}")

        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            raise

    def _serialize_datetime(self, dt: Optional[datetime]) -> Optional[str]:
        """Convert datetime to ISO format string."""
        return dt.isoformat() if dt else None

    def _deserialize_datetime(self, dt_str: Optional[str]) -> Optional[datetime]:
        """Convert ISO format string to datetime."""
        try:
            return datetime.fromisoformat(dt_str) if dt_str else None
        except Exception:
            return None

    def _prepare_project_metadata(self, project_meta: LocalProjectMetadata) -> Dict[str, Any]:
        """
        Prepare project metadata for ChromaDB storage.

        ChromaDB metadata must be simple types (str, int, float, bool).
        Complex types are JSON serialized.
        """
        metadata = {
            "project_id": project_meta.project_id,
            "user_email": project_meta.user_email,
            "template_id": project_meta.template_id,
            "template_name": project_meta.template_name,
            "project_name": project_meta.project_name,
            "project_description": project_meta.project_description,
            "project_status": project_meta.project_status,
            "creation_started_at": self._serialize_datetime(project_meta.creation_started_at),
            "creation_completed_at": self._serialize_datetime(project_meta.creation_completed_at),
            "last_updated_at": self._serialize_datetime(project_meta.last_updated_at),
        }

        # Add optional fields
        if project_meta.gitlab_web_url:
            metadata["gitlab_web_url"] = project_meta.gitlab_web_url
        if project_meta.gitlab_project_id:
            metadata["gitlab_project_id"] = project_meta.gitlab_project_id

        # Serialize custom metadata as JSON
        if project_meta.custom_metadata:
            metadata["custom_metadata_json"] = json.dumps(project_meta.custom_metadata)

        return metadata

    def _prepare_project_document(self, project_meta: LocalProjectMetadata) -> str:
        """
        Prepare searchable text document for the project.

        This text is used for semantic search.
        """
        doc_parts = [
            f"Project: {project_meta.project_name}",
            f"Description: {project_meta.project_description}",
            f"Template: {project_meta.template_name}",
            f"User: {project_meta.user_email}",
            f"Status: {project_meta.project_status}",
        ]

        if project_meta.custom_metadata:
            doc_parts.append(f"Custom Data: {json.dumps(project_meta.custom_metadata)}")

        return "\n".join(doc_parts)

    async def save_project(self, project_meta: LocalProjectMetadata) -> bool:
        """
        Save or update project in ChromaDB.

        Args:
            project_meta: Project metadata to save

        Returns:
            bool: True if successful
        """
        try:
            # Prepare data
            metadata = self._prepare_project_metadata(project_meta)
            document = self._prepare_project_document(project_meta)

            # Upsert to ChromaDB
            self.collection.upsert(
                ids=[project_meta.project_id],
                documents=[document],
                metadatas=[metadata]
            )

            logger.info(f"Saved project: {project_meta.project_name} (ID: {project_meta.project_id})")
            return True

        except Exception as e:
            logger.error(f"Error saving project {project_meta.project_id}: {e}")
            return False

    async def get_project(self, project_id: str) -> Optional[LocalProjectResponse]:
        """
        Retrieve a project by ID.

        Args:
            project_id: Unique project identifier

        Returns:
            LocalProjectResponse if found, None otherwise
        """
        try:
            result = self.collection.get(
                ids=[project_id],
                include=["metadatas"]
            )

            if not result["ids"]:
                return None

            metadata = result["metadatas"][0]

            # Parse custom metadata if present
            custom_metadata = None
            if "custom_metadata_json" in metadata:
                try:
                    custom_metadata = json.loads(metadata["custom_metadata_json"])
                except Exception as e:
                    logger.error(f"Error parsing custom metadata: {e}")

            return LocalProjectResponse(
                project_id=metadata["project_id"],
                user_email=metadata["user_email"],
                template_id=metadata["template_id"],
                template_name=metadata["template_name"],
                project_name=metadata["project_name"],
                project_description=metadata["project_description"],
                project_status=metadata["project_status"],
                gitlab_web_url=metadata.get("gitlab_web_url"),
                gitlab_project_id=metadata.get("gitlab_project_id"),
                creation_started_at=metadata["creation_started_at"],
                creation_completed_at=metadata.get("creation_completed_at"),
                last_updated_at=metadata["last_updated_at"],
                custom_metadata=custom_metadata
            )

        except Exception as e:
            logger.error(f"Error retrieving project {project_id}: {e}")
            return None

    async def get_user_projects(self, user_email: str) -> List[LocalProjectResponse]:
        """
        Get all projects for a specific user.

        Args:
            user_email: User's email address

        Returns:
            List of LocalProjectResponse objects
        """
        try:
            result = self.collection.get(
                where={"user_email": user_email},
                include=["metadatas"]
            )

            projects = []
            for i, project_id in enumerate(result["ids"]):
                metadata = result["metadatas"][i]

                # Parse custom metadata
                custom_metadata = None
                if "custom_metadata_json" in metadata:
                    try:
                        custom_metadata = json.loads(metadata["custom_metadata_json"])
                    except Exception:
                        pass

                project = LocalProjectResponse(
                    project_id=metadata["project_id"],
                    user_email=metadata["user_email"],
                    template_id=metadata["template_id"],
                    template_name=metadata["template_name"],
                    project_name=metadata["project_name"],
                    project_description=metadata["project_description"],
                    project_status=metadata["project_status"],
                    gitlab_web_url=metadata.get("gitlab_web_url"),
                    gitlab_project_id=metadata.get("gitlab_project_id"),
                    creation_started_at=metadata["creation_started_at"],
                    creation_completed_at=metadata.get("creation_completed_at"),
                    last_updated_at=metadata["last_updated_at"],
                    custom_metadata=custom_metadata
                )
                projects.append(project)

            logger.info(f"Retrieved {len(projects)} projects for user: {user_email}")
            return projects

        except Exception as e:
            logger.error(f"Error retrieving projects for user {user_email}: {e}")
            return []

    async def update_project(
        self,
        project_id: str,
        update_data: LocalProjectUpdate
    ) -> Optional[LocalProjectResponse]:
        """
        Update project metadata.

        Args:
            project_id: Project ID to update
            update_data: Update data

        Returns:
            Updated LocalProjectResponse if successful
        """
        try:
            # Get existing project
            existing = await self.get_project(project_id)
            if not existing:
                logger.warning(f"Project not found for update: {project_id}")
                return None

            # Get full metadata from ChromaDB
            result = self.collection.get(
                ids=[project_id],
                include=["metadatas"]
            )
            metadata = result["metadatas"][0]

            # Update fields
            if update_data.project_description is not None:
                metadata["project_description"] = update_data.project_description

            if update_data.custom_metadata is not None:
                metadata["custom_metadata_json"] = json.dumps(update_data.custom_metadata)

            # Update timestamp
            metadata["last_updated_at"] = datetime.now().isoformat()

            # Prepare updated document
            # Reconstruct project_meta for document generation
            custom_meta = None
            if "custom_metadata_json" in metadata:
                custom_meta = json.loads(metadata["custom_metadata_json"])

            updated_meta = LocalProjectMetadata(
                project_id=metadata["project_id"],
                user_email=metadata["user_email"],
                template_id=metadata["template_id"],
                template_name=metadata["template_name"],
                project_name=metadata["project_name"],
                project_description=metadata["project_description"],
                project_status=metadata["project_status"],
                gitlab_web_url=metadata.get("gitlab_web_url"),
                gitlab_project_id=metadata.get("gitlab_project_id"),
                creation_started_at=self._deserialize_datetime(metadata["creation_started_at"]),
                creation_completed_at=self._deserialize_datetime(metadata.get("creation_completed_at")),
                last_updated_at=self._deserialize_datetime(metadata["last_updated_at"]),
                custom_metadata=custom_meta
            )

            document = self._prepare_project_document(updated_meta)

            # Update in ChromaDB
            self.collection.update(
                ids=[project_id],
                documents=[document],
                metadatas=[metadata]
            )

            logger.info(f"Updated project: {project_id}")

            # Return updated project
            return await self.get_project(project_id)

        except Exception as e:
            logger.error(f"Error updating project {project_id}: {e}")
            return None

    async def update_project_status(
        self,
        project_id: str,
        project: Project
    ) -> bool:
        """
        Update project status from DevCenter API response.

        Args:
            project_id: Local project ID
            project: DevCenter Project object with latest status

        Returns:
            bool: True if successful
        """
        try:
            # Get existing project
            result = self.collection.get(
                ids=[project_id],
                include=["metadatas"]
            )

            if not result["ids"]:
                logger.warning(f"Project not found for status update: {project_id}")
                return False

            metadata = result["metadatas"][0]

            # Update status and timestamps
            metadata["project_status"] = project.projectStatus
            metadata["last_updated_at"] = datetime.now().isoformat()

            # Update GitLab info if available
            if project.gitLabProjectInfo:
                metadata["gitlab_web_url"] = project.gitLabProjectInfo.webUrl
                metadata["gitlab_project_id"] = project.gitLabProjectInfo.id

            # Update completion time if project is created
            if project.projectStatus == "created" and project.projectCreationEndTime:
                metadata["creation_completed_at"] = project.projectCreationEndTime

            # Update document (unchanged for status updates)
            result_docs = self.collection.get(
                ids=[project_id],
                include=["documents"]
            )
            document = result_docs["documents"][0] if result_docs["documents"] else ""

            # Update in ChromaDB
            self.collection.update(
                ids=[project_id],
                documents=[document],
                metadatas=[metadata]
            )

            logger.info(f"Updated project status: {project_id} -> {project.projectStatus}")
            return True

        except Exception as e:
            logger.error(f"Error updating project status {project_id}: {e}")
            return False

    async def delete_project(self, project_id: str) -> bool:
        """
        Delete a project from ChromaDB.

        Args:
            project_id: Project ID to delete

        Returns:
            bool: True if successful
        """
        try:
            self.collection.delete(ids=[project_id])
            logger.info(f"Deleted project: {project_id}")
            return True

        except Exception as e:
            logger.error(f"Error deleting project {project_id}: {e}")
            return False

    async def search_projects(
        self,
        query: str,
        user_email: Optional[str] = None,
        limit: int = 10
    ) -> List[LocalProjectResponse]:
        """
        Search projects using semantic similarity.

        Args:
            query: Search query
            user_email: Optional filter by user
            limit: Maximum results

        Returns:
            List of matching LocalProjectResponse objects
        """
        try:
            where_filter = {"user_email": user_email} if user_email else None

            result = self.collection.query(
                query_texts=[query],
                n_results=limit,
                where=where_filter,
                include=["metadatas", "distances"]
            )

            projects = []
            if result["ids"] and result["ids"][0]:
                for i, project_id in enumerate(result["ids"][0]):
                    metadata = result["metadatas"][0][i]

                    custom_metadata = None
                    if "custom_metadata_json" in metadata:
                        try:
                            custom_metadata = json.loads(metadata["custom_metadata_json"])
                        except Exception:
                            pass

                    project = LocalProjectResponse(
                        project_id=metadata["project_id"],
                        user_email=metadata["user_email"],
                        template_id=metadata["template_id"],
                        template_name=metadata["template_name"],
                        project_name=metadata["project_name"],
                        project_description=metadata["project_description"],
                        project_status=metadata["project_status"],
                        gitlab_web_url=metadata.get("gitlab_web_url"),
                        gitlab_project_id=metadata.get("gitlab_project_id"),
                        creation_started_at=metadata["creation_started_at"],
                        creation_completed_at=metadata.get("creation_completed_at"),
                        last_updated_at=metadata["last_updated_at"],
                        custom_metadata=custom_metadata
                    )
                    projects.append(project)

            logger.info(f"Found {len(projects)} projects for query: '{query}'")
            return projects

        except Exception as e:
            logger.error(f"Error searching projects: {e}")
            return []

    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the projects collection.

        Returns:
            Dictionary with collection statistics
        """
        try:
            count = self.collection.count()
            return {
                "total_projects": count,
                "collection_name": settings.chroma_projects_collection,
                "persist_directory": settings.chroma_persist_dir
            }
        except Exception as e:
            logger.error(f"Error getting collection stats: {e}")
            return {"error": str(e)}


# Global instance
project_store = ChromaProjectStore()

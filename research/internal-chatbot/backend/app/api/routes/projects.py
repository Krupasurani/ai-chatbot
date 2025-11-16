"""
Project Management API Routes.

Provides CRUD operations for local project storage with ChromaDB.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from app.core.project_store import project_store
from app.models.schemas import (
    LocalProjectResponse,
    LocalProjectUpdate
)
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

router = APIRouter()


@router.get("/projects", response_model=List[LocalProjectResponse])
async def get_all_projects(
    user_email: Optional[str] = Query(None, description="Filter by user email"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of projects to return")
):
    """
    Get all projects, optionally filtered by user.

    Args:
        user_email: Optional filter by user email
        limit: Maximum number of results

    Returns:
        List of LocalProjectResponse objects
    """
    try:
        if user_email:
            projects = await project_store.get_user_projects(user_email)
        else:
            # Get all projects (for admin use)
            # Note: This could be expensive for large datasets
            logger.warning("Fetching all projects without user filter")
            # For now, return empty list. Implement pagination if needed.
            projects = []

        # Apply limit
        projects = projects[:limit]

        return projects

    except Exception as e:
        logger.error(f"Error fetching projects: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch projects")


@router.get("/projects/user/{user_email}", response_model=List[LocalProjectResponse])
async def get_user_projects(user_email: str):
    """
    Get all projects for a specific user.

    Args:
        user_email: User's email address

    Returns:
        List of LocalProjectResponse objects
    """
    try:
        projects = await project_store.get_user_projects(user_email)
        return projects

    except Exception as e:
        logger.error(f"Error fetching projects for user {user_email}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch user projects")


@router.get("/projects/{project_id}", response_model=LocalProjectResponse)
async def get_project(project_id: str):
    """
    Get a specific project by ID.

    Args:
        project_id: Project UUID

    Returns:
        LocalProjectResponse object

    Raises:
        404: Project not found
    """
    try:
        project = await project_store.get_project(project_id)

        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")

        return project

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch project")


@router.patch("/projects/{project_id}", response_model=LocalProjectResponse)
async def update_project(project_id: str, update_data: LocalProjectUpdate):
    """
    Update project metadata.

    Args:
        project_id: Project UUID
        update_data: Update data (description, custom_metadata)

    Returns:
        Updated LocalProjectResponse object

    Raises:
        404: Project not found
    """
    try:
        updated_project = await project_store.update_project(project_id, update_data)

        if not updated_project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")

        return updated_project

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to update project")


@router.delete("/projects/{project_id}")
async def delete_project(project_id: str):
    """
    Delete a project from local storage.

    Args:
        project_id: Project UUID

    Returns:
        Success message

    Raises:
        404: Project not found
    """
    try:
        # Check if project exists
        project = await project_store.get_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail=f"Project {project_id} not found")

        # Delete project
        success = await project_store.delete_project(project_id)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to delete project")

        return {
            "message": f"Project {project_id} deleted successfully",
            "project_id": project_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting project {project_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete project")


@router.get("/projects/search", response_model=List[LocalProjectResponse])
async def search_projects(
    query: str = Query(..., description="Search query"),
    user_email: Optional[str] = Query(None, description="Filter by user email"),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of results")
):
    """
    Search projects using semantic similarity.

    Args:
        query: Search query
        user_email: Optional filter by user
        limit: Maximum number of results

    Returns:
        List of matching LocalProjectResponse objects
    """
    try:
        projects = await project_store.search_projects(
            query=query,
            user_email=user_email,
            limit=limit
        )

        return projects

    except Exception as e:
        logger.error(f"Error searching projects: {e}")
        raise HTTPException(status_code=500, detail="Failed to search projects")


@router.get("/projects/stats")
async def get_project_stats():
    """
    Get statistics about the project collection.

    Returns:
        Dictionary with collection statistics
    """
    try:
        stats = project_store.get_collection_stats()
        return stats

    except Exception as e:
        logger.error(f"Error fetching project stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch project stats")

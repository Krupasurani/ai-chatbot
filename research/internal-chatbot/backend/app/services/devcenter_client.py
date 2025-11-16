"""
DevCenter API Client for Template and Project Management.

This module handles all HTTP interactions with DevCenter APIs
for templates and projects, matching the exact API schemas.
"""

import asyncio
import httpx
from typing import List, Optional, Dict, Any
from app.config import settings
from app.utils.logger import setup_logger
from app.models.schemas import (
    Template,
    TemplateListResponse,
    Project,
    ProjectListResponse,
    ProjectCreateRequest,
    ProjectCreateResponse,
    TemplateFieldValue
)

logger = setup_logger(__name__)


class DevCenterAPIClient:
    """Client for DevCenter Template and Project APIs."""

    def __init__(self):
        """Initialize HTTP client with configuration."""
        self.template_base_url = settings.devcenter_template_api_base_url
        self.project_base_url = settings.devcenter_project_api_base_url
        self.oauth_token = settings.devcenter_oauth_token

        # HTTP client timeout configuration
        self.timeout = httpx.Timeout(
            timeout=settings.project_creation_timeout_seconds,
            connect=10.0
        )

    def _get_headers(self) -> Dict[str, str]:
        """Get HTTP headers with authentication."""
        headers = {
            "accept": "application/json",
            "Content-Type": "application/json"
        }

        if self.oauth_token:
            headers["Authorization"] = f"Bearer {self.oauth_token}"

        return headers

    async def _retry_request(
        self,
        method: str,
        url: str,
        **kwargs
    ) -> httpx.Response:
        """
        Execute HTTP request with exponential backoff retry logic.

        Args:
            method: HTTP method (GET, POST, etc.)
            url: Request URL
            **kwargs: Additional arguments for httpx request

        Returns:
            HTTP response

        Raises:
            httpx.HTTPError: If all retries fail
        """
        max_retries = settings.max_retry_attempts
        backoff_delays = settings.retry_backoff_seconds

        last_exception = None

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.request(method, url, **kwargs)
                    response.raise_for_status()
                    return response

            except (httpx.NetworkError, httpx.TimeoutException) as e:
                last_exception = e
                if attempt < max_retries - 1:
                    delay = backoff_delays[attempt] if attempt < len(backoff_delays) else backoff_delays[-1]
                    logger.warning(f"Network error on attempt {attempt + 1}/{max_retries}. Retrying in {delay}s: {e}")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"All retry attempts failed for {method} {url}")
                    raise

            except httpx.HTTPStatusError as e:
                # Don't retry on client errors (4xx)
                if 400 <= e.response.status_code < 500:
                    logger.error(f"Client error {e.response.status_code}: {e.response.text}")
                    raise
                # Retry on server errors (5xx)
                elif attempt < max_retries - 1:
                    delay = backoff_delays[attempt] if attempt < len(backoff_delays) else backoff_delays[-1]
                    logger.warning(f"Server error {e.response.status_code} on attempt {attempt + 1}/{max_retries}. Retrying in {delay}s")
                    await asyncio.sleep(delay)
                    last_exception = e
                else:
                    logger.error(f"Server error after all retries: {e.response.status_code}")
                    raise

        if last_exception:
            raise last_exception

    # ========================================================================
    # TEMPLATE API METHODS
    # ========================================================================

    async def get_all_templates(self) -> List[Template]:
        """
        Retrieve all available templates.

        Endpoint: GET /templates

        Returns:
            List of Template objects
        """
        try:
            url = f"{self.template_base_url}/templates"
            headers = self._get_headers()

            logger.info(f"Fetching all templates from: {url}")

            response = await self._retry_request("GET", url, headers=headers)
            data = response.json()

            # Parse response using Pydantic model
            template_response = TemplateListResponse(**data)

            logger.info(f"Retrieved {len(template_response.templates)} templates")
            return template_response.templates

        except httpx.HTTPError as e:
            logger.error(f"HTTP error fetching templates: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error fetching templates: {e}")
            return []

    async def get_template_by_id(self, template_id: str) -> Optional[Template]:
        """
        Retrieve a specific template by ID.

        Endpoint: GET /templates/{id}

        Args:
            template_id: Template ID to retrieve

        Returns:
            Template object if found, None otherwise
        """
        try:
            url = f"{self.template_base_url}/templates/{template_id}"
            headers = self._get_headers()

            logger.info(f"Fetching template {template_id} from: {url}")

            response = await self._retry_request("GET", url, headers=headers)
            data = response.json()

            # Parse response using Pydantic model
            template = Template(**data)

            logger.info(f"Retrieved template: {template.displayName}")
            return template

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.warning(f"Template not found: {template_id}")
            else:
                logger.error(f"HTTP error fetching template {template_id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching template {template_id}: {e}")
            return None

    # ========================================================================
    # PROJECT API METHODS
    # ========================================================================

    async def create_project(
        self,
        user_email: str,
        template_id: str,
        template_fields: List[TemplateFieldValue]
    ) -> Optional[str]:
        """
        Create a new project from a template.

        Endpoint: POST /projects

        This is an ASYNCHRONOUS operation. The method returns immediately
        with a project UUID. Poll get_project_status() to check completion.

        Args:
            user_email: User's company email
            template_id: Template ID to use
            template_fields: List of field name-value pairs

        Returns:
            Project UUID if successful, None otherwise
        """
        try:
            url = f"{self.project_base_url}/projects"
            headers = self._get_headers()

            # Prepare request body
            request_data = ProjectCreateRequest(
                userEmail=user_email,
                templateId=template_id,
                templateFields=template_fields
            )

            logger.info(f"Creating project from template {template_id} for {user_email}")

            response = await self._retry_request(
                "POST",
                url,
                headers=headers,
                json=request_data.dict()
            )

            # Parse response
            create_response = ProjectCreateResponse(**response.json())

            logger.info(f"Project creation initiated: {create_response.projectId}")
            return create_response.projectId

        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error creating project: {e.response.status_code} - {e.response.text}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error creating project: {e}")
            return None

    async def get_project_status(self, project_id: str) -> Optional[Project]:
        """
        Get project details and status.

        Endpoint: GET /projects/{projectId}

        Use this to poll project creation status after calling create_project().

        Args:
            project_id: Project UUID

        Returns:
            Project object if found, None otherwise
        """
        try:
            url = f"{self.project_base_url}/projects/{project_id}"
            headers = self._get_headers()

            logger.debug(f"Checking project status: {project_id}")

            response = await self._retry_request("GET", url, headers=headers)
            data = response.json()

            # Parse response
            project = Project(**data)

            logger.debug(f"Project {project_id} status: {project.projectStatus}")
            return project

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.warning(f"Project not found: {project_id}")
            else:
                logger.error(f"HTTP error fetching project {project_id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching project {project_id}: {e}")
            return None

    async def get_user_projects(self, user_email: str) -> List[Project]:
        """
        Get all projects for a specific user.

        Endpoint: GET /projects/user/{userEmail}

        Args:
            user_email: User's company email

        Returns:
            List of Project objects
        """
        try:
            url = f"{self.project_base_url}/projects/user/{user_email}"
            headers = self._get_headers()

            logger.info(f"Fetching projects for user: {user_email}")

            response = await self._retry_request("GET", url, headers=headers)
            data = response.json()

            # Parse response
            project_response = ProjectListResponse(**data)

            logger.info(f"Retrieved {len(project_response.projects)} projects for {user_email}")
            return project_response.projects

        except httpx.HTTPError as e:
            logger.error(f"HTTP error fetching user projects: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error fetching user projects: {e}")
            return []

    async def poll_project_until_complete(
        self,
        project_id: str,
        timeout_seconds: Optional[int] = None
    ) -> Optional[Project]:
        """
        Poll project status until it's completed or failed.

        Args:
            project_id: Project UUID to poll
            timeout_seconds: Max time to poll (default from settings)

        Returns:
            Final Project object if completed/failed, None if timeout
        """
        if timeout_seconds is None:
            timeout_seconds = settings.project_creation_timeout_seconds

        poll_interval = settings.project_status_poll_interval_seconds
        max_attempts = timeout_seconds // poll_interval

        logger.info(f"Polling project {project_id} (timeout: {timeout_seconds}s, interval: {poll_interval}s)")

        for attempt in range(max_attempts):
            try:
                project = await self.get_project_status(project_id)

                if not project:
                    logger.warning(f"Project {project_id} not found during polling")
                    return None

                status = project.projectStatus

                if status == "created":
                    logger.info(f"✓ Project {project_id} created successfully")
                    return project

                elif status == "failed":
                    # Get error info from stages
                    error_stage = next(
                        (stage for stage in project.projectStages if stage.info),
                        None
                    )
                    error_msg = error_stage.info if error_stage else "Unknown error"
                    logger.error(f"✗ Project {project_id} failed: {error_msg}")
                    return project

                else:
                    logger.debug(f"Project {project_id} status: {status} (attempt {attempt + 1}/{max_attempts})")

                # Wait before next poll
                if attempt < max_attempts - 1:
                    await asyncio.sleep(poll_interval)

            except Exception as e:
                logger.error(f"Error during polling attempt {attempt + 1}: {e}")
                if attempt < max_attempts - 1:
                    await asyncio.sleep(poll_interval)

        logger.warning(f"Project {project_id} polling timed out after {timeout_seconds}s")
        return None

    # ========================================================================
    # HELPER METHODS
    # ========================================================================

    async def validate_template_fields(
        self,
        template_id: str,
        field_values: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Validate user-provided field values against template requirements.

        Args:
            template_id: Template ID
            field_values: Dictionary of field name -> value

        Returns:
            Dict with validation results:
            {
                "valid": bool,
                "errors": List[str],
                "missing_required": List[str],
                "invalid_fields": List[str]
            }
        """
        result = {
            "valid": True,
            "errors": [],
            "missing_required": [],
            "invalid_fields": []
        }

        try:
            # Get template details
            template = await self.get_template_by_id(template_id)
            if not template:
                result["valid"] = False
                result["errors"].append(f"Template {template_id} not found")
                return result

            # Check required fields
            for field in template.fields:
                if field.isRequired and field.name not in field_values:
                    result["missing_required"].append(field.name)
                    result["errors"].append(f"Missing required field: {field.displayName}")

            # Validate provided fields
            for field_name, field_value in field_values.items():
                # Find field definition
                field_def = next(
                    (f for f in template.fields if f.name == field_name),
                    None
                )

                if not field_def:
                    result["invalid_fields"].append(field_name)
                    result["errors"].append(f"Unknown field: {field_name}")
                    continue

                # Validate length
                if field_def.minLength and len(field_value) < field_def.minLength:
                    result["errors"].append(
                        f"{field_def.displayName}: minimum length is {field_def.minLength}"
                    )

                if field_def.maxLength and len(field_value) > field_def.maxLength:
                    result["errors"].append(
                        f"{field_def.displayName}: maximum length is {field_def.maxLength}"
                    )

                # Validate regex pattern
                if field_def.regexPattern:
                    import re
                    if not re.match(field_def.regexPattern, field_value):
                        error_msg = field_def.validationErrorMessage or f"Invalid format for {field_def.displayName}"
                        result["errors"].append(error_msg)

            # Set overall validity
            result["valid"] = len(result["errors"]) == 0

            return result

        except Exception as e:
            logger.error(f"Error validating template fields: {e}")
            result["valid"] = False
            result["errors"].append(f"Validation error: {str(e)}")
            return result


# Global instance
devcenter_client = DevCenterAPIClient()

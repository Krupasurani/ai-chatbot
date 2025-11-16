"""
Intelligent Chatbot Service for DevCenter Project Creation.

This service orchestrates the complete chatbot flow:
- Template recommendation using Pinecone
- Conversation management
- Field collection
- Project creation via DevCenter API
- Local project storage in ChromaDB
"""

import json
from typing import Dict, Any, Optional, List
from datetime import datetime
from openai import OpenAI
from app.config import settings
from app.utils.logger import setup_logger
from app.core.pinecone_store import pinecone_store
from app.core.project_store import project_store
from app.core.conversation_memory import conversation_manager
from app.services.devcenter_client import devcenter_client
from app.models.schemas import (
    Template,
    TemplateFieldValue,
    LocalProjectMetadata,
    ChatResponse
)

logger = setup_logger(__name__)


class ChatbotService:
    """Intelligent chatbot service for project creation."""

    def __init__(self):
        """Initialize chatbot with OpenAI client."""
        self.openai_client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.llm_model

        # System prompt for the chatbot
        self.system_prompt = """You are an intelligent DevCenter AI assistant helping developers create projects from templates.

Your capabilities:
1. Recommend templates based on user requirements
2. Guide users through template selection
3. Collect required field values conversationally
4. Create projects via DevCenter API
5. Track project status and provide updates
6. Answer questions about templates and projects

Conversation flow:
1. Understand user's project requirements
2. Recommend suitable templates with explanations
3. Once a template is selected, guide field collection
4. Validate field values before project creation
5. Create the project and track status
6. Provide GitLab URLs when project is ready

Be helpful, concise, and conversational. Always validate user input against template requirements.
"""

    async def process_message(
        self,
        message: str,
        conversation_id: Optional[str] = None,
        user_email: Optional[str] = None
    ) -> ChatResponse:
        """
        Process user message and generate response.

        Args:
            message: User message
            conversation_id: Optional conversation ID for context
            user_email: Optional user email

        Returns:
            ChatResponse with assistant message and context
        """
        try:
            # Get or create conversation
            if conversation_id:
                conversation = conversation_manager.get_conversation(conversation_id)
                if not conversation:
                    conversation = conversation_manager.create_conversation(user_email)
                    logger.info(f"Conversation {conversation_id} expired, created new: {conversation.conversation_id}")
                    conversation_id = conversation.conversation_id
            else:
                conversation = conversation_manager.create_conversation(user_email)
                conversation_id = conversation.conversation_id

            # Add user message to history
            conversation_manager.add_message(conversation_id, "user", message)

            # Detect intent and extract entities
            intent_result = await self._detect_intent(message, conversation_id)
            intent = intent_result.get("intent", "general_query")

            logger.info(f"Detected intent: {intent} for conversation {conversation_id}")

            # Update conversation context
            conversation_manager.update_context(
                conversation_id,
                intent=intent
            )

            # Route to appropriate handler based on intent
            if intent == "find_template":
                response = await self._handle_template_search(message, conversation_id)

            elif intent == "select_template":
                response = await self._handle_template_selection(message, conversation_id, intent_result)

            elif intent == "provide_field_value":
                response = await self._handle_field_collection(message, conversation_id, intent_result)

            elif intent == "create_project":
                response = await self._handle_project_creation(message, conversation_id, user_email)

            elif intent == "check_project_status":
                response = await self._handle_status_check(message, conversation_id, intent_result)

            elif intent == "list_my_projects":
                response = await self._handle_list_projects(conversation_id, user_email)

            else:
                response = await self._handle_general_query(message, conversation_id)

            # Add assistant response to history
            conversation_manager.add_message(
                conversation_id,
                "assistant",
                response.message,
                metadata={"intent": intent}
            )

            return response

        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)
            return ChatResponse(
                message="I apologize, but I encountered an error processing your request. Please try again.",
                conversation_id=conversation_id or "error",
                intent="error"
            )

    async def _detect_intent(self, message: str, conversation_id: str) -> Dict[str, Any]:
        """
        Detect user intent and extract entities using LLM.

        Args:
            message: User message
            conversation_id: Conversation ID

        Returns:
            Dictionary with intent and entities
        """
        conversation = conversation_manager.get_conversation(conversation_id)

        # Build context-aware prompt
        context = ""
        if conversation and conversation.current_template_id:
            context = f"Current template ID: {conversation.current_template_id}\n"
        if conversation and conversation.collected_fields:
            context += f"Collected fields: {list(conversation.collected_fields.keys())}\n"

        intent_prompt = f"""Analyze this user message and determine their intent.

Context:
{context}

User message: "{message}"

Possible intents:
- find_template: User wants to find/discover templates
- select_template: User wants to select a specific template
- provide_field_value: User is providing a field value
- create_project: User wants to create the project now
- check_project_status: User wants to check project status
- list_my_projects: User wants to see their projects
- general_query: General question or conversation

Return ONLY a JSON object with:
{{
    "intent": "intent_name",
    "entities": {{
        "template_id": "ID if mentioned",
        "field_name": "field name if providing value",
        "field_value": "field value if providing value",
        "project_id": "project ID if checking status"
    }},
    "confidence": 0.0-1.0
}}
"""

        try:
            response = self.openai_client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": intent_prompt}],
                temperature=0.3,
                max_tokens=300
            )

            result_text = response.choices[0].message.content.strip()
            # Extract JSON from response
            if "```json" in result_text:
                result_text = result_text.split("```json")[1].split("```")[0].strip()
            elif "```" in result_text:
                result_text = result_text.split("```")[1].split("```")[0].strip()

            result = json.loads(result_text)
            return result

        except Exception as e:
            logger.error(f"Error detecting intent: {e}")
            return {"intent": "general_query", "entities": {}, "confidence": 0.5}

    async def _handle_template_search(
        self,
        message: str,
        conversation_id: str
    ) -> ChatResponse:
        """Handle template search/recommendation."""
        try:
            # Search templates using Pinecone
            templates = await pinecone_store.search_templates(
                query=message,
                top_k=3
            )

            if not templates:
                # Fallback: fetch from DevCenter API
                logger.info("Pinecone returned no results, fetching from DevCenter API")
                all_templates = await devcenter_client.get_all_templates()
                # Simple keyword matching as fallback
                message_lower = message.lower()
                templates = [
                    t for t in all_templates
                    if any(keyword in t.description.lower() or keyword in t.displayName.lower()
                           for keyword in message_lower.split())
                ][:3]

            if not templates:
                return ChatResponse(
                    message="I couldn't find any templates matching your requirements. Could you provide more details about what you're looking to build?",
                    conversation_id=conversation_id,
                    intent="find_template",
                    suggested_actions=["Describe your project requirements", "List all available templates"]
                )

            # Generate recommendation message
            recommendation = await self._generate_template_recommendations(templates)

            return ChatResponse(
                message=recommendation,
                conversation_id=conversation_id,
                intent="find_template",
                context_data={"templates": [t.dict() for t in templates]},
                suggested_actions=[f"Select template {t.id}: {t.displayName}" for t in templates]
            )

        except Exception as e:
            logger.error(f"Error handling template search: {e}")
            return ChatResponse(
                message="I encountered an error searching for templates. Please try again.",
                conversation_id=conversation_id,
                intent="find_template"
            )

    async def _generate_template_recommendations(self, templates: List[Template]) -> str:
        """Generate natural language template recommendations."""
        template_info = "\n\n".join([
            f"**{i+1}. {t.displayName}** (Template ID: {t.id})\n"
            f"   - {t.description}\n"
            f"   - Technology: {t.tech} with {t.buildTech}\n"
            f"   - Platform: {t.platformType}\n"
            f"   - Category: {t.category}"
            for i, t in enumerate(templates)
        ])

        return f"""I found {len(templates)} templates that match your requirements:

{template_info}

Which template would you like to use? You can say something like "I'll use template {templates[0].id}" or "Tell me more about template {templates[0].id}"."""

    async def _handle_template_selection(
        self,
        message: str,
        conversation_id: str,
        intent_result: Dict
    ) -> ChatResponse:
        """Handle template selection and start field collection."""
        try:
            # Extract template ID from entities or message
            template_id = intent_result.get("entities", {}).get("template_id")

            if not template_id:
                # Try to extract from message
                import re
                match = re.search(r'template\s+(\d+)', message.lower())
                if match:
                    template_id = match.group(1)

            if not template_id:
                return ChatResponse(
                    message="Which template would you like to use? Please specify the template ID.",
                    conversation_id=conversation_id,
                    intent="select_template"
                )

            # Fetch template details
            template = await devcenter_client.get_template_by_id(template_id)

            if not template:
                return ChatResponse(
                    message=f"I couldn't find template {template_id}. Please check the template ID and try again.",
                    conversation_id=conversation_id,
                    intent="select_template"
                )

            # Update conversation context
            conversation_manager.update_context(
                conversation_id,
                template_id=template_id
            )

            # Generate field collection prompt
            required_fields = [f for f in template.fields if f.isRequired]
            field_list = "\n".join([
                f"   - **{f.displayName}**: {f.description}"
                + (f" (default: {f.defaultValue})" if f.defaultValue else "")
                for f in required_fields
            ])

            message_text = f"""Great! You've selected **{template.displayName}**.

{template.description}

To create your project, I'll need the following information:

{field_list}

Let's start with the first field. {required_fields[0].inputHelperText or f"What would you like to use for {required_fields[0].displayName}?"}"""

            return ChatResponse(
                message=message_text,
                conversation_id=conversation_id,
                intent="select_template",
                context_data={"template": template.dict()},
                suggested_actions=[f"Provide {required_fields[0].displayName}"]
            )

        except Exception as e:
            logger.error(f"Error handling template selection: {e}")
            return ChatResponse(
                message="I encountered an error selecting the template. Please try again.",
                conversation_id=conversation_id,
                intent="select_template"
            )

    async def _handle_field_collection(
        self,
        message: str,
        conversation_id: str,
        intent_result: Dict
    ) -> ChatResponse:
        """Handle field value collection."""
        try:
            conversation = conversation_manager.get_conversation(conversation_id)

            if not conversation or not conversation.current_template_id:
                return ChatResponse(
                    message="Please select a template first before providing field values.",
                    conversation_id=conversation_id,
                    intent="provide_field_value"
                )

            # Get template details
            template = await devcenter_client.get_template_by_id(conversation.current_template_id)

            if not template:
                return ChatResponse(
                    message="I lost track of the template. Let's start over - which template would you like to use?",
                    conversation_id=conversation_id,
                    intent="provide_field_value"
                )

            # Determine which field we're collecting
            collected_fields = conversation.collected_fields
            required_fields = [f for f in template.fields if f.isRequired]

            # Find next uncollected field
            next_field = None
            for field in required_fields:
                if field.name not in collected_fields:
                    next_field = field
                    break

            if not next_field:
                # All fields collected
                return await self._confirm_project_creation(conversation_id, template)

            # Extract field value from message or entities
            field_value = intent_result.get("entities", {}).get("field_value", message.strip())

            # Validate field value
            validation = await self._validate_field_value(next_field, field_value)

            if not validation["valid"]:
                return ChatResponse(
                    message=f"❌ {validation['error']}\n\n{next_field.inputHelperText or ''}",
                    conversation_id=conversation_id,
                    intent="provide_field_value"
                )

            # Save field value
            conversation_manager.update_context(
                conversation_id,
                fields={next_field.name: field_value}
            )

            # Check if more fields needed
            updated_collected = conversation_manager.get_all_fields(conversation_id)
            remaining_fields = [f for f in required_fields if f.name not in updated_collected]

            if remaining_fields:
                next_field_to_collect = remaining_fields[0]
                return ChatResponse(
                    message=f"✓ Got it! {next_field.displayName} = {field_value}\n\nNext: {next_field_to_collect.inputHelperText or f'What would you like for {next_field_to_collect.displayName}?'}",
                    conversation_id=conversation_id,
                    intent="provide_field_value",
                    suggested_actions=[f"Provide {next_field_to_collect.displayName}"]
                )
            else:
                return await self._confirm_project_creation(conversation_id, template)

        except Exception as e:
            logger.error(f"Error handling field collection: {e}")
            return ChatResponse(
                message="I encountered an error collecting field values. Please try again.",
                conversation_id=conversation_id,
                intent="provide_field_value"
            )

    async def _validate_field_value(self, field, value: str) -> Dict[str, Any]:
        """Validate field value against field requirements."""
        if field.regexPattern:
            import re
            if not re.match(field.regexPattern, value):
                return {
                    "valid": False,
                    "error": field.validationErrorMessage or f"Invalid format for {field.displayName}"
                }

        if field.minLength and len(value) < field.minLength:
            return {
                "valid": False,
                "error": f"{field.displayName} must be at least {field.minLength} characters"
            }

        if field.maxLength and len(value) > field.maxLength:
            return {
                "valid": False,
                "error": f"{field.displayName} must be at most {field.maxLength} characters"
            }

        return {"valid": True}

    async def _confirm_project_creation(
        self,
        conversation_id: str,
        template: Template
    ) -> ChatResponse:
        """Confirm project creation with user."""
        collected_fields = conversation_manager.get_all_fields(conversation_id)

        field_summary = "\n".join([
            f"   - {field.displayName}: {collected_fields.get(field.name, 'N/A')}"
            for field in template.fields if field.isRequired
        ])

        message = f"""Perfect! I have all the required information:

{field_summary}

Ready to create your **{template.displayName}** project?

Type "yes" or "create project" to proceed, or you can edit any field by saying "change [field name]"."""

        return ChatResponse(
            message=message,
            conversation_id=conversation_id,
            intent="provide_field_value",
            suggested_actions=["Create project", "Edit field values"]
        )

    async def _handle_project_creation(
        self,
        message: str,
        conversation_id: str,
        user_email: Optional[str]
    ) -> ChatResponse:
        """Handle actual project creation."""
        try:
            if not user_email:
                return ChatResponse(
                    message="I need your email address to create the project. Please provide your company email.",
                    conversation_id=conversation_id,
                    intent="create_project"
                )

            conversation = conversation_manager.get_conversation(conversation_id)

            if not conversation or not conversation.current_template_id:
                return ChatResponse(
                    message="Please select a template first.",
                    conversation_id=conversation_id,
                    intent="create_project"
                )

            template = await devcenter_client.get_template_by_id(conversation.current_template_id)
            collected_fields = conversation.collected_fields

            # Prepare template field values
            field_values = [
                TemplateFieldValue(name=k, value=v)
                for k, v in collected_fields.items()
            ]

            # Create project via DevCenter API
            project_id = await devcenter_client.create_project(
                user_email=user_email,
                template_id=template.id,
                template_fields=field_values
            )

            if not project_id:
                return ChatResponse(
                    message="❌ Failed to create project. Please check your field values and try again.",
                    conversation_id=conversation_id,
                    intent="create_project"
                )

            # Save to local ChromaDB
            project_name = collected_fields.get("projectName", "Unknown Project")
            project_desc = collected_fields.get("projectDescription", "")

            local_project = LocalProjectMetadata(
                project_id=project_id,
                user_email=user_email,
                template_id=template.id,
                template_name=template.displayName,
                project_name=project_name,
                project_description=project_desc,
                project_status="received",
                creation_started_at=datetime.now()
            )

            await project_store.save_project(local_project)

            # Poll for completion in background (async)
            # For now, return immediate response
            return ChatResponse(
                message=f"""✓ Project creation started!

Project ID: {project_id}
Status: In Progress

I'm creating your **{template.displayName}** project. This usually takes 30-60 seconds.

You can check the status by asking "What's the status of project {project_id}?" or I can monitor it for you.""",
                conversation_id=conversation_id,
                intent="create_project",
                context_data={"project_id": project_id},
                suggested_actions=[f"Check status of {project_id}", "Create another project"]
            )

        except Exception as e:
            logger.error(f"Error creating project: {e}")
            return ChatResponse(
                message="❌ Failed to create project due to an error. Please try again.",
                conversation_id=conversation_id,
                intent="create_project"
            )

    async def _handle_status_check(
        self,
        message: str,
        conversation_id: str,
        intent_result: Dict
    ) -> ChatResponse:
        """Handle project status check."""
        try:
            project_id = intent_result.get("entities", {}).get("project_id")

            if not project_id:
                # Try to extract from message
                import re
                match = re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', message.lower())
                if match:
                    project_id = match.group(0)

            if not project_id:
                return ChatResponse(
                    message="Which project would you like to check? Please provide the project ID.",
                    conversation_id=conversation_id,
                    intent="check_project_status"
                )

            # Get status from DevCenter API
            project = await devcenter_client.get_project_status(project_id)

            if not project:
                return ChatResponse(
                    message=f"I couldn't find project {project_id}. Please check the project ID.",
                    conversation_id=conversation_id,
                    intent="check_project_status"
                )

            # Update local storage
            await project_store.update_project_status(project_id, project)

            # Format status message
            status_emoji = {
                "received": "⏳",
                "generated": "⚙️",
                "created": "✅",
                "failed": "❌"
            }

            status_msg = f"{status_emoji.get(project.projectStatus, '•')} **Status: {project.projectStatus.upper()}**\n\n"

            if project.projectStatus == "created" and project.gitLabProjectInfo:
                status_msg += f"""✓ Your project is ready!

**GitLab URL:** {project.gitLabProjectInfo.webUrl}
**Project Name:** {project.gitLabProjectInfo.name}
**Repository:** {project.gitLabProjectInfo.httpUrlToRepo}

You can now clone the repository and start developing!"""
            elif project.projectStatus == "failed":
                error_stage = next((s for s in project.projectStages if s.info), None)
                error_msg = error_stage.info if error_stage else "Unknown error"
                status_msg += f"❌ Project creation failed: {error_msg}"
            else:
                status_msg += f"Your project is being created. Please wait..."

            return ChatResponse(
                message=status_msg,
                conversation_id=conversation_id,
                intent="check_project_status",
                context_data={"project": project.dict()}
            )

        except Exception as e:
            logger.error(f"Error checking project status: {e}")
            return ChatResponse(
                message="I encountered an error checking the project status. Please try again.",
                conversation_id=conversation_id,
                intent="check_project_status"
            )

    async def _handle_list_projects(
        self,
        conversation_id: str,
        user_email: Optional[str]
    ) -> ChatResponse:
        """Handle listing user's projects."""
        try:
            if not user_email:
                return ChatResponse(
                    message="I need your email address to list your projects.",
                    conversation_id=conversation_id,
                    intent="list_my_projects"
                )

            # Get from local storage
            projects = await project_store.get_user_projects(user_email)

            if not projects:
                return ChatResponse(
                    message="You don't have any projects yet. Would you like to create one?",
                    conversation_id=conversation_id,
                    intent="list_my_projects",
                    suggested_actions=["Find templates to create a project"]
                )

            # Format project list
            project_list = "\n".join([
                f"{i+1}. **{p.project_name}** ({p.template_name})\n"
                f"   Status: {p.project_status.upper()}\n"
                + (f"   GitLab: {p.gitlab_web_url}\n" if p.gitlab_web_url else "")
                + f"   Created: {p.creation_started_at}"
                for i, p in enumerate(projects)
            ])

            return ChatResponse(
                message=f"You have {len(projects)} project(s):\n\n{project_list}",
                conversation_id=conversation_id,
                intent="list_my_projects",
                context_data={"projects": [p.dict() for p in projects]}
            )

        except Exception as e:
            logger.error(f"Error listing projects: {e}")
            return ChatResponse(
                message="I encountered an error listing your projects. Please try again.",
                conversation_id=conversation_id,
                intent="list_my_projects"
            )

    async def _handle_general_query(
        self,
        message: str,
        conversation_id: str
    ) -> ChatResponse:
        """Handle general queries using LLM."""
        try:
            # Get conversation history
            history = conversation_manager.format_history_for_llm(conversation_id, limit=10)

            # Build messages for LLM
            messages = [
                {"role": "system", "content": self.system_prompt}
            ] + history + [
                {"role": "user", "content": message}
            ]

            # Generate response
            response = self.openai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=500
            )

            response_text = response.choices[0].message.content

            return ChatResponse(
                message=response_text,
                conversation_id=conversation_id,
                intent="general_query"
            )

        except Exception as e:
            logger.error(f"Error handling general query: {e}")
            return ChatResponse(
                message="I'm here to help you create projects using DevCenter templates. What would you like to build?",
                conversation_id=conversation_id,
                intent="general_query"
            )


# Global instance
chatbot_service = ChatbotService()

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from uuid import uuid4


# ============================================================================
# CHAT SCHEMAS
# ============================================================================

class ChatMessage(BaseModel):
    """Schema for a chat message."""
    role: str = Field(..., description="Role of the message sender (user/assistant)")
    content: str = Field(..., description="Content of the message")
    timestamp: Optional[datetime] = Field(default_factory=datetime.now)


class ChatRequest(BaseModel):
    """Schema for chat request."""
    message: str = Field(..., description="User message", min_length=1)
    conversation_id: Optional[str] = Field(None, description="Conversation ID for context")
    user_email: Optional[str] = Field(None, description="User email for project creation")
    use_rag: bool = Field(True, description="Whether to use RAG retrieval")


class ChatResponse(BaseModel):
    """Schema for chat response."""
    message: str = Field(..., description="Assistant response")
    conversation_id: str = Field(..., description="Conversation ID")
    sources: Optional[List[dict]] = Field(None, description="Source documents used")
    intent: Optional[str] = Field(None, description="Detected intent")
    confidence: Optional[float] = Field(None, description="Confidence score")
    suggested_actions: Optional[List[str]] = Field(None, description="Suggested next actions")
    context_data: Optional[Dict[str, Any]] = Field(None, description="Context data (templates, projects, etc.)")
    timestamp: datetime = Field(default_factory=datetime.now)


class IntentRequest(BaseModel):
    """Schema for intent detection request."""
    message: str = Field(..., description="Message to analyze")


class IntentResponse(BaseModel):
    """Schema for intent detection response."""
    intent: str = Field(..., description="Detected intent")
    confidence: float = Field(..., description="Confidence score")
    entities: Optional[dict] = Field(None, description="Extracted entities")


# ============================================================================
# TEMPLATE API SCHEMAS (DevCenter API)
# ============================================================================

class ContactInfo(BaseModel):
    """Contact information for template author."""
    contactType: str = Field(..., description="Contact type: email, slack, supportUrl")
    contactValue: str = Field(..., description="Contact value (email address, URL, etc.)")


class TemplateField(BaseModel):
    """Template field schema matching DevCenter API."""
    name: str = Field(..., description="Field identifier")
    displayName: str = Field(..., description="Human-readable field name")
    description: str = Field(..., description="Field description")
    fieldType: str = Field(..., description="Input type: text, textarea, dropdown, checkbox")
    isRequired: bool = Field(..., description="Whether field is required")
    regexPattern: Optional[str] = Field(None, description="Validation regex pattern")
    inputHelperText: Optional[str] = Field(None, description="Help text for users")
    defaultValue: Optional[str] = Field(None, description="Default value")
    possibleValues: Optional[List[str]] = Field(None, description="Allowed values for dropdown")
    minLength: Optional[int] = Field(None, description="Minimum length")
    maxLength: Optional[int] = Field(None, description="Maximum length")
    validationErrorMessage: Optional[str] = Field(None, description="Error message for validation failures")
    gitLabCiCdVariableDetails: Optional[str] = Field(None, description="GitLab CI/CD variable name(s)")


class Template(BaseModel):
    """Template schema matching DevCenter Template API response."""
    id: str = Field(..., description="Unique template identifier")
    templateName: str = Field(..., description="Technical name for the template")
    displayName: str = Field(..., description="Human-readable template name")
    templateLifeCycleStage: str = Field(..., description="Lifecycle stage: publish, draft, deprecated")
    description: str = Field(..., description="Template description")
    authorName: str = Field(..., description="Template author/team name")
    authorContact: List[ContactInfo] = Field(..., description="Array of contact methods")
    starterKitRepoUrl: str = Field(..., description="GitLab repository URL for template source")
    category: str = Field(..., description="Template category: Backend, Frontend, API, Documentation")
    platformType: str = Field(..., description="Deployment platform: TKE, Conducktor, Edge")
    templateVersion: str = Field(..., description="Template version")
    packageVersion: str = Field(..., description="Package/artifact version")
    tech: str = Field(..., description="Primary technology: Java, JavaScript, Python, Perl")
    buildTech: str = Field(..., description="Build tool: Maven, Gradle, npm, webpack")
    iconUrl: Optional[str] = Field(None, description="Template icon URL")
    documentationUrl: Optional[str] = Field(None, description="Template documentation URL")
    packageGeneratorUrl: Optional[str] = Field(None, description="Package generator service URL")
    tags: List[str] = Field(default_factory=list, description="Array of tags")
    preRequisites: List[str] = Field(default_factory=list, description="Requirements to use template")
    outputComponents: List[str] = Field(default_factory=list, description="Components created by template")
    fields: List[TemplateField] = Field(default_factory=list, description="Template field definitions")


class TemplateListResponse(BaseModel):
    """Response schema for GET /templates."""
    templates: List[Template] = Field(..., description="List of all templates")


# ============================================================================
# PROJECT API SCHEMAS (DevCenter API)
# ============================================================================

class TemplateFieldValue(BaseModel):
    """Template field with user-provided value."""
    name: str = Field(..., description="Field name")
    value: str = Field(..., description="Field value")


class ProjectCreateRequest(BaseModel):
    """Request schema for POST /projects."""
    userEmail: str = Field(..., description="User's company email address")
    templateId: str = Field(..., description="Template ID from catalog")
    templateFields: List[TemplateFieldValue] = Field(..., description="Array of field name-value pairs")


class ProjectCreateResponse(BaseModel):
    """Response schema for POST /projects."""
    projectId: str = Field(..., description="Unique project UUID")


class GitLabProjectInfo(BaseModel):
    """GitLab project information."""
    projectName: str
    projectDescription: str
    creatorName: str
    subGroupPath: str
    projectUniqueKey: str
    id: str
    name: str
    nameWithNamespace: str
    path: str
    pathWithNamespace: str
    defaultBranch: str
    sshUrlToRepo: str
    httpUrlToRepo: str
    webUrl: str
    readmeUrl: str


class ProjectStage(BaseModel):
    """Project creation stage."""
    stage: str = Field(..., description="Stage name: received, generated, created")
    startTime: str = Field(..., description="Stage start time (ISO 8601)")
    endTime: str = Field(..., description="Stage end time (ISO 8601)")
    info: Optional[str] = Field(None, description="Additional info or error message")


class ApiRequestInfo(BaseModel):
    """Original API request information."""
    uri: str
    requestPayload: Dict[str, Any]


class Project(BaseModel):
    """Project schema matching DevCenter Project API response."""
    id: str = Field(..., description="Unique project UUID")
    apiVersion: str = Field(default="v1", description="API version")
    documentModelVersion: str = Field(default="v1", description="Document model version")
    templateDisplayName: Optional[str] = None
    templateTech: Optional[str] = None
    templateDocumentationUrl: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    apiRequestInfo: ApiRequestInfo
    gitLabProjectInfo: Optional[GitLabProjectInfo] = None
    projectStatus: str = Field(..., description="Current status: received, generated, created, failed")
    projectStatusUpdatedTime: str
    projectStages: List[ProjectStage] = Field(default_factory=list)
    projectDocumentUpdatedTime: str
    projectCreationStartTime: str
    projectCreationEndTime: Optional[str] = None
    retryCount: int = Field(default=0)
    pipelineDeployments: List[Dict[str, Any]] = Field(default_factory=list)


class ProjectListResponse(BaseModel):
    """Response schema for GET /projects/user/{email}."""
    projects: List[Project] = Field(..., description="List of user's projects")


# ============================================================================
# LOCAL PROJECT STORAGE SCHEMAS (ChromaDB)
# ============================================================================

class LocalProjectMetadata(BaseModel):
    """Local project metadata stored in ChromaDB."""
    project_id: str = Field(..., description="DevCenter project UUID")
    user_email: str = Field(..., description="Project creator email")
    template_id: str = Field(..., description="Template ID used")
    template_name: str = Field(..., description="Template display name")
    project_name: str = Field(..., description="GitLab project name")
    project_description: str = Field(..., description="Project description")
    project_status: str = Field(..., description="Current status")
    gitlab_web_url: Optional[str] = Field(None, description="GitLab project URL")
    gitlab_project_id: Optional[str] = Field(None, description="GitLab project ID")
    creation_started_at: datetime = Field(..., description="Project creation start time")
    creation_completed_at: Optional[datetime] = Field(None, description="Project creation completion time")
    last_updated_at: datetime = Field(default_factory=datetime.now, description="Last update time")
    custom_metadata: Optional[Dict[str, Any]] = Field(None, description="Custom user metadata")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class LocalProjectUpdate(BaseModel):
    """Schema for updating local project metadata."""
    project_description: Optional[str] = None
    custom_metadata: Optional[Dict[str, Any]] = None


class LocalProjectResponse(BaseModel):
    """Response schema for local project queries."""
    project_id: str
    user_email: str
    template_id: str
    template_name: str
    project_name: str
    project_description: str
    project_status: str
    gitlab_web_url: Optional[str] = None
    gitlab_project_id: Optional[str] = None
    creation_started_at: str
    creation_completed_at: Optional[str] = None
    last_updated_at: str
    custom_metadata: Optional[Dict[str, Any]] = None


# ============================================================================
# CONVERSATION MEMORY SCHEMAS
# ============================================================================

class ConversationMessage(BaseModel):
    """Single message in conversation history."""
    role: Literal["user", "assistant", "system"] = Field(..., description="Message role")
    content: str = Field(..., description="Message content")
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class ConversationContext(BaseModel):
    """Conversation context and state."""
    conversation_id: str = Field(default_factory=lambda: str(uuid4()))
    user_email: Optional[str] = None
    messages: List[ConversationMessage] = Field(default_factory=list)
    current_intent: Optional[str] = None
    current_template_id: Optional[str] = None
    collected_fields: Dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.now)
    last_activity_at: datetime = Field(default_factory=datetime.now)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


# ============================================================================
# HEALTH CHECK SCHEMAS
# ============================================================================

class HealthResponse(BaseModel):
    """Schema for health check response."""
    status: str
    version: str
    timestamp: datetime = Field(default_factory=datetime.now)

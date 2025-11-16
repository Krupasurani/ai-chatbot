from pydantic_settings import BaseSettings
from typing import Optional, List


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Configuration
    app_name: str = "DevCenter AI Chatbot"
    app_version: str = "1.0.0"
    backend_host: str = "localhost"
    backend_port: int = 8000

    # OpenAI Configuration
    openai_api_key: str
    llm_model: str = "gpt-4o"
    embedding_model: str = "text-embedding-3-small"
    max_tokens: int = 4096
    temperature: float = 0.7

    # Pinecone Configuration (for templates)
    pinecone_api_key: Optional[str] = None
    pinecone_environment: Optional[str] = None
    pinecone_index_name: str = "devcenter-templates"
    pinecone_dimension: int = 1536  # text-embedding-3-small dimension

    # ChromaDB Configuration (for projects and documents)
    chroma_persist_dir: str = "./chroma_db"
    chroma_projects_collection: str = "projects"
    chroma_documents_collection: str = "documents"

    # DevCenter API Configuration
    devcenter_template_api_base_url: str = "https://template-ms-prd.api-gateway.company.com/dev-toolbox/template-api/v1"
    devcenter_project_api_base_url: str = "https://project-ms-prd.api-gateway.company.com/dev-toolbox/project-api/v1"
    devcenter_oauth_token: Optional[str] = None
    devcenter_template_scope: str = "template.Read"
    devcenter_project_scope: str = "Project.Read"

    # RAG Configuration
    chunk_size: int = 800
    chunk_overlap: int = 200
    top_k_results: int = 5  # Default for general queries
    template_search_top_k: int = 3  # Top K templates for recommendations

    # Conversation Configuration
    conversation_timeout_minutes: int = 60
    max_conversation_history: int = 20

    # Project Creation Configuration
    project_status_poll_interval_seconds: int = 5
    project_creation_timeout_seconds: int = 120
    max_retry_attempts: int = 4
    retry_backoff_seconds: List[int] = [2, 4, 8, 16]

    # Authentication (Optional)
    auth_enabled: bool = False
    oauth_client_id: Optional[str] = None
    oauth_client_secret: Optional[str] = None

    # Logging
    log_level: str = "INFO"

    # CORS
    cors_origins: list = ["http://localhost:3000", "http://localhost:8000", "http://127.0.0.1:8000"]

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()

# DevCenter AI Chatbot

**Intelligent project creation assistant with RAG, LLM, and conversation memory**

An AI-powered chatbot that helps developers create projects from DevCenter templates through natural conversation. The chatbot uses Retrieval-Augmented Generation (RAG) with Pinecone vector store for template recommendations, ChromaDB for local project storage, and GPT-4 for intelligent conversation flow.

---

## 🌟 Features

### Core Capabilities
- **🔍 Smart Template Search**: Semantic search across templates using Pinecone
- **💬 Conversational Interface**: Natural language interaction with context memory
- **📋 Guided Field Collection**: Step-by-step gathering of required project fields
- **🚀 Automatic Project Creation**: Integration with DevCenter APIs for project creation
- **📊 Project Tracking**: Real-time status monitoring and GitLab URL delivery
- **💾 Local Storage**: ChromaDB storage for project metadata with edit capabilities

### Technical Features
- **Pinecone Vector Store**: Fast semantic search for template recommendations
- **ChromaDB**: Local storage for project metadata with unique IDs
- **Conversation Memory**: Multi-turn conversations with context tracking
- **Field Validation**: Regex pattern validation before project creation
- **Async Project Creation**: Non-blocking project creation with status polling
- **Retry Logic**: Exponential backoff for network failures
- **RESTful APIs**: Complete CRUD operations for project management

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      User Interface                              │
│                   (Chat / API Client)                           │
└─────────────────────┬───────────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                   FastAPI Backend                               │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐            │
│  │ Chat Routes │  │ Project API │  │ Health API  │            │
│  └──────┬──────┘  └──────┬──────┘  └─────────────┘            │
│         │                 │                                      │
│         ▼                 ▼                                      │
│  ┌─────────────────────────────────────────────┐               │
│  │        Chatbot Service (Orchestrator)       │               │
│  └──────┬──────────────────┬──────────────┬────┘               │
│         │                  │              │                     │
└─────────┼──────────────────┼──────────────┼─────────────────────┘
          │                  │              │
          ▼                  ▼              ▼
┌─────────────────┐  ┌──────────────┐  ┌──────────────┐
│ Pinecone Store  │  │ ChromaDB     │  │ DevCenter    │
│ (Templates)     │  │ (Projects)   │  │ API Client   │
│                 │  │              │  │              │
│ - Embeddings    │  │ - Metadata   │  │ - Templates  │
│ - Search        │  │ - CRUD       │  │ - Projects   │
└─────────────────┘  └──────────────┘  └──────┬───────┘
                                               │
                                               ▼
                                    ┌──────────────────┐
                                    │ DevCenter APIs   │
                                    │ - Template API   │
                                    │ - Project API    │
                                    └──────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- OpenAI API key
- Pinecone account (free tier available)
- DevCenter OAuth token
- Git

### Installation

1. **Clone the repository**
```bash
git clone <repository-url>
cd ai-chatbot
```

2. **Set up Python environment**
```bash
cd research/internal-chatbot/backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

3. **Configure environment variables**
```bash
cp .env.example .env
# Edit .env with your actual values
```

Required configuration:
- `OPENAI_API_KEY`: Your OpenAI API key
- `PINECONE_API_KEY`: Your Pinecone API key
- `DEVCENTER_OAUTH_TOKEN`: DevCenter OAuth token

4. **Initialize Pinecone with templates**
```bash
# Run from the project root
cd research/internal-chatbot
python scripts/ingest_templates_to_pinecone.py
```

5. **Start the backend server**
```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

6. **Test the API**
```bash
# Open browser to view API docs
open http://localhost:8000/docs
```

---

## 📖 Usage

### Chat API

**Endpoint:** `POST /api/chat`

**Request:**
```json
{
  "message": "I want to create a Java SpringBoot application",
  "conversation_id": "optional-conversation-id",
  "user_email": "user@company.com"
}
```

**Response:**
```json
{
  "message": "I found 3 templates that match your requirements...",
  "conversation_id": "uuid",
  "intent": "find_template",
  "suggested_actions": ["Select template 22", "Tell me more about template 212"],
  "context_data": {
    "templates": [...]
  }
}
```

### Conversation Flow Example

```
User: "I want to create a Java SpringBoot application"
Bot:  "I found 3 templates matching your requirements:
       1. SpringBoot Maven Helm TKE
       2. GraphQL Springboot DGS TKE
       3. SpringBoot Maven Conducktor
       Which template would you like to use?"

User: "I'll use template 22"
Bot:  "Great! You've selected SpringBoot Maven Helm TKE.
       To create your project, I'll need the following:
       - Project Name: lowercase with hyphens
       - Project Description: 20-500 characters
       - GitLab SubGroup Path: must start with org/
       ...
       Let's start - What would you like to name your project?"

User: "my-awesome-api"
Bot:  "✓ Got it! projectName = my-awesome-api
       Next: What's the project description?"

User: "A REST API for managing customer data"
Bot:  "✓ Got it! projectDescription = A REST API for managing customer data
       Next: What's your GitLab SubGroup Path?"

[... continues collecting fields ...]

Bot:  "Perfect! I have all the information:
       - Project Name: my-awesome-api
       - Description: A REST API for managing customer data
       - Template: SpringBoot Maven Helm TKE
       Ready to create? Type 'yes' to proceed."

User: "yes"
Bot:  "✓ Project creation started!
       Project ID: b93c42da-a0db-4b8b-b1b6-82afac31e731
       Status: In Progress
       I'm creating your project. This usually takes 30-60 seconds."

User: "Check status of project b93c42da-a0db-4b8b-b1b6-82afac31e731"
Bot:  "✅ Your project is ready!
       GitLab URL: https://gitlab.com/org/my-awesome-api
       You can now clone the repository and start developing!"
```

---

## 🔧 API Reference

### Chat Endpoints

#### POST /api/chat
Process a chat message with conversation memory

**Request Body:**
- `message` (string, required): User message
- `conversation_id` (string, optional): Conversation ID for context
- `user_email` (string, optional): User email for project creation

**Response:**
- `message` (string): Assistant response
- `conversation_id` (string): Conversation ID
- `intent` (string): Detected intent
- `suggested_actions` (array): Next step suggestions
- `context_data` (object): Additional context data

### Project Management Endpoints

#### GET /api/projects/user/{email}
Get all projects for a specific user

**Response:** Array of project objects with metadata

#### GET /api/projects/{project_id}
Get specific project details

**Response:** Project object with full metadata

#### PATCH /api/projects/{project_id}
Update project metadata

**Request Body:**
```json
{
  "project_description": "Updated description",
  "custom_metadata": {
    "key": "value"
  }
}
```

#### DELETE /api/projects/{project_id}
Delete a project from local storage

#### GET /api/projects/search?query={query}
Search projects using semantic similarity

---

## 📁 Project Structure

```
ai-chatbot/
├── research/
│   └── internal-chatbot/
│       ├── backend/
│       │   ├── app/
│       │   │   ├── api/
│       │   │   │   └── routes/
│       │   │   │       ├── chat.py          # Chat endpoints
│       │   │   │       ├── projects.py      # Project CRUD APIs
│       │   │   │       └── health.py        # Health check
│       │   │   ├── core/
│       │   │   │   ├── conversation_memory.py   # Conversation state
│       │   │   │   ├── pinecone_store.py        # Template vector store
│       │   │   │   ├── project_store.py         # Local project storage
│       │   │   │   ├── rag.py                   # RAG system
│       │   │   │   └── llm.py                   # LLM service
│       │   │   ├── services/
│       │   │   │   ├── chatbot_service.py       # Main chatbot logic
│       │   │   │   └── devcenter_client.py      # DevCenter API client
│       │   │   ├── models/
│       │   │   │   └── schemas.py               # Pydantic models
│       │   │   ├── config.py                    # Configuration
│       │   │   └── main.py                      # FastAPI app
│       │   ├── requirements.txt
│       │   └── .env.example
│       ├── scripts/
│       │   └── ingest_templates_to_pinecone.py
│       └── README.md
└── README.md  # This file
```

---

## 🎯 Intent Recognition

The chatbot recognizes the following intents:

- **find_template**: User wants to discover templates
- **select_template**: User selects a specific template
- **provide_field_value**: User provides field value
- **create_project**: User confirms project creation
- **check_project_status**: User checks project status
- **list_my_projects**: User wants to see their projects
- **general_query**: General questions

---

## 💾 Data Storage

### Pinecone (Templates)
- **Purpose**: Fast semantic search for template recommendations
- **Data**: Template metadata, descriptions, fields, tech stack
- **Namespace**: `templates`
- **Embedding**: OpenAI text-embedding-3-small (1536 dimensions)

### ChromaDB (Projects)
- **Purpose**: Local storage of created projects with metadata
- **Collection**: `projects`
- **Data Structure**:
  ```json
  {
    "project_id": "uuid",
    "user_email": "user@company.com",
    "template_id": "22",
    "template_name": "SpringBoot Maven Helm TKE",
    "project_name": "my-project",
    "project_status": "created",
    "gitlab_web_url": "https://gitlab.com/...",
    "custom_metadata": {}
  }
  ```

---

## 🔐 Security

- Environment variables for sensitive data
- No secrets in version control
- OAuth token for DevCenter API access
- Local ChromaDB for proprietary project data
- CORS configuration for API access control

---

## 🐛 Troubleshooting

### Templates not found in Pinecone
```bash
# Re-run the ingestion script
python scripts/ingest_templates_to_pinecone.py --force
```

### DevCenter API authentication error
- Verify `DEVCENTER_OAUTH_TOKEN` is valid and not expired
- Check token scopes include `template.Read` and `Project.Read`

### Project creation timeout
- Default timeout is 120 seconds
- Adjust `PROJECT_CREATION_TIMEOUT_SECONDS` in .env
- Check DevCenter API status

### Conversation lost
- Conversations expire after 60 minutes (configurable)
- Use the same `conversation_id` to maintain context

---

## 📊 Monitoring

### Index Statistics
```bash
curl http://localhost:8000/api/projects/stats
```

Response:
```json
{
  "total_projects": 42,
  "collection_name": "projects",
  "persist_directory": "./chroma_db"
}
```

### Logs
- Location: Console output (configurable)
- Level: INFO (set `LOG_LEVEL` in .env)
- Format: JSON structured logging

---

## 🚀 Deployment

### Production Checklist

- [ ] Set strong `OPENAI_API_KEY`
- [ ] Configure production Pinecone environment
- [ ] Set up persistent ChromaDB storage volume
- [ ] Configure production CORS origins
- [ ] Enable authentication (`AUTH_ENABLED=true`)
- [ ] Set up monitoring and alerting
- [ ] Configure log aggregation
- [ ] Set up backup for ChromaDB
- [ ] Review timeout settings
- [ ] Test error handling and retries

### Docker Deployment (Future)

```dockerfile
# Dockerfile example (to be implemented)
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Write tests
5. Submit a pull request

---

## 📝 API Schema Documentation

All APIs follow the exact DevCenter API schemas:

### Template Schema
```typescript
{
  id: string
  templateName: string
  displayName: string
  description: string
  category: "Backend" | "Frontend" | "API" | "Documentation"
  tech: string
  buildTech: string
  platformType: "TKE" | "Conducktor" | "Edge"
  fields: TemplateField[]
  // ... see full schema in documentation
}
```

### Project Schema
```typescript
{
  id: string  // UUID
  projectStatus: "received" | "generated" | "created" | "failed"
  gitLabProjectInfo: {
    webUrl: string
    projectName: string
    httpUrlToRepo: string
    // ...
  }
  // ... see full schema in documentation
}
```

---

## 🎓 Examples

### Example 1: Find Java templates
```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me Java SpringBoot templates",
    "user_email": "developer@company.com"
  }'
```

### Example 2: Check project status
```bash
curl -X GET http://localhost:8000/api/projects/b93c42da-a0db-4b8b-b1b6-82afac31e731
```

### Example 3: Update project metadata
```bash
curl -X PATCH http://localhost:8000/api/projects/b93c42da-a0db-4b8b-b1b6-82afac31e731 \
  -H "Content-Type: application/json" \
  -d '{
    "project_description": "Updated description",
    "custom_metadata": {"environment": "production"}
  }'
```

---

## 📄 License

Internal use only

---

## 👥 Support

For issues and questions:
- Create an issue in the repository
- Contact the DevToolbox team
- Check the API documentation at `/docs`

---

## 🗺️ Roadmap

- [ ] Frontend React UI
- [ ] Multi-user authentication
- [ ] Project templates customization
- [ ] Advanced analytics dashboard
- [ ] Slack integration
- [ ] Email notifications
- [ ] Project export/import
- [ ] Template versioning

---

**Built with ❤️ by the DevCenter Team**

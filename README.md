# AI Multi-Agent Code Review System

A sophisticated multi-agent AI system for automated code review using **Microsoft Semantic Kernel** and **FastAPI**. This system analyzes GitHub repositories, monitors pull requests automatically, and provides comprehensive code reviews with email notifications.

## 🎯 Key Features

- **Multi-Agent Architecture**: Specialized AI agents for different aspects of code review
- **Automatic PR Monitoring**: Monitors repositories every 5 minutes for new pull requests
- **Comprehensive Analysis**: Security, performance, code quality, and documentation reviews
- **Email Notifications**: Automated notifications via Microsoft Graph API
- **Local Storage**: Simple JSON-based storage (no database required)
- **Azure OpenAI Integration**: Uses your existing Azure OpenAI models
- **RESTful API**: FastAPI endpoints for easy integration

## 🏗️ System Architecture

### Multi-Agent System
- **Orchestrator Agent**: Coordinates workflows between specialized agents
- **Repository Analyzer**: Initial repository analysis and baseline creation
- **Code Reviewer**: Security, performance, and quality analysis
- **PR Reviewer**: Pull request specific analysis and change detection
- **Documentation Agent**: Generates documentation based on user preferences
- **Notification Agent**: Sends formatted email notifications

### Workflow Patterns
1. **New Repository Analysis**: Repository Analyzer → Code Reviewer → Documentation Agent → Notification Agent
2. **PR Review**: PR Reviewer → Code Reviewer (if needed) → Notification Agent
3. **Manual Review**: Code Reviewer → Documentation Agent (optional) → Notification Agent

## Setup Instructions

### Prerequisites
1. **GitHub Personal Access Token (PAT)**
   - Go to GitHub Settings → Developer Settings → Personal Access Tokens
   - Generate token with `repo`, `pull_requests`, and `metadata` scopes

2. **Microsoft Graph API Setup**
   - Create Azure App Registration
   - Grant `Mail.Send` permissions
   - Note: Tenant ID, Client ID, Client Secret

3. **Database**
   - PostgreSQL 12+ installed
   - Create database: `code_review_db`

4. **Redis** (for background tasks)
   - Install and run Redis server

### Installation

1. **Clone and Setup Environment**
   ```bash
   cd c:\Users\Admin\iNextlabs_CapstoneProject
   python -m venv venv
   venv\Scripts\activate  # Windows
   pip install -r requirements.txt
   ```

   **⚠️ IMPORTANT**: The `--pre` flag is required for agent-framework-azure-ai!

2. **Configure Environment**
   ```bash
   copy .env.example .env
   # Edit .env with your actual values
   ```

3. **Database Setup**
   ```bash
   # Create database tables
   alembic upgrade head
   ```

4. **Start Services**
   ```bash
   # Terminal 1: Redis
   redis-server
   
   # Terminal 2: Celery Worker (background tasks)
   celery -A src.background.celery_app worker --loglevel=info
   
   # Terminal 3: FastAPI Server
   uvicorn src.api.main:app --reload --port 8000
   ```

## Usage

### 1. Register Repository for Monitoring
```bash
curl -X POST "http://localhost:8000/api/repositories" \
  -H "Content-Type: application/json" \
  -d '{
    "github_url": "https://github.com/username/repo",
    "notification_email": "user@company.com",
    "document_preferences": {
      "generate_readme": true,
      "include_api_docs": true,
      "code_style": "google"
    }
  }'
```

### 2. Get Repository Analysis
```bash
curl -X GET "http://localhost:8000/api/repositories/{repo_id}/analysis"
```

### 3. Get PR Reviews
```bash
curl -X GET "http://localhost:8000/api/repositories/{repo_id}/pr-reviews"
```

### 4. Monitor Status
```bash
curl -X GET "http://localhost:8000/api/monitoring/status"
```

## API Endpoints

### Repository Management
- `POST /api/repositories` - Register new repository for monitoring
- `GET /api/repositories` - List all monitored repositories
- `GET /api/repositories/{id}` - Get repository details
- `DELETE /api/repositories/{id}` - Stop monitoring repository

### Analysis & Reviews
- `GET /api/repositories/{id}/analysis` - Get initial analysis
- `GET /api/repositories/{id}/pr-reviews` - Get PR review history
- `GET /api/repositories/{id}/prs/{pr_number}/review` - Get specific PR review

### Monitoring & Notifications
- `GET /api/monitoring/status` - Get monitoring service status
- `POST /api/monitoring/trigger/{repo_id}` - Manually trigger PR check
- `GET /api/notifications/history` - Get notification history

## Workflow Diagram

```
User Input (GitHub Repo URL)
           ↓
    [Repository Analyzer Agent] ← → [Orchestrator Agent]
           ↓                             ↓
    [Code Review Agent]              [PR Monitor Agent]
           ↓                             ↓
    [Documentation Agent]         [Background Service]
           ↓                      (Every 5 minutes)
    [Notification Agent]               ↓
           ↓                   [PR Review Agent]
    Email Notification               ↓
                              [Code Analysis]
                                   ↓
                              [Email Alert]
```

## Configuration Details

### GitHub Models (Free Tier)
- **Primary**: `openai/gpt-4.1-mini` (complex analysis)
- **Secondary**: `openai/gpt-4.1-nano` (quick operations)
- **Endpoint**: `https://models.github.ai/inference/`
- **Authentication**: GitHub PAT

### Agent Specializations
- **Repository Analyzer**: Structure, dependencies, patterns
- **Code Review**: Security, performance, best practices, bugs
- **PR Review**: Incremental analysis, diff-based review
- **Documentation**: README, API docs, inline comments
- **Monitoring**: GitHub API polling, PR detection
- **Notification**: Email formatting, Graph API integration

### Background Monitoring
- **Frequency**: Every 5 minutes
- **Detection**: New PRs, updated PRs, status changes
- **Filtering**: Skip draft PRs automatically
- **Rate Limits**: Implemented with exponential backoff

## Development

### Running Tests
```bash
pytest tests/ -v
```

### Code Formatting
```bash
black src/
flake8 src/
```

### Database Migrations
```bash
alembic revision --autogenerate -m "description"
alembic upgrade head
```

## Troubleshooting

### Common Issues
1. **Agent Framework Installation**: Ensure `--pre` flag is used
2. **GitHub Rate Limits**: Check API rate limit status
3. **Email Not Sending**: Verify Graph API permissions
4. **Background Tasks**: Ensure Redis and Celery are running

### Logs
- **Application**: Check FastAPI logs
- **Background Tasks**: Check Celery worker logs
- **Database**: Check PostgreSQL logs

## License
MIT License - see LICENSE file for details.
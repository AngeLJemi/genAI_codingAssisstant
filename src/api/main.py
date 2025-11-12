"""FastAPI application for AI Code Review System."""

from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl
from typing import Optional, Dict, List, Any
import logging
from datetime import datetime
import os
import json

from ..services.github_client import GitHubClient
from ..services.pr_monitor import PRMonitor
from ..agents.orchestrator import OrchestratorAgent
from ..core.config import get_settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Code Review System",
    description="Multi-agent AI system for automated code review and documentation",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for frontend - serve CSS/JS files directly at root for proper loading
frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend")
if os.path.exists(frontend_path):
    # Mount static files to serve CSS, JS, and other assets
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")

# Serve individual frontend files at root level for proper HTML linking
@app.get("/styles.css")
async def get_styles():
    """Serve the CSS file."""
    css_file = os.path.join(frontend_path, "styles.css")
    if os.path.exists(css_file):
        return FileResponse(css_file, media_type="text/css")
    else:
        raise HTTPException(status_code=404, detail="CSS file not found")

@app.get("/app.js")  
async def get_app_js():
    """Serve the JavaScript file."""
    js_file = os.path.join(frontend_path, "app.js")
    if os.path.exists(js_file):
        return FileResponse(js_file, media_type="application/javascript")
    else:
        raise HTTPException(status_code=404, detail="JS file not found")

@app.get("/favicon.ico")
async def get_favicon():
    """Serve favicon or return 404."""
    favicon_file = os.path.join(frontend_path, "favicon.ico")
    if os.path.exists(favicon_file):
        return FileResponse(favicon_file, media_type="image/x-icon")
    else:
        raise HTTPException(status_code=404, detail="Favicon not found")

# Global instances
settings = get_settings()
github_client = GitHubClient()
orchestrator = OrchestratorAgent()
pr_monitor = PRMonitor()


# Pydantic models for API requests/responses
class RepositoryRequest(BaseModel):
    """Request model for repository submission."""
    repo_url: HttpUrl
    recipient_email: str
    user_preferences: Optional[Dict[str, Any]] = None
    notify_on_completion: bool = True


class PRMonitorRequest(BaseModel):
    """Request model for PR monitoring setup."""
    repo_url: HttpUrl
    recipient_email: str
    monitor_enabled: bool = True
    notification_preferences: Optional[Dict[str, Any]] = None


class LocalFileRequest(BaseModel):
    """Request model for local file analysis."""
    file_path: str
    recipient_email: str
    user_preferences: Optional[Dict[str, Any]] = None
    notify_on_completion: bool = True


class ManualReviewRequest(BaseModel):
    """Request model for manual code review."""
    repo_url: HttpUrl
    recipient_email: str
    review_type: str = "full"  # "full", "security", "performance", "documentation"
    specific_files: Optional[List[str]] = None


class APIResponse(BaseModel):
    """Standard API response model."""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    timestamp: datetime


# Dependency to get settings
def get_app_settings():
    return settings


@app.get("/")
async def serve_frontend():
    """Serve the frontend application."""
    frontend_file = os.path.join(frontend_path, "index.html")
    if os.path.exists(frontend_file):
        return FileResponse(frontend_file)
    else:
        # Fallback to API information
        return {
            "message": "AI Code Review System API",
            "version": "1.0.0",
            "frontend": "Not found - please check frontend directory",
            "api_endpoints": [
                "/api/submit-repository",
                "/api/analyze-file",
                "/api/monitor-repository", 
                "/api/manual-review",
                "/api/repositories",
                "/api/pr-status",
                "/api/health"
            ]
        }


@app.get("/api", response_model=APIResponse)
async def api_root():
    """API root endpoint with information."""
    return APIResponse(
        success=True,
        message="AI Code Review System API",
        data={
            "version": "1.0.0",
            "endpoints": [
                "/api/submit-repository",
                "/api/analyze-file",
                "/api/monitor-repository", 
                "/api/manual-review",
                "/api/repositories",
                "/api/pr-status",
                "/api/health"
            ]
        },
        timestamp=datetime.now()
    )


@app.post("/api/submit-repository", response_model=APIResponse)
async def submit_repository(
    request: RepositoryRequest,
    background_tasks: BackgroundTasks,
    settings: Any = Depends(get_app_settings)
):
    """
    Submit a repository for initial analysis.
    
    This endpoint:
    1. Validates the GitHub repository URL
    2. Starts repository analysis workflow
    3. Generates baseline analysis and documentation
    4. Sends notification email when complete
    """
    try:
        # Validate repository URL and access
        repo_info = await github_client.validate_repository(str(request.repo_url))
        
        if not repo_info:
            raise HTTPException(
                status_code=400, 
                detail="Invalid repository URL or insufficient permissions"
            )
        
        # Create workflow data
        workflow_data = {
            "workflow_type": "repository_analysis",
            "repository_info": repo_info,
            "recipient_email": request.recipient_email,
            "user_preferences": request.user_preferences or {},
            "notify_on_completion": request.notify_on_completion,
            "request_timestamp": datetime.now().isoformat()
        }
        
        # Start background analysis workflow
        background_tasks.add_task(
            run_repository_analysis_workflow,
            workflow_data
        )
        
        # Save repository to local storage
        await save_repository_record(repo_info, request.recipient_email)
        
        return APIResponse(
            success=True,
            message=f"Repository analysis started for {repo_info['name']}",
            data={
                "repository": repo_info,
                "workflow_id": f"repo_analysis_{repo_info['id']}_{int(datetime.now().timestamp())}"
            },
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Error submitting repository: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/analyze-file", response_model=APIResponse)
async def analyze_local_file(
    request: LocalFileRequest,
    background_tasks: BackgroundTasks,
    settings: Any = Depends(get_app_settings)
):
    """
    Analyze a local file for code quality and issues.
    
    This endpoint:
    1. Validates the local file path exists
    2. Starts local file analysis workflow
    3. Performs line-by-line code analysis 
    4. Sends notification email when complete
    """
    try:
        import os
        from pathlib import Path
        
        # Validate file path exists
        file_path = Path(request.file_path)
        if not file_path.exists() or not file_path.is_file():
            raise HTTPException(
                status_code=400, 
                detail=f"File path does not exist or is not a file: {request.file_path}"
            )
        
        # Create workflow data for local file analysis
        workflow_data = {
            "workflow_type": "local_file_analysis",
            "local_file_path": str(file_path.absolute()),
            "file_name": file_path.name,
            "recipient_email": request.recipient_email,
            "user_preferences": request.user_preferences or {},
            "notify_on_completion": request.notify_on_completion,
            "request_timestamp": datetime.now().isoformat()
        }
        
        # Start background analysis workflow
        background_tasks.add_task(
            run_local_file_analysis_workflow,
            workflow_data
        )
        
        return APIResponse(
            success=True,
            message=f"Local file analysis started for '{file_path.name}'",
            data={
                "file_path": str(file_path.absolute()),
                "file_name": file_path.name,
                "workflow_id": f"file_analysis_{file_path.stem}_{int(datetime.now().timestamp())}"
            },
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Error analyzing local folder: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/monitor-repository", response_model=APIResponse)
async def setup_pr_monitoring(
    request: PRMonitorRequest,
    settings: Any = Depends(get_app_settings)
):
    """
    Set up automated PR monitoring for a repository.
    
    This endpoint configures the system to automatically monitor
    pull requests and perform reviews when new PRs are created.
    """
    try:
        # Validate repository
        repo_info = await github_client.validate_repository(str(request.repo_url))
        
        if not repo_info:
            raise HTTPException(
                status_code=400,
                detail="Invalid repository URL or insufficient permissions"
            )
        
        # Configure PR monitoring
        monitoring_config = {
            "repository": repo_info,
            "recipient_email": request.recipient_email,
            "enabled": request.monitor_enabled,
            "notification_preferences": request.notification_preferences or {},
            "created_at": datetime.now().isoformat(),
            "last_check": None
        }
        
        # Save monitoring configuration
        await save_monitoring_config(monitoring_config)
        
        # Add to PR monitor if enabled
        if request.monitor_enabled:
            pr_monitor.add_repository(repo_info, request.recipient_email)
        
        return APIResponse(
            success=True,
            message=f"PR monitoring configured for {repo_info['name']}",
            data={
                "repository": repo_info,
                "monitoring_enabled": request.monitor_enabled,
                "check_interval": "5 minutes"
            },
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Error setting up PR monitoring: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/manual-review", response_model=APIResponse)
async def request_manual_review(
    request: ManualReviewRequest,
    background_tasks: BackgroundTasks,
    settings: Any = Depends(get_app_settings)
):
    """
    Request a manual code review for a repository.
    
    This endpoint allows users to request specific types of reviews
    or reviews for specific files within a repository.
    """
    try:
        # Validate repository
        repo_info = await github_client.validate_repository(str(request.repo_url))
        
        if not repo_info:
            raise HTTPException(
                status_code=400,
                detail="Invalid repository URL or insufficient permissions"
            )
        
        # Create manual review workflow data
        workflow_data = {
            "workflow_type": "manual_review",
            "repository_info": repo_info,
            "recipient_email": request.recipient_email,
            "review_type": request.review_type,
            "specific_files": request.specific_files,
            "request_timestamp": datetime.now().isoformat()
        }
        
        # Start background review workflow
        background_tasks.add_task(
            run_manual_review_workflow,
            workflow_data
        )
        
        return APIResponse(
            success=True,
            message=f"Manual {request.review_type} review started for {repo_info['name']}",
            data={
                "repository": repo_info,
                "review_type": request.review_type,
                "specific_files": request.specific_files
            },
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Error requesting manual review: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/repositories", response_model=APIResponse)
async def list_repositories(
    settings: Any = Depends(get_app_settings)
):
    """
    List all repositories that have been analyzed or are being monitored.
    """
    try:
        repositories = await load_repositories()
        
        return APIResponse(
            success=True,
            message=f"Found {len(repositories)} repositories",
            data={
                "repositories": repositories,
                "total_count": len(repositories)
            },
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Error listing repositories: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/pr-status/{repo_id}", response_model=APIResponse)
async def get_pr_status(
    repo_id: str,
    settings: Any = Depends(get_app_settings)
):
    """
    Get PR monitoring status and recent activity for a repository.
    """
    try:
        # Load monitoring logs for the repository
        logs = await load_monitoring_logs(repo_id)
        
        # Get current monitoring status
        monitoring_config = await load_monitoring_config(repo_id)
        
        return APIResponse(
            success=True,
            message=f"PR status for repository {repo_id}",
            data={
                "monitoring_config": monitoring_config,
                "recent_activity": logs[-10:] if logs else [],  # Last 10 entries
                "total_checks": len(logs) if logs else 0
            },
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Error getting PR status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/health", response_model=APIResponse)
async def health_check():
    """
    Health check endpoint to verify system status.
    """
    try:
        # Check if data directories exist
        data_dir = settings.data_directory
        
        health_status = {
            "data_directory": os.path.exists(data_dir),
            "github_client": await github_client.test_connection(),
            "orchestrator": True,  # Basic check
            "pr_monitor": pr_monitor.is_running(),
        }
        
        all_healthy = all(health_status.values())
        
        return APIResponse(
            success=all_healthy,
            message="System healthy" if all_healthy else "System has issues",
            data={
                "status": health_status,
                "uptime": datetime.now().isoformat()
            },
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Health check error: {str(e)}")
        return APIResponse(
            success=False,
            message=f"Health check failed: {str(e)}",
            timestamp=datetime.now()
        )


# Background workflow functions
async def run_repository_analysis_workflow(workflow_data: Dict[str, Any]):
    """Background task to run repository analysis workflow."""
    try:
        logger.info(f"Starting repository analysis workflow for {workflow_data['repository_info']['name']}")
        
        # Run orchestrator workflow for repository analysis
        result = await orchestrator.run_repository_analysis_workflow(
            repository_url=workflow_data['repository_info']['url'],
            recipient_email=workflow_data['recipient_email'],
            user_preferences=workflow_data.get('user_preferences', {}),
            notify_on_completion=workflow_data.get('notify_on_completion', True)
        )
        
        logger.info(f"Repository analysis workflow completed: {result.success}")
        
    except Exception as e:
        logger.error(f"Repository analysis workflow error: {str(e)}")


async def run_local_file_analysis_workflow(workflow_data: Dict[str, Any]):
    """Background task to run local file analysis workflow."""
    try:
        logger.info(f"Starting local file analysis workflow for {workflow_data['file_name']}")
        
        # Run orchestrator workflow for local file analysis
        result = await orchestrator.run_local_file_analysis_workflow(
            local_file_path=workflow_data['local_file_path'],
            recipient_email=workflow_data['recipient_email'],
            user_preferences=workflow_data.get('user_preferences', {}),
            notify_on_completion=workflow_data.get('notify_on_completion', True)
        )
        
        logger.info(f"Local file analysis workflow completed: {result.success}")
        
    except Exception as e:
        logger.error(f"Local file analysis workflow error: {str(e)}")


async def run_manual_review_workflow(workflow_data: Dict[str, Any]):
    """Background task to run manual review workflow."""
    try:
        logger.info(f"Starting manual review workflow for {workflow_data['repository_info']['name']}")
        
        # Run orchestrator workflow for manual review
        result = await orchestrator.run_manual_review_workflow(
            repository_url=workflow_data['repository_info']['url'],
            recipient_email=workflow_data['recipient_email'],
            review_type=workflow_data['review_type'],
            specific_files=workflow_data.get('specific_files')
        )
        
        logger.info(f"Manual review workflow completed: {result.success}")
        
    except Exception as e:
        logger.error(f"Manual review workflow error: {str(e)}")


# Data persistence functions
async def save_repository_record(repo_info: Dict, recipient_email: str):
    """Save repository record to local storage."""
    try:
        repositories_file = os.path.join(settings.data_directory, "repositories.json")
        
        # Load existing repositories
        repositories = []
        if os.path.exists(repositories_file):
            with open(repositories_file, 'r') as f:
                repositories = json.load(f)
        
        # Add new repository
        repo_record = {
            **repo_info,
            "recipient_email": recipient_email,
            "added_at": datetime.now().isoformat(),
            "last_analysis": None
        }
        
        # Check if repository already exists
        existing = next((r for r in repositories if r.get('id') == repo_info.get('id')), None)
        if existing:
            existing.update(repo_record)
        else:
            repositories.append(repo_record)
        
        # Save back to file
        os.makedirs(os.path.dirname(repositories_file), exist_ok=True)
        with open(repositories_file, 'w') as f:
            json.dump(repositories, f, indent=2)
            
    except Exception as e:
        logger.error(f"Error saving repository record: {str(e)}")


async def save_monitoring_config(config: Dict[str, Any]):
    """Save PR monitoring configuration."""
    try:
        monitoring_file = os.path.join(settings.data_directory, "monitoring.json")
        
        # Load existing configurations
        configs = []
        if os.path.exists(monitoring_file):
            with open(monitoring_file, 'r') as f:
                configs = json.load(f)
        
        # Add or update configuration
        repo_id = config['repository']['id']
        existing = next((c for c in configs if c['repository']['id'] == repo_id), None)
        if existing:
            existing.update(config)
        else:
            configs.append(config)
        
        # Save back to file
        os.makedirs(os.path.dirname(monitoring_file), exist_ok=True)
        with open(monitoring_file, 'w') as f:
            json.dump(configs, f, indent=2)
            
    except Exception as e:
        logger.error(f"Error saving monitoring config: {str(e)}")


async def load_repositories() -> List[Dict]:
    """Load all repository records."""
    try:
        repositories_file = os.path.join(settings.data_directory, "repositories.json")
        
        if os.path.exists(repositories_file):
            with open(repositories_file, 'r') as f:
                return json.load(f)
        return []
        
    except Exception as e:
        logger.error(f"Error loading repositories: {str(e)}")
        return []


async def load_monitoring_config(repo_id: str) -> Optional[Dict]:
    """Load monitoring configuration for a specific repository."""
    try:
        monitoring_file = os.path.join(settings.data_directory, "monitoring.json")
        
        if os.path.exists(monitoring_file):
            with open(monitoring_file, 'r') as f:
                configs = json.load(f)
                return next((c for c in configs if c['repository']['id'] == repo_id), None)
        return None
        
    except Exception as e:
        logger.error(f"Error loading monitoring config: {str(e)}")
        return None


async def load_monitoring_logs(repo_id: str) -> List[Dict]:
    """Load monitoring logs for a specific repository."""
    try:
        logs_file = os.path.join(settings.data_directory, "monitoring_logs.json")
        
        if os.path.exists(logs_file):
            with open(logs_file, 'r') as f:
                all_logs = json.load(f)
                return [log for log in all_logs if log.get('repository_id') == repo_id]
        return []
        
    except Exception as e:
        logger.error(f"Error loading monitoring logs: {str(e)}")
        return []


# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize the application on startup."""
    logger.info("Starting AI Code Review System API")
    
    # Create data directories
    os.makedirs(settings.data_directory, exist_ok=True)
    
    # Initialize PR monitor
    await pr_monitor.start()
    
    logger.info("API initialization complete")


# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Clean up resources on shutdown."""
    logger.info("Shutting down AI Code Review System API")
    
    # Stop PR monitor
    await pr_monitor.stop()
    
    logger.info("API shutdown complete")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
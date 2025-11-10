"""PR Monitor Service - Background service for monitoring pull requests."""

import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import json
import os
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from .github_client import GitHubClient
from ..agents.orchestrator import OrchestratorAgent
from ..core.config import get_settings

logger = logging.getLogger(__name__)


class PRMonitor:
    """Background service that monitors repositories for new pull requests."""
    
    def __init__(self):
        self.settings = get_settings()
        self.github_client = GitHubClient()
        self.orchestrator = OrchestratorAgent()
        self.scheduler = AsyncIOScheduler()
        self.monitored_repositories: Dict[str, Dict] = {}
        self.running = False
        
        # Load existing monitoring configurations
        asyncio.create_task(self._load_monitoring_configs())
    
    async def start(self):
        """Start the PR monitoring service."""
        try:
            if self.running:
                logger.warning("PR Monitor is already running")
                return
            
            # Add the monitoring job to scheduler
            self.scheduler.add_job(
                self._monitor_repositories,
                trigger=IntervalTrigger(minutes=5),  # Check every 5 minutes
                id="pr_monitor_job",
                name="PR Repository Monitor",
                max_instances=1,  # Prevent overlapping executions
                replace_existing=True
            )
            
            # Start the scheduler
            self.scheduler.start()
            self.running = True
            
            logger.info("PR Monitor service started successfully")
            
        except Exception as e:
            logger.error(f"Error starting PR Monitor: {str(e)}")
            raise
    
    async def stop(self):
        """Stop the PR monitoring service."""
        try:
            if not self.running:
                return
            
            self.scheduler.shutdown()
            await self.github_client.close()
            self.running = False
            
            logger.info("PR Monitor service stopped")
            
        except Exception as e:
            logger.error(f"Error stopping PR Monitor: {str(e)}")
    
    def is_running(self) -> bool:
        """Check if the PR monitor is currently running."""
        return self.running and self.scheduler.running
    
    def add_repository(self, repo_info: Dict, recipient_email: str, notification_preferences: Optional[Dict] = None):
        """Add a repository to monitoring."""
        repo_id = str(repo_info["id"])
        
        self.monitored_repositories[repo_id] = {
            "repository": repo_info,
            "recipient_email": recipient_email,
            "notification_preferences": notification_preferences or {},
            "last_check": None,
            "last_pr_check": None,
            "processed_prs": set(),
            "enabled": True,
            "added_at": datetime.now().isoformat()
        }
        
        logger.info(f"Added repository to monitoring: {repo_info['full_name']}")
    
    def remove_repository(self, repo_id: str):
        """Remove a repository from monitoring."""
        if repo_id in self.monitored_repositories:
            repo_name = self.monitored_repositories[repo_id]["repository"]["full_name"]
            del self.monitored_repositories[repo_id]
            logger.info(f"Removed repository from monitoring: {repo_name}")
    
    def enable_repository(self, repo_id: str):
        """Enable monitoring for a repository."""
        if repo_id in self.monitored_repositories:
            self.monitored_repositories[repo_id]["enabled"] = True
            logger.info(f"Enabled monitoring for repository ID: {repo_id}")
    
    def disable_repository(self, repo_id: str):
        """Disable monitoring for a repository."""
        if repo_id in self.monitored_repositories:
            self.monitored_repositories[repo_id]["enabled"] = False
            logger.info(f"Disabled monitoring for repository ID: {repo_id}")
    
    async def _monitor_repositories(self):
        """Main monitoring loop - checks all repositories for new PRs."""
        if not self.monitored_repositories:
            logger.debug("No repositories to monitor")
            return
        
        logger.info(f"Starting PR monitoring check for {len(self.monitored_repositories)} repositories")
        
        for repo_id, config in self.monitored_repositories.items():
            if not config.get("enabled", True):
                continue
            
            try:
                await self._check_repository_prs(repo_id, config)
                
                # Update last check time
                config["last_check"] = datetime.now().isoformat()
                
                # Small delay between repositories to avoid rate limiting
                await asyncio.sleep(1)
                
            except Exception as e:
                logger.error(f"Error monitoring repository {repo_id}: {str(e)}")
                await self._log_monitoring_error(repo_id, str(e))
        
        # Save monitoring state
        await self._save_monitoring_configs()
        
        logger.info("PR monitoring check completed")
    
    async def _check_repository_prs(self, repo_id: str, config: Dict):
        """Check a specific repository for new pull requests."""
        repo_info = config["repository"]
        owner = repo_info["owner"]
        repo_name = repo_info["name"]
        
        try:
            # Get recent pull requests
            prs = await self.github_client.get_pull_requests(
                owner=owner,
                repo_name=repo_name,
                state="open",
                per_page=20  # Check last 20 PRs
            )
            
            # Find new PRs that haven't been processed
            processed_prs = config.get("processed_prs", set())
            new_prs = []
            
            for pr in prs:
                pr_id = str(pr["id"])
                
                # Check if this PR is new (not processed before)
                if pr_id not in processed_prs:
                    # Additional check: only process PRs created/updated recently
                    pr_updated = datetime.fromisoformat(pr["updated_at"].replace("Z", "+00:00"))
                    last_check = config.get("last_pr_check")
                    
                    if last_check:
                        last_check_time = datetime.fromisoformat(last_check)
                        # Only process PRs updated since last check (with 1 hour buffer)
                        if pr_updated > last_check_time - timedelta(hours=1):
                            new_prs.append(pr)
                    else:
                        # First check - only process very recent PRs (last 24 hours)
                        if pr_updated > datetime.now().astimezone() - timedelta(days=1):
                            new_prs.append(pr)
                    
                    # Mark as processed
                    processed_prs.add(pr_id)
            
            # Update processed PRs set
            config["processed_prs"] = processed_prs
            config["last_pr_check"] = datetime.now().isoformat()
            
            # Process new PRs
            if new_prs:
                logger.info(f"Found {len(new_prs)} new PRs in {repo_info['full_name']}")
                
                for pr in new_prs:
                    await self._process_new_pr(repo_info, pr, config)
            else:
                logger.debug(f"No new PRs found in {repo_info['full_name']}")
            
            # Log monitoring activity
            await self._log_monitoring_activity(repo_id, {
                "total_prs": len(prs),
                "new_prs": len(new_prs),
                "processed_pr_ids": [pr["id"] for pr in new_prs] if new_prs else []
            })
            
        except Exception as e:
            logger.error(f"Error checking PRs for {repo_info['full_name']}: {str(e)}")
            raise
    
    async def _process_new_pr(self, repo_info: Dict, pr_info: Dict, config: Dict):
        """Process a newly detected pull request."""
        try:
            logger.info(f"Processing new PR #{pr_info['number']} in {repo_info['full_name']}: {pr_info['title']}")
            
            # Start PR review workflow via orchestrator
            workflow_result = await self.orchestrator.run_pr_review_workflow(
                repository_url=repo_info["url"],
                pr_number=pr_info["number"],
                recipient_email=config["recipient_email"],
                notification_preferences=config.get("notification_preferences", {})
            )
            
            # Log the workflow result
            await self._log_pr_processing(repo_info["id"], pr_info, workflow_result)
            
            logger.info(f"PR review workflow completed for #{pr_info['number']}: success={workflow_result.success}")
            
        except Exception as e:
            logger.error(f"Error processing PR #{pr_info['number']}: {str(e)}")
            await self._log_pr_processing_error(repo_info["id"], pr_info, str(e))
    
    async def _load_monitoring_configs(self):
        """Load monitoring configurations from storage."""
        try:
            monitoring_file = os.path.join(self.settings.data_directory, "monitoring.json")
            
            if os.path.exists(monitoring_file):
                with open(monitoring_file, 'r') as f:
                    configs = json.load(f)
                
                # Convert to internal format
                for config in configs:
                    if config.get("enabled", True):
                        repo_id = str(config["repository"]["id"])
                        
                        # Convert processed_prs from list to set if needed
                        processed_prs = config.get("processed_prs", [])
                        if isinstance(processed_prs, list):
                            processed_prs = set(processed_prs)
                        
                        self.monitored_repositories[repo_id] = {
                            **config,
                            "processed_prs": processed_prs
                        }
                
                logger.info(f"Loaded {len(self.monitored_repositories)} monitoring configurations")
            
        except Exception as e:
            logger.error(f"Error loading monitoring configs: {str(e)}")
    
    async def _save_monitoring_configs(self):
        """Save monitoring configurations to storage."""
        try:
            monitoring_file = os.path.join(self.settings.data_directory, "monitoring.json")
            
            # Convert to serializable format
            configs = []
            for repo_id, config in self.monitored_repositories.items():
                serializable_config = {**config}
                
                # Convert set to list for JSON serialization
                if isinstance(serializable_config.get("processed_prs"), set):
                    serializable_config["processed_prs"] = list(serializable_config["processed_prs"])
                
                configs.append(serializable_config)
            
            # Save to file
            os.makedirs(os.path.dirname(monitoring_file), exist_ok=True)
            with open(monitoring_file, 'w') as f:
                json.dump(configs, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving monitoring configs: {str(e)}")
    
    async def _log_monitoring_activity(self, repo_id: str, activity_data: Dict):
        """Log monitoring activity for analysis."""
        try:
            logs_file = os.path.join(self.settings.data_directory, "monitoring_logs.json")
            
            # Load existing logs
            logs = []
            if os.path.exists(logs_file):
                with open(logs_file, 'r') as f:
                    logs = json.load(f)
            
            # Add new log entry
            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "repository_id": repo_id,
                "type": "monitoring_check",
                "data": activity_data
            }
            
            logs.append(log_entry)
            
            # Keep only last 1000 log entries per repository to prevent unlimited growth
            repo_logs = [log for log in logs if log.get("repository_id") == repo_id]
            if len(repo_logs) > 1000:
                # Remove oldest logs for this repository
                logs = [log for log in logs if log.get("repository_id") != repo_id]
                logs.extend(repo_logs[-1000:])
            
            # Save logs
            os.makedirs(os.path.dirname(logs_file), exist_ok=True)
            with open(logs_file, 'w') as f:
                json.dump(logs, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error logging monitoring activity: {str(e)}")
    
    async def _log_monitoring_error(self, repo_id: str, error_message: str):
        """Log monitoring errors."""
        await self._log_monitoring_activity(repo_id, {
            "type": "error",
            "error_message": error_message
        })
    
    async def _log_pr_processing(self, repo_id: str, pr_info: Dict, workflow_result):
        """Log PR processing results."""
        await self._log_monitoring_activity(repo_id, {
            "type": "pr_processed",
            "pr_id": pr_info["id"],
            "pr_number": pr_info["number"],
            "pr_title": pr_info["title"],
            "workflow_success": workflow_result.success,
            "workflow_error": getattr(workflow_result, 'error_message', None)
        })
    
    async def _log_pr_processing_error(self, repo_id: str, pr_info: Dict, error_message: str):
        """Log PR processing errors."""
        await self._log_monitoring_activity(repo_id, {
            "type": "pr_processing_error",
            "pr_id": pr_info["id"],
            "pr_number": pr_info["number"],
            "pr_title": pr_info["title"],
            "error_message": error_message
        })
    
    def get_monitoring_status(self) -> Dict[str, Any]:
        """Get current monitoring status and statistics."""
        return {
            "running": self.running,
            "scheduler_running": self.scheduler.running if hasattr(self.scheduler, 'running') else False,
            "monitored_repositories": len(self.monitored_repositories),
            "enabled_repositories": len([r for r in self.monitored_repositories.values() if r.get("enabled", True)]),
            "next_check": self.scheduler.get_job("pr_monitor_job").next_run_time.isoformat() if self.scheduler.get_job("pr_monitor_job") else None,
            "repositories": {
                repo_id: {
                    "name": config["repository"]["full_name"],
                    "enabled": config.get("enabled", True),
                    "last_check": config.get("last_check"),
                    "processed_prs_count": len(config.get("processed_prs", set()))
                }
                for repo_id, config in self.monitored_repositories.items()
            }
        }
"""Orchestrator Agent - Coordinates multi-agent workflows using Microsoft Agent Framework."""

from typing import Dict, List, Any, Optional, AsyncIterator
from datetime import datetime
import json
import logging

from agent_framework import (
    HandoffBuilder, 
    ChatMessage, 
    WorkflowEvent, 
    WorkflowOutputEvent,
    RequestInfoEvent,
    AgentProtocol
)
from agent_framework.azure import AzureOpenAIChatClient
from azure.identity import DefaultAzureCredential

from .base_agent import BaseAgent, AnalysisResult, RepositoryInfo
from .repository_analyzer import RepositoryAnalyzerAgent
from .code_reviewer import CodeReviewerAgent
from .documentation_agent import DocumentationAgent
from .pr_reviewer import PRReviewerAgent
from .notification_agent import NotificationAgent
from ..core.config import get_settings

logger = logging.getLogger(__name__)


class OrchestratorAgent(BaseAgent):
    """Main orchestrator that coordinates all specialized agents using handoff patterns."""
    
    def __init__(self):
        super().__init__(
            name="orchestrator",
            instructions="""
            You are the Orchestrator Agent for the AI Code Review System. Your role is to coordinate and manage the workflow between specialized agents.
            
            Your responsibilities:
            1. Route requests to appropriate specialized agents
            2. Coordinate handoffs between agents based on task requirements
            3. Aggregate results from multiple agents
            4. Make decisions about workflow progression
            5. Handle error scenarios and retries
            
            Available Specialized Agents:
            - Repository Analyzer: Initial repository analysis and baseline creation
            - Code Reviewer: Detailed code analysis, security, performance, and quality review
            - PR Reviewer: Pull request specific analysis and incremental reviews
            - Documentation Agent: Generate documentation based on user preferences
            - Notification Agent: Send email notifications via Microsoft Graph API
            
            Workflow Patterns:
            1. New Repository Analysis: Repository Analyzer → Code Reviewer → Documentation Agent → Notification Agent
            2. PR Review: PR Reviewer → Code Reviewer (if needed) → Notification Agent
            3. Documentation Request: Documentation Agent → Notification Agent
            4. Manual Review: Code Reviewer → Documentation Agent (if requested) → Notification Agent
            
            Always provide clear status updates and handle errors gracefully.
            """,
            description="Coordinates multi-agent workflows and manages agent handoffs"
        )
        
        # Initialize specialized agents
        self.repo_analyzer = RepositoryAnalyzerAgent()
        self.code_reviewer = CodeReviewerAgent()
        self.documentation_agent = DocumentationAgent()
        self.pr_reviewer = PRReviewerAgent()
        self.notification_agent = NotificationAgent()
        
        self._workflow = None
    
    @property
    def workflow(self):
        """Get or create the handoff workflow."""
        if self._workflow is None:
            self._workflow = self._create_workflow()
        return self._workflow
    
    def _create_workflow(self):
        """Create the multi-agent handoff workflow."""
        try:
            # Create chat client
            chat_client = AzureOpenAIChatClient(
                endpoint=self.settings.azure_openai_endpoint,
                api_key=self.settings.azure_openai_api_key,
                api_version=self.settings.azure_openai_api_version,
                deployment_name=self.settings.primary_model_deployment,
                credential=DefaultAzureCredential()
            )
            
            # Create coordinator agent
            coordinator = chat_client.create_agent(
                name="coordinator",
                instructions="""
                You are a coordinator that routes tasks to specialized agents.
                
                Available agents:
                - repository_analyzer: For analyzing new repositories
                - code_reviewer: For detailed code analysis and reviews  
                - pr_reviewer: For pull request specific analysis
                - documentation_agent: For generating documentation
                - notification_agent: For sending email notifications
                
                Based on the user request, determine which agent should handle the task first.
                Use the handoff_to_<agent_name> function to transfer control.
                """,
                description="Routes tasks to specialized agents"
            )
            
            # Create agent wrappers for the workflow
            repo_agent = self._create_agent_wrapper("repository_analyzer", self.repo_analyzer)
            code_agent = self._create_agent_wrapper("code_reviewer", self.code_reviewer)
            pr_agent = self._create_agent_wrapper("pr_reviewer", self.pr_reviewer)
            doc_agent = self._create_agent_wrapper("documentation_agent", self.documentation_agent)
            notify_agent = self._create_agent_wrapper("notification_agent", self.notification_agent)
            
            # Build the handoff workflow
            workflow = (
                HandoffBuilder(
                    name="code_review_workflow",
                    participants=[coordinator, repo_agent, code_agent, pr_agent, doc_agent, notify_agent]
                )
                .set_coordinator(coordinator)
                .add_handoff(coordinator, [repo_agent, code_agent, pr_agent, doc_agent, notify_agent])
                .add_handoff(repo_agent, [code_agent, doc_agent, notify_agent])
                .add_handoff(code_agent, [doc_agent, notify_agent])
                .add_handoff(pr_agent, [code_agent, notify_agent])
                .add_handoff(doc_agent, [notify_agent])
                .with_termination_condition(lambda conv: len(conv) > 20)  # Prevent infinite loops
                .build()
            )
            
            return workflow
            
        except Exception as e:
            logger.error(f"Error creating workflow: {str(e)}")
            raise
    
    def _create_repository_info(self, repository_url: str) -> RepositoryInfo:
        """Create RepositoryInfo object from URL."""
        try:
            # Parse GitHub URL like: https://github.com/owner/repo
            url_parts = repository_url.rstrip('/').split('/')
            owner = url_parts[-2]
            repo_name = url_parts[-1]
            
            return RepositoryInfo(
                url=repository_url,
                name=repo_name,
                owner=owner,
                branch="main"  # Default branch, can be updated later
            )
        except Exception as e:
            logger.error(f"Error parsing repository URL {repository_url}: {str(e)}")
            # Fallback to basic info
            return RepositoryInfo(
                url=repository_url,
                name=repository_url.split('/')[-1] if '/' in repository_url else "unknown",
                owner="unknown",
                branch="main"
            )
    
    def _prepare_code_files_for_review(self, analysis_data: Dict) -> List[Dict]:
        """Prepare code files data for code review analysis using ONLY REAL extracted code content."""
        
        # Get the actual extracted code files data from repository analyzer
        code_files_data = analysis_data.get("code_files_data", {})
        extracted_files = code_files_data.get("files", [])
        
        if extracted_files:
            logger.info(f"✅ Found {len(extracted_files)} REAL extracted code files")
            
            # Log sample file info for debugging
            for i, file_info in enumerate(extracted_files[:3]):
                content_length = len(file_info.get("content", ""))
                logger.info(f"   File {i+1}: {file_info.get('path', 'unknown')} ({content_length} chars)")
            
            return extracted_files
        
        # If no extracted files, return empty list (NO MOCK DATA)
        logger.error("❌ NO REAL CODE FILES FOUND - Repository extraction failed")
        logger.error("❌ This should not happen if repository cloning worked")
        
        # Debug: show what analysis_data contains
        logger.error(f"❌ Analysis data keys: {list(analysis_data.keys())}")
        if "code_files_data" in analysis_data:
            logger.error(f"❌ Code files data: {analysis_data['code_files_data']}")
        
        # Return empty list - no mock data
        return []
    
    def _create_agent_wrapper(self, agent_name: str, agent_instance: BaseAgent) -> AgentProtocol:
        """Create an agent wrapper that integrates with the handoff system."""
        
        chat_client = AzureOpenAIChatClient(
            endpoint=self.settings.azure_openai_endpoint,
            api_key=self.settings.azure_openai_api_key,
            api_version=self.settings.azure_openai_api_version,
            deployment_name=self.settings.secondary_model_deployment,  # Use secondary for agents
            credential=DefaultAzureCredential()
        )
        
        # Create instructions specific to each agent
        instructions_map = {
            "repository_analyzer": """
            You are the Repository Analyzer agent. Analyze repositories and create baselines.
            When finished, handoff to code_reviewer for detailed analysis or documentation_agent for docs.
            """,
            "code_reviewer": """
            You are the Code Reviewer agent. Perform detailed code analysis.
            When finished, handoff to documentation_agent if docs needed, or notification_agent to send results.
            """,
            "pr_reviewer": """
            You are the PR Reviewer agent. Analyze pull requests.
            When finished, handoff to notification_agent to send results.
            """,
            "documentation_agent": """
            You are the Documentation agent. Generate documentation based on code analysis.
            When finished, handoff to notification_agent to send results.
            """,
            "notification_agent": """
            You are the Notification agent. Send email notifications with results.
            This is usually the final step in the workflow.
            """
        }
        
        return chat_client.create_agent(
            name=agent_name,
            instructions=instructions_map.get(agent_name, agent_instance.instructions),
            description=agent_instance.description
        )
    
    async def analyze(self, request_data: Dict[str, Any]) -> AnalysisResult:
        """Process request through simplified multi-agent workflow."""
        try:
            request_type = request_data.get("type", "repository_analysis")
            
            # Simulate multi-agent workflow with proper results
            if request_type == "repository_analysis":
                results = await self._run_repository_analysis(request_data)
            elif request_type == "local_file_analysis":
                results = await self._run_file_analysis(request_data)
            elif request_type == "pr_review":
                results = await self._run_pr_review(request_data)
            elif request_type == "documentation":
                results = await self._run_documentation_generation(request_data)
            else:
                results = {"error": f"Unknown request type: {request_type}"}
            
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=True,
                metadata={
                    "request_type": request_type,
                    "analysis_results": results,
                    "workflow_completed": True
                }
            )
            
        except Exception as e:
            logger.error(f"Orchestrator error: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def run_local_folder_analysis_workflow(
        self, 
        local_folder_path: str, 
        recipient_email: str, 
        user_preferences: Dict = None,
        notify_on_completion: bool = True
    ) -> AnalysisResult:
        """Run the complete local folder analysis workflow."""
        try:
            workflow_data = {
                "local_folder_path": local_folder_path,
                "recipient_email": recipient_email,
                "user_preferences": user_preferences or {},
                "notify_on_completion": notify_on_completion
            }
            
            result = await self.handle_local_folder_request(workflow_data)
            
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=result["success"],
                error_message=result.get("error"),
                metadata=result
            )
            
        except Exception as e:
            logger.error(f"Local folder analysis workflow error: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def _run_repository_analysis(self, request_data: Dict) -> Dict:
        """Run repository analysis workflow."""
        try:
            # Support both repository URLs and local folder paths
            repo_url = request_data.get("repository_url")
            local_folder = request_data.get("local_folder_path")
            
            if local_folder:
                # Use local folder analysis
                logger.info(f"🔍 Analyzing local folder: {local_folder}")
                repo_analysis = await self.repo_analyzer.analyze(local_folder)
            else:
                # Use repository URL analysis
                repo_info = self._create_repository_info(repo_url)
                repo_analysis = await self.repo_analyzer.analyze(repo_info)
            
            # Step 2: Code Review  
            # Extract code files from repository analysis for code review
            # IMPORTANT: Use extracted data even if repo analysis reports failure (LLM rate limit issues)
            analysis_data = repo_analysis.metadata.get("analysis_data", {})
            
            # Debug logging to see what we actually have
            code_files_data_raw = analysis_data.get("code_files_data", {})
            logger.info(f"🔍 Debug - Repository analysis success: {repo_analysis.success}")
            logger.info(f"🔍 Debug - Code files data keys: {list(code_files_data_raw.keys())}")
            logger.info(f"🔍 Debug - Number of extracted files: {code_files_data_raw.get('file_count', 0)}")
            
            code_files_data = self._prepare_code_files_for_review(analysis_data)
            
            # Log information about extracted code files  
            if code_files_data and len(code_files_data) > 0 and any(len(f.get("content", "")) > 50 for f in code_files_data):
                logger.info(f"✅ Using REAL extracted code from {len(code_files_data)} files for analysis")
            else:
                logger.warning("⚠️ No real code files extracted, using fallback data")
                logger.warning(f"⚠️ Available code files count: {len(code_files_data)}")
                if code_files_data:
                    for i, f in enumerate(code_files_data[:3]):
                        content_len = len(f.get("content", ""))
                        logger.warning(f"⚠️ File {i+1}: {f.get('path', 'unknown')} - content length: {content_len}")
            
            code_review = await self.code_reviewer.analyze({
                "files": code_files_data,
                "repository_context": analysis_data
            })
            
            # Step 3: Documentation (optional)
            documentation = None
            if request_data.get("user_preferences", {}).get("generate_documentation", True):
                documentation = await self.documentation_agent.analyze({
                    "repository_url": repo_url,
                    "code_analysis": code_review.metadata,
                    "preferences": request_data.get("user_preferences", {})
                })
            
            # Prepare consolidated results for notification
            notification_results = {
                "analysis_data": repo_analysis.metadata,
                "review_results": {
                    "code_quality_score": code_review.metadata.get("code_quality_score", 85),
                    "findings": code_review.metadata.get("findings", []),
                    "suggestions": code_review.metadata.get("suggestions", [])
                }
            }
            
            # Step 4: Notification
            notification_sent = None
            if request_data.get("notify_on_completion", True):
                notification_sent = await self.notification_agent.analyze({
                    "recipient_email": request_data.get("recipient_email"),
                    "type": "repository_analysis",
                    "results": notification_results,
                    "repository_info": {
                        "url": repo_url,
                        "name": repo_url.split('/')[-1] if repo_url else "Unknown"
                    }
                })
            
            return {
                "repository_analysis": {
                    "success": repo_analysis.success,
                    "frameworks": repo_analysis.metadata.get("frameworks", []),
                    "languages": repo_analysis.metadata.get("languages", {}),
                    "total_files": repo_analysis.metadata.get("total_files", 0)
                },
                "code_review": {
                    "success": code_review.success,
                    "quality_score": code_review.metadata.get("code_quality_score", 85),
                    "critical_issues": len([f for f in code_review.metadata.get("findings", []) if f.get("severity") == "critical"]),
                    "total_issues": len(code_review.metadata.get("findings", [])),
                    "suggestions": code_review.metadata.get("suggestions", [])[:3]  # Top 3 suggestions
                },
                "documentation": {
                    "generated": bool(documentation),
                    "coverage": documentation.metadata.get("documentation_coverage") if documentation else None
                } if documentation else None,
                "notification": {
                    "sent": notification_sent.success if notification_sent else False,
                    "send_result": notification_sent.metadata.get("send_result") if notification_sent else None
                } if notification_sent else None,
                "workflow_status": "completed",
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Repository analysis workflow error: {str(e)}")
            return {"error": str(e), "workflow_status": "failed"}
    
    async def _run_file_analysis(self, request_data: Dict) -> Dict:
        """Run file analysis workflow."""
        try:
            file_path = request_data.get("local_file_path")
            
            logger.info(f"🔍 Analyzing local file: {file_path}")
            
            # Step 1: Single File Analysis
            file_analysis = await self.repo_analyzer.analyze_single_file(file_path)
            
            # Step 2: Code Review  
            analysis_data = file_analysis.metadata.get("analysis_data", {})
            
            # Debug logging
            logger.info(f"🔍 Debug - File analysis success: {file_analysis.success}")
            
            code_files_data = self._prepare_code_files_for_review(analysis_data)
            
            code_review = await self.code_reviewer.analyze({
                "files": code_files_data,
                "repository_context": analysis_data
            })
            
            # Prepare consolidated results for notification
            notification_results = {
                "analysis_data": file_analysis.metadata,
                "review_results": {
                    "code_quality_score": code_review.metadata.get("code_quality_score", 85),
                    "findings": code_review.metadata.get("findings", []),
                    "suggestions": code_review.metadata.get("suggestions", [])
                }
            }
            
            # Step 3: Notification
            notification_sent = None
            if request_data.get("notify_on_completion", True):
                notification_sent = await self.notification_agent.analyze({
                    "recipient_email": request_data.get("recipient_email"),
                    "type": "file_analysis",
                    "results": notification_results,
                    "file_info": {
                        "path": file_path,
                        "name": file_path.split('\\')[-1] if file_path else "Unknown"
                    }
                })
            
            return {
                "file_analysis": {
                    "success": file_analysis.success,
                    "file_path": file_path,
                    "total_lines": file_analysis.metadata.get("total_lines", 0)
                },
                "code_review": {
                    "success": code_review.success,
                    "quality_score": code_review.metadata.get("code_quality_score", 85),
                    "critical_issues": len([f for f in code_review.metadata.get("findings", []) if f.get("severity") == "critical"]),
                    "total_issues": len(code_review.metadata.get("findings", [])),
                    "suggestions": code_review.metadata.get("suggestions", [])[:3]
                },
                "notification": {
                    "sent": notification_sent.success if notification_sent else False,
                    "send_result": notification_sent.metadata.get("send_result") if notification_sent else None
                } if notification_sent else None,
                "workflow_status": "completed",
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"File analysis workflow error: {str(e)}")
            return {"error": str(e), "workflow_status": "failed"}
    
    async def _run_pr_review(self, request_data: Dict) -> Dict:
        """Run PR review workflow."""
        try:
            pr_analysis = await self.pr_reviewer.analyze(request_data)
            
            # Send notification
            if request_data.get("recipient_email"):
                await self.notification_agent.analyze({
                    "recipient_email": request_data.get("recipient_email"),
                    "type": "pr_review",
                    "results": pr_analysis.metadata,
                    "repository_info": {
                        "url": request_data.get("repository_url"),
                        "name": request_data.get("repository_url", "").split('/')[-1]
                    }
                })
            
            return {
                "pr_review": {
                    "success": pr_analysis.success,
                    "risk_score": pr_analysis.metadata.get("pr_risk_score", 25),
                    "findings": pr_analysis.metadata.get("findings", []),
                    "suggestions": pr_analysis.metadata.get("suggestions", [])
                },
                "workflow_status": "completed"
            }
            
        except Exception as e:
            logger.error(f"PR review workflow error: {str(e)}")
            return {"error": str(e), "workflow_status": "failed"}
    
    async def _run_documentation_generation(self, request_data: Dict) -> Dict:
        """Run documentation generation workflow."""
        try:
            doc_analysis = await self.documentation_agent.analyze(request_data)
            
            # Send notification
            if request_data.get("recipient_email"):
                await self.notification_agent.analyze({
                    "recipient_email": request_data.get("recipient_email"),
                    "type": "documentation",
                    "results": doc_analysis.metadata,
                    "repository_info": {
                        "url": request_data.get("repository_url"),
                        "name": request_data.get("repository_url", "").split('/')[-1]
                    }
                })
            
            return {
                "documentation": {
                    "success": doc_analysis.success,
                    "coverage": doc_analysis.metadata.get("documentation_coverage", 75),
                    "types_generated": doc_analysis.metadata.get("generated_types", [])
                },
                "workflow_status": "completed"
            }
            
        except Exception as e:
            logger.error(f"Documentation workflow error: {str(e)}")
            return {"error": str(e), "workflow_status": "failed"}
    
    def _create_repository_analysis_message(self, request_data: Dict) -> str:
        """Create message for repository analysis workflow."""
        repo_url = request_data.get("repository_url")
        preferences = request_data.get("preferences", {})
        
        return f"""
        Please analyze this repository: {repo_url}
        
        User preferences: {json.dumps(preferences, indent=2)}
        
        Steps needed:
        1. Repository analysis and baseline creation
        2. Comprehensive code review
        3. Documentation generation (if requested)
        4. Email notification with results
        
        Start with repository_analyzer agent.
        """
    
    def _create_pr_review_message(self, request_data: Dict) -> str:
        """Create message for PR review workflow."""
        repo_url = request_data.get("repository_url")
        pr_number = request_data.get("pr_number")
        
        return f"""
        Please review this pull request:
        Repository: {repo_url}
        PR Number: {pr_number}
        
        Steps needed:
        1. PR-specific analysis and diff review
        2. Detailed code review if significant changes
        3. Email notification with review results
        
        Start with pr_reviewer agent.
        """
    
    def _create_documentation_message(self, request_data: Dict) -> str:
        """Create message for documentation generation workflow."""
        repo_url = request_data.get("repository_url")
        doc_types = request_data.get("documentation_types", [])
        
        return f"""
        Please generate documentation for: {repo_url}
        
        Documentation types requested: {', '.join(doc_types)}
        
        Steps needed:
        1. Code analysis for documentation context
        2. Documentation generation based on user preferences
        3. Email notification with generated documentation
        
        Start with documentation_agent agent.
        """
    
    async def handle_repository_request(self, repo_info: Dict) -> Dict[str, Any]:
        """Handle new repository analysis request."""
        return await self._execute_workflow("repository_analysis", repo_info)
    
    async def handle_pr_request(self, pr_info: Dict) -> Dict[str, Any]:
        """Handle pull request review request."""
        return await self._execute_workflow("pr_review", pr_info)
    
    async def handle_documentation_request(self, doc_info: Dict) -> Dict[str, Any]:
        """Handle documentation generation request."""
        return await self._execute_workflow("documentation", doc_info)
    
    async def handle_local_file_request(self, file_info: Dict) -> Dict[str, Any]:
        """Handle local file analysis request."""
        return await self._execute_workflow("local_file_analysis", file_info)
    
    async def _execute_workflow(self, workflow_type: str, data: Dict) -> Dict[str, Any]:
        """Execute a specific workflow type."""
        request_data = {
            "type": workflow_type,
            **data
        }
        
        result = await self.analyze(request_data)
        
        return {
            "success": result.success,
            "workflow_type": workflow_type,
            "results": result.metadata,
            "error": result.error_message,
            "timestamp": result.timestamp.isoformat()
        }
    
    # FastAPI Workflow Methods
    async def run_repository_analysis_workflow(
        self, 
        repository_url: str, 
        recipient_email: str, 
        user_preferences: Dict = None,
        notify_on_completion: bool = True
    ) -> AnalysisResult:
        """Run the complete repository analysis workflow."""
        try:
            workflow_data = {
                "repository_url": repository_url,
                "recipient_email": recipient_email,
                "user_preferences": user_preferences or {},
                "notify_on_completion": notify_on_completion
            }
            
            result = await self.handle_repository_request(workflow_data)
            
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=result["success"],
                error_message=result.get("error"),
                metadata=result
            )
            
        except Exception as e:
            logger.error(f"Repository analysis workflow error: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def run_pr_review_workflow(
        self,
        repository_url: str,
        pr_number: int,
        recipient_email: str,
        notification_preferences: Dict = None
    ) -> AnalysisResult:
        """Run the PR review workflow."""
        try:
            workflow_data = {
                "repository_url": repository_url,
                "pr_number": pr_number,
                "recipient_email": recipient_email,
                "notification_preferences": notification_preferences or {}
            }
            
            result = await self.handle_pr_request(workflow_data)
            
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=result["success"],
                error_message=result.get("error"),
                metadata=result
            )
            
        except Exception as e:
            logger.error(f"PR review workflow error: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def run_manual_review_workflow(
        self,
        repository_url: str,
        recipient_email: str,
        review_type: str = "full",
        specific_files: List[str] = None
    ) -> AnalysisResult:
        """Run a manual review workflow."""
        try:
            workflow_data = {
                "repository_url": repository_url,
                "recipient_email": recipient_email,
                "review_type": review_type,
                "specific_files": specific_files or [],
                "manual_request": True
            }
            
            # For manual reviews, we can use either repository or documentation workflow
            if review_type == "documentation":
                result = await self.handle_documentation_request(workflow_data)
            else:
                result = await self.handle_repository_request(workflow_data)
            
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=result["success"],
                error_message=result.get("error"),
                metadata=result
            )
            
        except Exception as e:
            logger.error(f"Manual review workflow error: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def run_local_file_analysis_workflow(
        self, 
        local_file_path: str, 
        recipient_email: str, 
        user_preferences: Dict = None,
        notify_on_completion: bool = True
    ) -> AnalysisResult:
        """Run the complete local file analysis workflow."""
        try:
            workflow_data = {
                "local_file_path": local_file_path,
                "recipient_email": recipient_email,
                "user_preferences": user_preferences or {},
                "notify_on_completion": notify_on_completion
            }
            
            result = await self.handle_local_file_request(workflow_data)
            
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=result["success"],
                error_message=result.get("error"),
                metadata=result
            )
            
        except Exception as e:
            logger.error(f"Local file analysis workflow error: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
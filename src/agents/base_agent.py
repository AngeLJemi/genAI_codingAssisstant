"""Base agent classes and common utilities for the multi-agent code review system."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
import json
import logging
from datetime import datetime

from agent_framework import ChatAgent, ChatMessage
from agent_framework.azure import AzureOpenAIChatClient
from azure.identity import DefaultAzureCredential

from ..core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    """Base class for analysis results from agents."""
    agent_name: str
    timestamp: datetime
    success: bool
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RepositoryInfo:
    """Repository information structure."""
    url: str
    name: str
    owner: str
    branch: str = "main"
    language: Optional[str] = None
    framework: Optional[str] = None
    description: Optional[str] = None


@dataclass
class CodeReviewResult(AnalysisResult):
    """Code review analysis result."""
    findings: List[Dict[str, Any]] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    security_issues: List[Dict[str, Any]] = field(default_factory=list)
    performance_issues: List[Dict[str, Any]] = field(default_factory=list)
    code_quality_score: Optional[float] = None


@dataclass
class DocumentationResult(AnalysisResult):
    """Documentation generation result."""
    readme_content: Optional[str] = None
    api_documentation: Optional[str] = None
    inline_comments: List[Dict[str, str]] = field(default_factory=list)
    documentation_coverage: Optional[float] = None


class BaseAgent(ABC):
    """Base class for all specialized agents in the system."""
    
    def __init__(self, name: str, instructions: str, description: str = ""):
        self.name = name
        self.instructions = instructions
        self.description = description
        self.settings = get_settings()
        self._chat_client = None
        self._agent = None
        
    @property
    def chat_client(self) -> AzureOpenAIChatClient:
        """Get or create Azure OpenAI chat client."""
        if self._chat_client is None:
            self._chat_client = AzureOpenAIChatClient(
                endpoint=self.settings.azure_openai_endpoint,
                api_key=self.settings.azure_openai_api_key,
                api_version=self.settings.azure_openai_api_version,
                deployment_name=self.settings.primary_model_deployment,
                credential=DefaultAzureCredential()
            )
        return self._chat_client
    
    @property
    def agent(self) -> ChatAgent:
        """Get or create the ChatAgent instance."""
        if self._agent is None:
            self._agent = self.chat_client.create_agent(
                name=self.name,
                instructions=self.instructions,
                description=self.description
            )
        return self._agent
    
    @abstractmethod
    async def analyze(self, input_data: Any) -> AnalysisResult:
        """Abstract method for performing analysis."""
        pass
    
    async def run_analysis(self, messages: List[ChatMessage]) -> Any:
        """Run the agent with given messages and return response."""
        try:
            response = await self.agent.run(messages)
            return response
        except Exception as e:
            logger.error(f"Error running agent {self.name}: {str(e)}")
            raise
    
    def create_message(self, content: str, role: str = "user") -> ChatMessage:
        """Create a ChatMessage with the given content."""
        return ChatMessage(role=role, text=content)
    
    def format_code_context(self, file_path: str, code_content: str, line_number: Optional[int] = None) -> str:
        """Format code context for analysis."""
        context = f"File: {file_path}\n"
        if line_number:
            context += f"Line: {line_number}\n"
        context += f"Code:\n```\n{code_content}\n```"
        return context
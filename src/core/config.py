"""Configuration management for the AI Code Review System."""

import os
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # GitHub Configuration
    github_token: str = Field(..., env="GITHUB_TOKEN")
    github_api_url: str = Field(default="https://api.github.com", env="GITHUB_API_URL")
    
    # Microsoft Graph API Configuration
    microsoft_tenant_id: str = Field(..., env="MICROSOFT_TENANT_ID")
    microsoft_client_id: str = Field(..., env="MICROSOFT_CLIENT_ID")
    microsoft_client_secret: str = Field(..., env="MICROSOFT_CLIENT_SECRET")
    notification_email_from: str = Field(..., env="NOTIFICATION_EMAIL_FROM")
    
    # Azure OpenAI Configuration (Your existing models)
    azure_openai_endpoint: str = Field(..., env="AZURE_OPENAI_ENDPOINT")
    azure_openai_api_key: str = Field(..., env="AZURE_OPENAI_API_KEY")
    azure_openai_api_version: str = Field(default="2024-02-15-preview", env="AZURE_OPENAI_API_VERSION")
    azure_openai_primary_deployment: str = Field(..., env="AZURE_OPENAI_PRIMARY_DEPLOYMENT")
    azure_openai_secondary_deployment: str = Field(..., env="AZURE_OPENAI_SECONDARY_DEPLOYMENT")
    
    # Local Storage Configuration
    data_directory: str = Field(default="./data", env="DATA_DIRECTORY")
    repositories_file: str = Field(default="repositories.json", env="REPOSITORIES_FILE")
    reviews_file: str = Field(default="reviews.json", env="REVIEWS_FILE")
    monitoring_logs_file: str = Field(default="monitoring_logs.json", env="MONITORING_LOGS_FILE")
    
    # Background Tasks Configuration
    monitoring_interval_minutes: int = Field(default=5, env="MONITORING_INTERVAL_MINUTES")
    max_concurrent_analyses: int = Field(default=3, env="MAX_CONCURRENT_ANALYSES")
    github_rate_limit_buffer: int = Field(default=100, env="GITHUB_RATE_LIMIT_BUFFER")
    
    # Application Configuration
    app_name: str = Field(default="AI Code Review System", env="APP_NAME")
    app_version: str = Field(default="1.0.0", env="APP_VERSION")
    debug: bool = Field(default=True, env="DEBUG")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    
    # Security
    secret_key: str = Field(default="your-secret-key-change-in-production", env="SECRET_KEY")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure data directory exists
        self.ensure_data_directory()
    
    def ensure_data_directory(self):
        """Create data directory if it doesn't exist."""
        data_path = Path(self.data_directory)
        data_path.mkdir(exist_ok=True)
    
    @property
    def repositories_path(self) -> Path:
        """Full path to repositories JSON file."""
        return Path(self.data_directory) / self.repositories_file
    
    @property
    def reviews_path(self) -> Path:
        """Full path to reviews JSON file."""
        return Path(self.data_directory) / self.reviews_file
    
    @property
    def monitoring_logs_path(self) -> Path:
        """Full path to monitoring logs JSON file."""
        return Path(self.data_directory) / self.monitoring_logs_file
    
    # Compatibility properties for the agents
    @property
    def primary_model_deployment(self) -> str:
        """Primary model deployment name."""
        return self.azure_openai_primary_deployment
    
    @property
    def secondary_model_deployment(self) -> str:
        """Secondary model deployment name."""
        return self.azure_openai_secondary_deployment


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get application settings instance."""
    return settings
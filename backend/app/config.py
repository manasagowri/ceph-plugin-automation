"""Application configuration settings."""

import os
from pathlib import Path
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _project_root() -> Path:
    """Get project root directory."""
    return Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    app_name: str = "CEPH Plugin & SRA Automation Dashboard"
    app_version: str = "1.0.0"
    debug: bool = True
    
    # Database
    database_url: str = f"sqlite+aiosqlite:///{_project_root()}/storage/ceph_automation.db"
    
    # CEPHCI
    cephci_repo_url: str = "https://github.com/red-hat-storage/cephci.git"
    cephci_repo_path: str = "./storage/cephci_repo"
    cephci_branch: str = "main"
    
    # Storage paths
    logs_dir: str = "./storage/logs"
    screenshots_dir: str = "./storage/screenshots"
    
    # CORS - can be comma-separated string or list
    cors_origins: Union[str, List[str]] = "http://localhost:3000,http://localhost:5173"
    
    # WebSocket
    ws_heartbeat_interval: int = 30
    
    @field_validator('cors_origins', mode='before')
    @classmethod
    def parse_cors_origins(cls, v):
        """Parse CORS origins from comma-separated string or list."""
        if isinstance(v, list):
            # Already a list, return as comma-separated string
            return ','.join(v)
        if isinstance(v, str):
            # Already a string, return as-is
            return v
        # Fallback
        return "http://localhost:3000,http://localhost:5173"
    
    def get_cors_origins_list(self) -> List[str]:
        """Get CORS origins as a list."""
        if isinstance(self.cors_origins, str):
            return [origin.strip() for origin in self.cors_origins.split(',') if origin.strip()]
        return self.cors_origins
    
    @property
    def project_root(self) -> Path:
        """Get project root directory."""
        return _project_root()
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


def get_settings() -> Settings:
    """Get application settings instance."""
    return Settings()


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Made with Bob

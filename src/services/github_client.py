"""GitHub API Client for repository operations."""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import aiohttp
import os

from ..core.config import get_settings

logger = logging.getLogger(__name__)


class GitHubClient:
    """GitHub API client for repository and PR operations."""
    
    def __init__(self):
        self.settings = get_settings()
        self.base_url = "https://api.github.com"
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session with proper headers."""
        if self.session is None or self.session.closed:
            headers = {
                "Accept": "application/vnd.github.v3+json",
                "User-Agent": "AI-Code-Review-System/1.0"
            }
            
            if self.settings.github_token:
                headers["Authorization"] = f"token {self.settings.github_token}"
            
            self.session = aiohttp.ClientSession(headers=headers)
        
        return self.session
    
    async def close(self):
        """Close the aiohttp session."""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def test_connection(self) -> bool:
        """Test GitHub API connection and authentication."""
        try:
            session = await self._get_session()
            
            # Test with rate limit endpoint (always accessible)
            async with session.get(f"{self.base_url}/rate_limit") as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"GitHub API connection successful. Rate limit: {data['resources']['core']['remaining']}/{data['resources']['core']['limit']}")
                    return True
                else:
                    logger.error(f"GitHub API connection failed: {response.status}")
                    return False
        
        except Exception as e:
            logger.error(f"GitHub API test connection error: {str(e)}")
            return False
    
    async def validate_repository(self, repo_url: str) -> Optional[Dict[str, Any]]:
        """
        Validate repository URL and return repository information.
        
        Args:
            repo_url: GitHub repository URL (e.g., https://github.com/owner/repo)
            
        Returns:
            Repository information dict or None if invalid
        """
        try:
            # Parse repository URL
            owner, repo_name = self._parse_repo_url(repo_url)
            if not owner or not repo_name:
                return None
            
            session = await self._get_session()
            
            # Get repository information
            async with session.get(f"{self.base_url}/repos/{owner}/{repo_name}") as response:
                if response.status == 200:
                    repo_data = await response.json()
                    
                    return {
                        "id": repo_data["id"],
                        "name": repo_data["name"],
                        "full_name": repo_data["full_name"],
                        "owner": repo_data["owner"]["login"],
                        "url": repo_data["html_url"],
                        "clone_url": repo_data["clone_url"],
                        "ssh_url": repo_data["ssh_url"],
                        "default_branch": repo_data["default_branch"],
                        "private": repo_data["private"],
                        "description": repo_data.get("description", ""),
                        "language": repo_data.get("language"),
                        "languages_url": repo_data["languages_url"],
                        "created_at": repo_data["created_at"],
                        "updated_at": repo_data["updated_at"],
                        "size": repo_data["size"],
                        "stargazers_count": repo_data["stargazers_count"],
                        "watchers_count": repo_data["watchers_count"],
                        "forks_count": repo_data["forks_count"],
                        "open_issues_count": repo_data["open_issues_count"],
                        "archived": repo_data["archived"],
                        "disabled": repo_data["disabled"]
                    }
                elif response.status == 404:
                    logger.warning(f"Repository not found: {owner}/{repo_name}")
                    return None
                elif response.status == 403:
                    logger.warning(f"Access denied to repository: {owner}/{repo_name}")
                    return None
                else:
                    logger.error(f"GitHub API error: {response.status}")
                    return None
        
        except Exception as e:
            logger.error(f"Error validating repository: {str(e)}")
            return None
    
    async def get_repository_languages(self, owner: str, repo_name: str) -> Dict[str, int]:
        """Get programming languages used in repository."""
        try:
            session = await self._get_session()
            
            async with session.get(f"{self.base_url}/repos/{owner}/{repo_name}/languages") as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"Error getting repository languages: {response.status}")
                    return {}
        
        except Exception as e:
            logger.error(f"Error getting repository languages: {str(e)}")
            return {}
    
    async def get_pull_requests(self, owner: str, repo_name: str, state: str = "open", per_page: int = 30) -> List[Dict[str, Any]]:
        """
        Get pull requests for a repository.
        
        Args:
            owner: Repository owner
            repo_name: Repository name
            state: PR state ("open", "closed", "all")
            per_page: Number of PRs to fetch (max 100)
            
        Returns:
            List of pull request information
        """
        try:
            session = await self._get_session()
            
            params = {
                "state": state,
                "per_page": min(per_page, 100),
                "sort": "updated",
                "direction": "desc"
            }
            
            async with session.get(f"{self.base_url}/repos/{owner}/{repo_name}/pulls", params=params) as response:
                if response.status == 200:
                    prs = await response.json()
                    
                    # Filter out draft PRs and format data
                    formatted_prs = []
                    for pr in prs:
                        if pr.get("draft", False):
                            continue  # Skip draft PRs as per requirements
                        
                        formatted_prs.append({
                            "id": pr["id"],
                            "number": pr["number"],
                            "title": pr["title"],
                            "body": pr.get("body", ""),
                            "state": pr["state"],
                            "user": pr["user"]["login"],
                            "created_at": pr["created_at"],
                            "updated_at": pr["updated_at"],
                            "merged_at": pr.get("merged_at"),
                            "merge_commit_sha": pr.get("merge_commit_sha"),
                            "head": {
                                "ref": pr["head"]["ref"],
                                "sha": pr["head"]["sha"],
                                "repo": pr["head"]["repo"]["full_name"] if pr["head"]["repo"] else None
                            },
                            "base": {
                                "ref": pr["base"]["ref"],
                                "sha": pr["base"]["sha"],
                                "repo": pr["base"]["repo"]["full_name"]
                            },
                            "mergeable": pr.get("mergeable"),
                            "mergeable_state": pr.get("mergeable_state"),
                            "merged": pr.get("merged", False),
                            "comments": pr.get("comments", 0),
                            "review_comments": pr.get("review_comments", 0),
                            "commits": pr.get("commits", 0),
                            "additions": pr.get("additions", 0),
                            "deletions": pr.get("deletions", 0),
                            "changed_files": pr.get("changed_files", 0)
                        })
                    
                    return formatted_prs
                else:
                    logger.error(f"Error getting pull requests: {response.status}")
                    return []
        
        except Exception as e:
            logger.error(f"Error getting pull requests: {str(e)}")
            return []
    
    async def get_pull_request_files(self, owner: str, repo_name: str, pr_number: int) -> List[Dict[str, Any]]:
        """Get files changed in a pull request."""
        try:
            session = await self._get_session()
            
            async with session.get(f"{self.base_url}/repos/{owner}/{repo_name}/pulls/{pr_number}/files") as response:
                if response.status == 200:
                    files = await response.json()
                    
                    formatted_files = []
                    for file in files:
                        formatted_files.append({
                            "filename": file["filename"],
                            "status": file["status"],  # "added", "removed", "modified", "renamed"
                            "additions": file["additions"],
                            "deletions": file["deletions"],
                            "changes": file["changes"],
                            "blob_url": file["blob_url"],
                            "raw_url": file["raw_url"],
                            "contents_url": file["contents_url"],
                            "patch": file.get("patch", ""),
                            "previous_filename": file.get("previous_filename")
                        })
                    
                    return formatted_files
                else:
                    logger.error(f"Error getting PR files: {response.status}")
                    return []
        
        except Exception as e:
            logger.error(f"Error getting PR files: {str(e)}")
            return []
    
    async def get_pull_request_diff(self, owner: str, repo_name: str, pr_number: int) -> Optional[str]:
        """Get the full diff for a pull request."""
        try:
            session = await self._get_session()
            
            # Request diff format
            headers = {"Accept": "application/vnd.github.v3.diff"}
            
            async with session.get(
                f"{self.base_url}/repos/{owner}/{repo_name}/pulls/{pr_number}",
                headers=headers
            ) as response:
                if response.status == 200:
                    return await response.text()
                else:
                    logger.error(f"Error getting PR diff: {response.status}")
                    return None
        
        except Exception as e:
            logger.error(f"Error getting PR diff: {str(e)}")
            return None
    
    async def get_file_content(self, owner: str, repo_name: str, file_path: str, ref: str = "main") -> Optional[str]:
        """Get content of a specific file from repository."""
        try:
            session = await self._get_session()
            
            params = {"ref": ref}
            
            async with session.get(
                f"{self.base_url}/repos/{owner}/{repo_name}/contents/{file_path}",
                params=params
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Decode base64 content
                    import base64
                    content = base64.b64decode(data["content"]).decode("utf-8")
                    return content
                else:
                    logger.error(f"Error getting file content: {response.status}")
                    return None
        
        except Exception as e:
            logger.error(f"Error getting file content: {str(e)}")
            return None
    
    async def get_repository_tree(self, owner: str, repo_name: str, ref: str = "main", recursive: bool = True) -> List[Dict[str, Any]]:
        """Get repository file tree."""
        try:
            session = await self._get_session()
            
            params = {}
            if recursive:
                params["recursive"] = "1"
            
            async with session.get(
                f"{self.base_url}/repos/{owner}/{repo_name}/git/trees/{ref}",
                params=params
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("tree", [])
                else:
                    logger.error(f"Error getting repository tree: {response.status}")
                    return []
        
        except Exception as e:
            logger.error(f"Error getting repository tree: {str(e)}")
            return []
    
    async def check_rate_limit(self) -> Dict[str, Any]:
        """Check current GitHub API rate limit status."""
        try:
            session = await self._get_session()
            
            async with session.get(f"{self.base_url}/rate_limit") as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"Error checking rate limit: {response.status}")
                    return {}
        
        except Exception as e:
            logger.error(f"Error checking rate limit: {str(e)}")
            return {}
    
    def _parse_repo_url(self, repo_url: str) -> tuple[Optional[str], Optional[str]]:
        """
        Parse GitHub repository URL to extract owner and repo name.
        
        Supports formats:
        - https://github.com/owner/repo
        - https://github.com/owner/repo.git
        - git@github.com:owner/repo.git
        """
        try:
            # Handle HTTPS URLs
            if repo_url.startswith("https://github.com/"):
                path = repo_url.replace("https://github.com/", "")
                if path.endswith(".git"):
                    path = path[:-4]
                parts = path.split("/")
                if len(parts) >= 2:
                    return parts[0], parts[1]
            
            # Handle SSH URLs
            elif repo_url.startswith("git@github.com:"):
                path = repo_url.replace("git@github.com:", "")
                if path.endswith(".git"):
                    path = path[:-4]
                parts = path.split("/")
                if len(parts) >= 2:
                    return parts[0], parts[1]
            
            # Handle just owner/repo format
            elif "/" in repo_url and not repo_url.startswith("http"):
                parts = repo_url.split("/")
                if len(parts) >= 2:
                    return parts[0], parts[1]
            
            return None, None
            
        except Exception as e:
            logger.error(f"Error parsing repo URL: {str(e)}")
            return None, None
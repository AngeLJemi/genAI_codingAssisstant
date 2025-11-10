"""Documentation Agent - Generates documentation based on user preferences."""

from typing import Dict, List, Any, Optional
from datetime import datetime
import json

from .base_agent import BaseAgent, DocumentationResult


class DocumentationAgent(BaseAgent):
    """Agent responsible for generating documentation based on user preferences."""
    
    def __init__(self):
        super().__init__(
            name="documentation_agent",
            instructions="""
            You are an Expert Documentation Agent. Your job is to generate high-quality documentation based on code analysis and user preferences.
            
            Your responsibilities:
            1. Generate comprehensive README files
            2. Create API documentation from code
            3. Generate inline code comments and docstrings
            4. Create architectural documentation
            5. Generate usage examples and tutorials
            6. Create developer guides and setup instructions
            
            Documentation Standards:
            - Clear, concise, and well-structured
            - Include practical examples
            - Follow industry best practices
            - Maintain consistency in style and format
            - Include proper markdown formatting
            - Add diagrams and visual aids when helpful
            
            Adapt your output to user preferences:
            - Documentation style (Google, NumPy, Sphinx, JSDoc, etc.)
            - Level of detail (brief, standard, comprehensive)
            - Target audience (developers, end-users, maintainers)
            - Specific sections to include/exclude
            """,
            description="Generates comprehensive documentation based on code analysis and user preferences"
        )
    
    async def analyze(self, doc_request: Dict[str, Any]) -> DocumentationResult:
        """Generate documentation based on request parameters."""
        try:
            code_data = doc_request.get("code_data", {})
            preferences = doc_request.get("preferences", {})
            repository_info = doc_request.get("repository_info", {})
            
            # Generate different types of documentation
            readme_content = None
            api_docs = None
            inline_comments = []
            
            if preferences.get("generate_readme", True):
                readme_content = await self._generate_readme(code_data, repository_info, preferences)
            
            if preferences.get("include_api_docs", True):
                api_docs = await self._generate_api_documentation(code_data, preferences)
            
            if preferences.get("generate_inline_comments", False):
                inline_comments = await self._generate_inline_comments(code_data, preferences)
            
            # Calculate documentation coverage
            coverage = await self._calculate_documentation_coverage(code_data)
            
            return DocumentationResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=True,
                readme_content=readme_content,
                api_documentation=api_docs,
                inline_comments=inline_comments,
                documentation_coverage=coverage,
                metadata={
                    "preferences": preferences,
                    "repository_info": repository_info,
                    "generated_sections": {
                        "readme": readme_content is not None,
                        "api_docs": api_docs is not None,
                        "inline_comments": len(inline_comments) > 0
                    }
                }
            )
            
        except Exception as e:
            return DocumentationResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def _generate_readme(self, code_data: Dict, repo_info: Dict, preferences: Dict) -> str:
        """Generate comprehensive README.md content."""
        
        frameworks = code_data.get("frameworks", [])
        languages = code_data.get("languages", {})
        dependencies = code_data.get("dependencies", {})
        github_metadata = code_data.get("github_metadata", {})
        
        prompt = f"""
        Generate a comprehensive README.md file for this repository:
        
        Repository Information:
        - Name: {repo_info.get('name', 'Unknown')}
        - Description: {repo_info.get('description', github_metadata.get('description', 'No description available'))}
        - Languages: {', '.join(languages.keys())}
        - Frameworks: {', '.join(frameworks)}
        
        Technical Details:
        - Dependencies: {json.dumps(dependencies, indent=2)}
        - GitHub Stats: {json.dumps(github_metadata, indent=2)}
        
        User Preferences:
        - Style: {preferences.get('code_style', 'standard')}
        - Detail Level: {preferences.get('detail_level', 'standard')}
        - Target Audience: {preferences.get('target_audience', 'developers')}
        
        Include these sections:
        1. Project Title and Description
        2. Features and Highlights
        3. Installation Instructions
        4. Usage Examples
        5. API Reference (if applicable)
        6. Configuration Options
        7. Contributing Guidelines
        8. License Information
        9. Development Setup
        10. Testing Instructions
        
        Use proper markdown formatting with badges, code blocks, and clear structure.
        Make it professional and comprehensive but easy to read.
        """
        
        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        
        return response.text if hasattr(response, 'text') else str(response)
    
    async def _generate_api_documentation(self, code_data: Dict, preferences: Dict) -> str:
        """Generate API documentation from code analysis."""
        
        code_files = code_data.get("code_files", [])
        if not code_files:
            return "No code files available for API documentation."
        
        # Focus on main API files
        api_files = [f for f in code_files if any(keyword in f.lower() for keyword in ['api', 'controller', 'route', 'endpoint', 'service'])]
        
        prompt = f"""
        Generate API documentation based on the code analysis:
        
        Code Files Analyzed: {len(code_files)}
        API-related Files: {', '.join(api_files[:10])}
        
        Documentation Style: {preferences.get('code_style', 'standard')}
        
        Based on the repository structure and files, generate:
        1. API Overview and Base URL
        2. Authentication Methods
        3. Endpoint Documentation (if identifiable)
        4. Request/Response Examples
        5. Error Codes and Handling
        6. Rate Limiting Information
        7. SDK/Client Usage Examples
        
        Format as clear markdown with proper code blocks and examples.
        If specific endpoints cannot be determined from the file structure, provide a template structure.
        """
        
        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        
        return response.text if hasattr(response, 'text') else str(response)
    
    async def _generate_inline_comments(self, code_data: Dict, preferences: Dict) -> List[Dict[str, str]]:
        """Generate suggestions for inline code comments."""
        
        code_files = code_data.get("code_files", [])
        comments = []
        
        # Limit to first 5 files to avoid overwhelming the system
        for file_path in code_files[:5]:
            prompt = f"""
            Suggest inline comments and docstrings for this file: {file_path}
            
            Style: {preferences.get('code_style', 'google')}
            Language: Detect from file extension
            
            Provide suggestions for:
            1. Function/method docstrings
            2. Class documentation
            3. Complex code block comments
            4. Variable explanations
            5. Algorithm explanations
            
            Return JSON format:
            [
                {
                    "file_path": "path/to/file",
                    "line_number": 10,
                    "comment_type": "function_docstring|class_doc|inline_comment",
                    "suggested_comment": "The actual comment text",
                    "reason": "Why this comment is needed"
                }
            ]
            
            Return only valid JSON, no other text.
            """
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                file_comments = json.loads(response.text if hasattr(response, 'text') else str(response))
                if isinstance(file_comments, list):
                    comments.extend(file_comments)
            except json.JSONDecodeError:
                # Add fallback comment suggestion
                comments.append({
                    "file_path": file_path,
                    "line_number": 1,
                    "comment_type": "file_header",
                    "suggested_comment": f"Module documentation for {file_path}",
                    "reason": "File needs header documentation"
                })
        
        return comments
    
    async def _calculate_documentation_coverage(self, code_data: Dict) -> float:
        """Calculate documentation coverage score."""
        
        total_files = len(code_data.get("code_files", []))
        documented_files = len(code_data.get("documentation_files", []))
        
        if total_files == 0:
            return 0.0
        
        # Basic coverage calculation
        basic_coverage = (documented_files / total_files) * 100
        
        # Bonus points for key files
        key_files = code_data.get("key_files", [])
        readme_exists = any("readme" in f.lower() for f in key_files)
        
        coverage = basic_coverage
        if readme_exists:
            coverage += 20  # Bonus for README
        
        return min(coverage, 100.0)  # Cap at 100%
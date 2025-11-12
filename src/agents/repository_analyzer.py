"""Repository Analyzer Agent - Analyzes repository structure and creates baseline."""

import os
import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
import tempfile
import shutil

from git import Repo
from github import Github

from .base_agent import BaseAgent, AnalysisResult, RepositoryInfo

logger = logging.getLogger(__name__)


class RepositoryAnalyzerAgent(BaseAgent):
    """Agent responsible for analyzing repository structure and creating baseline fingerprint."""
    
    def __init__(self):
        super().__init__(
            name="repository_analyzer",
            instructions="""
            You are a Repository Analyzer Agent. Your job is to analyze GitHub repositories and create comprehensive baseline reports.
            
            Your responsibilities:
            1. Analyze repository structure and organization
            2. Identify programming languages, frameworks, and dependencies
            3. Assess code patterns and architectural decisions
            4. Create a detailed baseline fingerprint for future PR comparisons
            5. Identify key files, modules, and entry points
            
            Focus on:
            - Project structure and organization
            - Dependencies and package management files
            - Configuration files and settings
            - Documentation quality and coverage
            - Code architecture and patterns
            - Testing setup and coverage
            
            Provide structured analysis that will help other agents understand the codebase.
            """,
            description="Analyzes repository structure and creates baseline fingerprint"
        )
    
    async def analyze(self, local_folder_path: str) -> AnalysisResult:
        """Analyze LOCAL FOLDER directly - no Git cloning, no GitHub API calls."""
        
        try:
            folder_path = Path(local_folder_path)
            logger.info(f"🔍 Starting LOCAL FOLDER analysis for: {folder_path}")
            
            if not folder_path.exists():
                raise ValueError(f"Folder does not exist: {folder_path}")
            
            if not folder_path.is_dir():
                raise ValueError(f"Path is not a directory: {folder_path}")
            
            # Perform direct folder analysis
            logger.info(f"📁 Analyzing folder structure...")
            analysis_data = await self._analyze_local_folder_structure(folder_path)
            
            # Extract code files directly from local folder
            logger.info(f"📄 Extracting code files...")
            code_files_data = await self._extract_local_code_files(folder_path, analysis_data)
            
            # Combine analysis results (no GitHub data needed)
            combined_analysis = {
                **analysis_data,
                "code_files_data": code_files_data
            }
            
            logger.info(f"✅ LOCAL ANALYSIS COMPLETE")
            logger.info(f"   📁 Total files: {analysis_data.get('total_files', 0)}")
            logger.info(f"   💻 Code files: {code_files_data.get('file_count', 0)}")
            logger.info(f"   🔤 Languages: {list(analysis_data.get('languages', {}).keys())}")
            
            # Generate simple analysis report (no LLM needed for basic summary)
            analysis_report = self._generate_simple_analysis_report(combined_analysis, folder_path)
            
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=True,
                metadata={
                    "local_folder_path": str(folder_path),
                    "analysis_data": combined_analysis,
                    "analysis_report": analysis_report
                }
            )
                
        except Exception as e:
            logger.error(f"Local folder analysis failed: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def _analyze_local_folder_structure(self, folder_path: Path) -> Dict[str, Any]:
        """Analyze local folder structure directly."""
        analysis = {
            "total_files": 0,
            "code_files": [],
            "config_files": [],
            "documentation_files": [],
            "test_files": [],
            "languages": {},
            "frameworks": [],
            "dependencies": {},
            "directory_structure": {},
            "key_files": []
        }
        
        # Language extensions mapping
        language_extensions = {
            '.py': 'Python', '.js': 'JavaScript', '.ts': 'TypeScript', '.jsx': 'JavaScript',
            '.java': 'Java', '.cpp': 'C++', '.c': 'C', '.cs': 'C#', '.go': 'Go',
            '.rs': 'Rust', '.php': 'PHP', '.rb': 'Ruby', '.swift': 'Swift', 
            '.kt': 'Kotlin', '.scala': 'Scala', '.html': 'HTML', '.css': 'CSS',
            '.vue': 'Vue', '.svelte': 'Svelte', '.sql': 'SQL', '.sh': 'Shell'
        }
        
        # Walk through folder files
        for root, dirs, files in os.walk(folder_path):
            # Skip common non-code directories
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in [
                'node_modules', '__pycache__', 'build', 'dist', 'target', 'bin', 'obj',
                'venv', 'env', '.git', '.svn', 'coverage', 'logs'
            ]]
            
            for file in files:
                if file.startswith('.') and file not in ['.gitignore', '.env.example']:
                    continue
                    
                file_path = Path(root) / file
                relative_path = file_path.relative_to(folder_path)
                analysis["total_files"] += 1
                
                # Analyze by extension
                extension = file_path.suffix.lower()
                
                if extension in language_extensions:
                    lang = language_extensions[extension]
                    analysis["languages"][lang] = analysis["languages"].get(lang, 0) + 1
                    analysis["code_files"].append(str(relative_path))
                
                # Identify special files
                filename_lower = file.lower()
                if filename_lower in ['readme.md', 'readme.txt', 'readme.rst', 'changelog.md', 'license', 'contributing.md']:
                    analysis["documentation_files"].append(str(relative_path))
                    analysis["key_files"].append(str(relative_path))
                
                if filename_lower in ['package.json', 'requirements.txt', 'pom.xml', 'cargo.toml', 'go.mod', 'composer.json', 'Gemfile']:
                    analysis["config_files"].append(str(relative_path))
                    analysis["key_files"].append(str(relative_path))
                    # Parse dependencies
                    await self._parse_local_dependencies(file_path, analysis)
                
                if 'test' in filename_lower or '/test' in str(relative_path).lower() or filename_lower.startswith('test_'):
                    analysis["test_files"].append(str(relative_path))
        
        # Detect frameworks from local files
        analysis["frameworks"] = await self._detect_local_frameworks(folder_path, analysis)
        
        return analysis
    
    async def _extract_local_code_files(self, folder_path: Path, analysis_data: Dict) -> Dict[str, Any]:
        """Extract code files directly from local folder."""
        code_files_data = {
            "files": [],
            "total_size_bytes": 0,
            "file_count": 0
        }
        
        try:
            code_files = analysis_data.get("code_files", [])
            
            # Reasonable limits to avoid overwhelming the system
            max_files = 100
            max_file_size = 500 * 1024  # 500KB max per file
            
            for file_path_str in code_files[:max_files]:
                full_path = folder_path / file_path_str
                
                if full_path.exists() and full_path.is_file():
                    try:
                        # Check file size
                        file_size = full_path.stat().st_size
                        if file_size > max_file_size:
                            logger.info(f"Skipping large file: {file_path_str} ({file_size} bytes)")
                            continue
                            
                        # Read file content
                        with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            
                        code_files_data["files"].append({
                            "path": str(file_path_str),
                            "content": content,
                            "size_bytes": file_size,
                            "language": self._detect_file_language(file_path_str),
                            "lines": len(content.splitlines())
                        })
                        
                        code_files_data["total_size_bytes"] += file_size
                        code_files_data["file_count"] += 1
                        
                    except Exception as e:
                        logger.error(f"Error reading file {file_path_str}: {str(e)}")
                        continue
            
            logger.info(f"✅ Extracted {code_files_data['file_count']} code files from local folder")
            
        except Exception as e:
            logger.error(f"Error extracting local code files: {str(e)}")
        
        return code_files_data
    
    async def _parse_local_dependencies(self, file_path: Path, analysis: Dict[str, Any]) -> None:
        """Parse dependency files from local folder."""
        try:
            if file_path.name == "package.json":
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    analysis["dependencies"]["npm"] = {
                        "dependencies": data.get("dependencies", {}),
                        "devDependencies": data.get("devDependencies", {})
                    }
            elif file_path.name == "requirements.txt":
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = [line.strip() for line in f.readlines() if line.strip() and not line.startswith('#')]
                    analysis["dependencies"]["pip"] = lines
            elif file_path.name == "pom.xml":
                analysis["dependencies"]["maven"] = "Maven project detected"
            elif file_path.name == "cargo.toml":
                analysis["dependencies"]["cargo"] = "Rust project detected"
        except Exception:
            pass  # Ignore parsing errors
    
    async def _detect_local_frameworks(self, folder_path: Path, analysis: Dict[str, Any]) -> List[str]:
        """Detect frameworks from local files."""
        frameworks = []
        
        # Check for framework indicators in package.json
        if "JavaScript" in analysis["languages"] or "TypeScript" in analysis["languages"]:
            package_json = folder_path / "package.json"
            if package_json.exists():
                try:
                    with open(package_json, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                        
                        if "react" in deps: frameworks.append("React")
                        if "vue" in deps: frameworks.append("Vue.js")
                        if "angular" in deps or "@angular/core" in deps: frameworks.append("Angular")
                        if "next" in deps: frameworks.append("Next.js")
                        if "express" in deps: frameworks.append("Express.js")
                        if "nuxt" in deps: frameworks.append("Nuxt.js")
                except Exception:
                    pass
        
        # Check for Python frameworks
        if "Python" in analysis["languages"]:
            requirements_file = folder_path / "requirements.txt"
            if requirements_file.exists():
                try:
                    with open(requirements_file, 'r', encoding='utf-8') as f:
                        content = f.read().lower()
                        if "django" in content: frameworks.append("Django")
                        if "flask" in content: frameworks.append("Flask")
                        if "fastapi" in content: frameworks.append("FastAPI")
                        if "tensorflow" in content: frameworks.append("TensorFlow")
                        if "pytorch" in content: frameworks.append("PyTorch")
                        if "pandas" in content: frameworks.append("Pandas")
                except Exception:
                    pass
            
            # Check for common Python files
            if (folder_path / "manage.py").exists(): frameworks.append("Django")
            if (folder_path / "app.py").exists(): frameworks.append("Flask/FastAPI")
        
        return frameworks
    
    def _generate_simple_analysis_report(self, analysis_data: Dict, folder_path: Path) -> str:
        """Generate a simple analysis report without LLM."""
        code_files_data = analysis_data.get("code_files_data", {})
        
        report = f"""
LOCAL FOLDER ANALYSIS REPORT
============================

Folder: {folder_path}
Analysis Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

SUMMARY:
--------
- Total Files: {analysis_data.get('total_files', 0)}
- Code Files: {code_files_data.get('file_count', 0)}
- Total Code Size: {code_files_data.get('total_size_bytes', 0):,} bytes

LANGUAGES DETECTED:
------------------
"""
        
        languages = analysis_data.get("languages", {})
        for lang, count in sorted(languages.items(), key=lambda x: x[1], reverse=True):
            report += f"- {lang}: {count} files\n"
        
        frameworks = analysis_data.get("frameworks", [])
        if frameworks:
            report += f"\nFRAMEWORKS/LIBRARIES:\n"
            report += f"---------------------\n"
            for framework in frameworks:
                report += f"- {framework}\n"
        
        report += f"\nREADY FOR CODE REVIEW: {code_files_data.get('file_count', 0)} files extracted and ready for analysis."
        
        return report

    async def analyze_single_file(self, file_path: str) -> AnalysisResult:
        """Analyze a single local file."""
        try:
            from pathlib import Path
            
            file_path_obj = Path(file_path)
            if not file_path_obj.exists() or not file_path_obj.is_file():
                raise ValueError(f"File does not exist: {file_path}")
            
            logger.info(f"🔍 Analyzing single file: {file_path}")
            
            # Read file content
            try:
                with open(file_path_obj, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
            except Exception as e:
                logger.error(f"Error reading file {file_path}: {str(e)}")
                raise
            
            # Analyze file
            file_size = file_path_obj.stat().st_size
            lines = content.splitlines()
            language = self._detect_file_language(str(file_path_obj))
            
            # Create analysis data
            analysis_data = {
                "total_files": 1,
                "code_files": [str(file_path_obj.name)],
                "languages": {language: 1},
                "frameworks": [],
                "total_lines": len(lines),
                "file_size_bytes": file_size,
                "code_files_data": {
                    "files": [{
                        "path": str(file_path_obj.name),
                        "content": content,
                        "size_bytes": file_size,
                        "language": language,
                        "lines": len(lines)
                    }],
                    "total_size_bytes": file_size,
                    "file_count": 1
                }
            }
            
            logger.info(f"✅ Successfully analyzed file: {len(lines)} lines, {file_size} bytes")
            
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=True,
                metadata={
                    "analysis_data": analysis_data,
                    "file_path": str(file_path_obj.absolute()),
                    "total_lines": len(lines),
                    "file_size": file_size,
                    "language": language
                }
            )
            
        except Exception as e:
            logger.error(f"Single file analysis error: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )

    def _detect_file_language(self, file_path: str) -> str:
        """Detect programming language from file extension."""
        extension = Path(file_path).suffix.lower()
        language_map = {
            '.py': 'Python', '.js': 'JavaScript', '.ts': 'TypeScript', '.jsx': 'JavaScript',
            '.java': 'Java', '.cpp': 'C++', '.c': 'C', '.cs': 'C#', '.go': 'Go',
            '.rs': 'Rust', '.php': 'PHP', '.rb': 'Ruby', '.swift': 'Swift', 
            '.kt': 'Kotlin', '.scala': 'Scala', '.html': 'HTML', '.css': 'CSS',
            '.vue': 'Vue', '.svelte': 'Svelte', '.sql': 'SQL', '.sh': 'Shell'
        }
        return language_map.get(extension, 'Unknown')

    async def _clone_repository(self, repo_info: RepositoryInfo) -> Optional[Path]:
        """Clone repository for analysis with timeout protection."""
        try:
            # Create temporary directory
            temp_dir = Path(tempfile.mkdtemp())
            clone_path = temp_dir / repo_info.name
            
            logger.info(f"Cloning repository {repo_info.url} to {clone_path}")
            
            # Clone repository with shallow clone for speed and timeout
            import subprocess
            
            try:
                logger.info(f"Starting git clone with 5 minute timeout...")
                
                # Use shallow clone to limit size with cross-platform timeout
                result = subprocess.run([
                    'git', 'clone', '--depth', '1', '--single-branch',
                    str(repo_info.url), str(clone_path)
                ], capture_output=True, text=True, timeout=300)  # 5 minutes timeout
                
                if result.returncode == 0:
                    logger.info("Repository cloned successfully")
                    return clone_path
                else:
                    logger.error(f"Git clone failed: {result.stderr}")
                    return None
                    
            except subprocess.TimeoutExpired:
                logger.error("Repository clone timeout - repository too large or network issues")
                return None
            except Exception as e:
                logger.error(f"Clone error: {str(e)}")
                return None
                
        except Exception as e:
            logger.error(f"Error setting up repository clone: {str(e)}")
            return None
    
    async def _cleanup_repository(self, repo_path: Path) -> None:
        """Clean up cloned repository."""
        try:
            if repo_path and repo_path.exists():
                shutil.rmtree(repo_path.parent)  # Remove entire temp directory
                logger.info(f"Cleaned up repository: {repo_path}")
        except Exception as e:
            logger.error(f"Error cleaning up repository: {str(e)}")
    
    async def _extract_code_files(self, repo_path: Path, analysis_data: Dict) -> Dict[str, Any]:
        """Extract actual code file contents for detailed analysis."""
        code_files_data = {
            "files": [],
            "total_size_bytes": 0,
            "file_count": 0
        }
        
        try:
            # Get list of code files from analysis
            code_files = analysis_data.get("code_files", [])
            
            # Limit to reasonable number of files to avoid overwhelming the system
            max_files = 50
            max_file_size = 100 * 1024  # 100KB max per file
            
            for file_path in code_files[:max_files]:
                full_path = repo_path / file_path
                
                if full_path.exists() and full_path.is_file():
                    try:
                        # Check file size
                        file_size = full_path.stat().st_size
                        if file_size > max_file_size:
                            logger.info(f"Skipping large file: {file_path} ({file_size} bytes)")
                            continue
                            
                        # Read file content
                        with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            
                        code_files_data["files"].append({
                            "path": str(file_path),
                            "content": content,
                            "size_bytes": file_size,
                            "language": self._detect_file_language(file_path),
                            "lines": len(content.splitlines())
                        })
                        
                        code_files_data["total_size_bytes"] += file_size
                        code_files_data["file_count"] += 1
                        
                    except Exception as e:
                        logger.error(f"Error reading file {file_path}: {str(e)}")
                        continue
            
            logger.info(f"Extracted {code_files_data['file_count']} code files for analysis")
            
        except Exception as e:
            logger.error(f"Error extracting code files: {str(e)}")
        
        return code_files_data
    
    def _detect_file_language(self, file_path: str) -> str:
        """Detect programming language from file extension."""
        extension_map = {
            '.py': 'Python',
            '.js': 'JavaScript', 
            '.ts': 'TypeScript',
            '.java': 'Java',
            '.cs': 'C#',
            '.cpp': 'C++',
            '.c': 'C',
            '.go': 'Go',
            '.rs': 'Rust',
            '.rb': 'Ruby',
            '.php': 'PHP',
            '.swift': 'Swift',
            '.kt': 'Kotlin',
            '.scala': 'Scala',
            '.sh': 'Shell',
            '.ps1': 'PowerShell',
            '.sql': 'SQL',
            '.html': 'HTML',
            '.css': 'CSS',
            '.json': 'JSON',
            '.yaml': 'YAML',
            '.yml': 'YAML',
            '.xml': 'XML',
            '.md': 'Markdown'
        }
        
        path_obj = Path(file_path)
        extension = path_obj.suffix.lower()
        return extension_map.get(extension, 'Unknown')
    
    async def _analyze_repository_structure(self, repo_path: Path, repo_info: RepositoryInfo) -> Dict[str, Any]:
        """Analyze the repository structure and extract metadata."""
        analysis = {
            "total_files": 0,
            "code_files": [],
            "config_files": [],
            "documentation_files": [],
            "test_files": [],
            "languages": {},
            "frameworks": [],
            "dependencies": {},
            "directory_structure": {},
            "key_files": []
        }
        
        # File extensions to language mapping
        language_extensions = {
            '.py': 'Python',
            '.js': 'JavaScript',
            '.ts': 'TypeScript',
            '.java': 'Java',
            '.cpp': 'C++',
            '.c': 'C',
            '.cs': 'C#',
            '.go': 'Go',
            '.rs': 'Rust',
            '.php': 'PHP',
            '.rb': 'Ruby',
            '.swift': 'Swift',
            '.kt': 'Kotlin'
        }
        
        # Walk through repository files
        for root, dirs, files in os.walk(repo_path):
            # Skip hidden directories and common build/cache dirs
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__', 'build', 'dist']]
            
            for file in files:
                if file.startswith('.'):
                    continue
                    
                file_path = Path(root) / file
                relative_path = file_path.relative_to(repo_path)
                analysis["total_files"] += 1
                
                # Analyze by extension
                extension = file_path.suffix.lower()
                
                if extension in language_extensions:
                    lang = language_extensions[extension]
                    analysis["languages"][lang] = analysis["languages"].get(lang, 0) + 1
                    analysis["code_files"].append(str(relative_path))
                
                # Identify special files
                filename_lower = file.lower()
                if filename_lower in ['readme.md', 'readme.txt', 'readme.rst', 'changelog.md', 'license']:
                    analysis["documentation_files"].append(str(relative_path))
                    analysis["key_files"].append(str(relative_path))
                
                if filename_lower in ['package.json', 'requirements.txt', 'pom.xml', 'cargo.toml', 'go.mod']:
                    analysis["config_files"].append(str(relative_path))
                    analysis["key_files"].append(str(relative_path))
                    # Parse dependencies
                    await self._parse_dependencies(file_path, analysis)
                
                if 'test' in filename_lower or '/test' in str(relative_path).lower():
                    analysis["test_files"].append(str(relative_path))
        
        # Detect frameworks
        analysis["frameworks"] = await self._detect_frameworks(repo_path, analysis)
        
        return analysis
    
    async def _create_mock_analysis_data(self, repo_info: RepositoryInfo, github_data: Dict) -> Dict[str, Any]:
        """Create realistic mock analysis data based on GitHub API data when not cloning."""
        # Extract language info from GitHub metadata
        github_meta = github_data.get("github_metadata", {})
        primary_language = github_meta.get("language", "Unknown")
        repo_size = github_meta.get("size_kb", 1000)
        stars = github_meta.get("stars", 0)
        
        # Estimate file counts based on repo size and popularity
        estimated_files = min(max(repo_size // 10, 50), 2000)  # Reasonable range
        
        # Create realistic mock analysis structure
        analysis = {
            "total_files": estimated_files,
            "code_files": self._generate_mock_code_files(primary_language, estimated_files),
            "config_files": self._generate_config_files(primary_language),
            "documentation_files": ["README.md", "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE"],
            "test_files": self._generate_test_files(primary_language),
            "languages": self._generate_language_distribution(primary_language, repo_info.name),
            "frameworks": self._detect_frameworks_from_language(primary_language),
            "dependencies": self._estimate_dependencies(primary_language),
            "directory_structure": self._generate_directory_structure(primary_language),
            "key_files": self._identify_key_files(primary_language)
        }
        
        logger.info(f"Generated mock analysis: {estimated_files} files, primary language: {primary_language}")
        return analysis
    
    def _get_extension(self, language: str) -> str:
        """Get file extension for a programming language."""
        ext_map = {
            "Python": "py", "JavaScript": "js", "TypeScript": "ts", 
            "Java": "java", "C#": "cs", "C++": "cpp", "Go": "go", 
            "Rust": "rs", "Ruby": "rb", "PHP": "php"
        }
        return ext_map.get(language, "txt")
    
    def _generate_mock_code_files(self, language: str, total_files: int) -> List[str]:
        """Generate realistic code file paths."""
        code_files = []
        ext = self._get_extension(language)
        
        # Generate some realistic file paths based on language
        if language == "C#":
            code_files = [
                f"src/SemanticKernel/Core/Kernel.{ext}",
                f"src/SemanticKernel/Functions/KernelFunction.{ext}",
                f"src/SemanticKernel/Connectors/OpenAI/OpenAIClient.{ext}",
                f"src/SemanticKernel/Memory/MemoryStore.{ext}",
                f"src/SemanticKernel/Planning/Planner.{ext}",
            ]
        elif language == "Python":
            code_files = [
                f"semantic_kernel/kernel.{ext}",
                f"semantic_kernel/functions/kernel_function.{ext}",
                f"semantic_kernel/connectors/ai/open_ai/services/open_ai_chat_completion.{ext}",
                f"semantic_kernel/memory/memory_store.{ext}",
            ]
        elif language == "JavaScript" or language == "TypeScript":
            code_files = [
                f"packages/semantickernel/src/kernel.{ext}",
                f"packages/semantickernel/src/functions/kernelFunction.{ext}",
                f"packages/semantickernel/src/connectors/ai/openai/openAIChatCompletion.{ext}",
            ]
        else:
            # Generic files
            code_files = [f"src/main.{ext}", f"src/lib/core.{ext}", f"src/utils/helpers.{ext}"]
        
        return code_files[:min(len(code_files), max(5, total_files // 20))]
    
    def _generate_config_files(self, language: str) -> List[str]:
        """Generate realistic configuration files."""
        if language == "C#":
            return ["global.json", "Directory.Build.props", "nuget.config", ".gitignore", ".editorconfig"]
        elif language == "Python":
            return ["requirements.txt", "setup.py", "pyproject.toml", "pytest.ini", ".gitignore"]
        elif language == "JavaScript" or language == "TypeScript":
            return ["package.json", "tsconfig.json", "webpack.config.js", ".gitignore", ".npmrc"]
        else:
            return [".gitignore", "Makefile", "config.yml"]
    
    def _generate_test_files(self, language: str) -> List[str]:
        """Generate realistic test file paths."""
        ext = self._get_extension(language)
        if language == "C#":
            return [f"tests/SemanticKernel.UnitTests/Core/KernelTests.{ext}", 
                   f"tests/SemanticKernel.IntegrationTests/Connectors/OpenAITests.{ext}"]
        elif language == "Python":
            return [f"tests/unit/test_kernel.{ext}", f"tests/integration/test_openai_connector.{ext}"]
        else:
            return [f"tests/test_main.{ext}", f"tests/integration/test_api.{ext}"]
    
    def _generate_language_distribution(self, primary_language: str, repo_name: str) -> Dict[str, int]:
        """Generate realistic language distribution."""
        if "kernel" in repo_name.lower():
            # AI/ML projects tend to have multiple languages
            if primary_language == "C#":
                return {"C#": 450, "Python": 120, "TypeScript": 80, "Markdown": 25, "JSON": 15}
            elif primary_language == "Python":
                return {"Python": 380, "Jupyter Notebook": 95, "JavaScript": 45, "Markdown": 30, "YAML": 12}
        
        # Default distribution
        base_count = 400
        return {
            primary_language: base_count,
            "Markdown": 35,
            "JSON": 20,
            "YAML": 15,
            "Shell": 8
        }
    
    def _estimate_dependencies(self, language: str) -> Dict[str, Any]:
        """Estimate dependencies based on language."""
        if language == "C#":
            return {
                "Microsoft.Extensions.DependencyInjection": "7.0.0",
                "Microsoft.Extensions.Logging": "7.0.0",
                "System.Text.Json": "7.0.0",
                "Azure.AI.OpenAI": "1.0.0"
            }
        elif language == "Python":
            return {
                "openai": "1.3.0",
                "pydantic": "2.4.0",
                "aiohttp": "3.8.0",
                "numpy": "1.24.0"
            }
        return {}
    
    def _generate_directory_structure(self, language: str) -> Dict[str, List[str]]:
        """Generate realistic directory structure."""
        if language == "C#":
            return {
                "src": ["SemanticKernel", "Connectors", "Extensions"],
                "tests": ["UnitTests", "IntegrationTests", "Samples"],
                "docs": ["architecture", "samples", "api-reference"],
                "samples": ["notebooks", "apps", "plugins"]
            }
        elif language == "Python":
            return {
                "semantic_kernel": ["connectors", "functions", "memory", "planning"],
                "tests": ["unit", "integration", "e2e"],
                "docs": ["source", "samples"],
                "samples": ["getting_started", "advanced"]
            }
        return {"src": ["core", "utils"], "tests": ["unit", "integration"], "docs": ["guides"]}
    
    def _identify_key_files(self, language: str) -> List[str]:
        """Identify key files based on language and project type."""
        common_files = ["README.md", "LICENSE", ".gitignore"]
        if language == "C#":
            return common_files + ["global.json", "Directory.Build.props", "SemanticKernel.sln"]
        elif language == "Python":
            return common_files + ["setup.py", "requirements.txt", "pyproject.toml"]
        elif language == "JavaScript" or language == "TypeScript":
            return common_files + ["package.json", "tsconfig.json"]
        return common_files
    
    def _detect_frameworks_from_language(self, language: str) -> List[str]:
        """Detect likely frameworks based on primary language."""
        framework_map = {
            "Python": ["Semantic Kernel", "OpenAI", "Pydantic", "AsyncIO"],
            "JavaScript": ["React", "Express.js", "Node.js"],
            "TypeScript": ["Angular", "Next.js", "NestJS"],
            "Java": ["Spring Boot", "Maven"],
            "C#": ["Semantic Kernel", ".NET 7", "ASP.NET Core", "Microsoft.Extensions"],
            "Go": ["Gin", "Echo"],
            "Rust": ["Actix", "Rocket"]
        }
        return framework_map.get(language, [])
    
    async def _get_github_metadata(self, repo_info: RepositoryInfo) -> Dict[str, Any]:
        """Get additional metadata from GitHub API."""
        try:
            github = Github(self.settings.github_token)
            repo = github.get_repo(f"{repo_info.owner}/{repo_info.name}")
            
            return {
                "github_metadata": {
                    "stars": repo.stargazers_count,
                    "forks": repo.forks_count,
                    "issues": repo.open_issues_count,
                    "created_at": repo.created_at.isoformat() if repo.created_at else None,
                    "updated_at": repo.updated_at.isoformat() if repo.updated_at else None,
                    "language": repo.language,
                    "topics": repo.get_topics(),
                    "license": repo.license.key if repo.license else None,
                    "default_branch": repo.default_branch,
                    "size_kb": repo.size
                }
            }
        except Exception as e:
            return {"github_metadata": {"error": str(e)}}
    
    async def _parse_dependencies(self, file_path: Path, analysis: Dict[str, Any]) -> None:
        """Parse dependency files to extract package information."""
        try:
            if file_path.name == "package.json":
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    analysis["dependencies"]["npm"] = {
                        "dependencies": data.get("dependencies", {}),
                        "devDependencies": data.get("devDependencies", {})
                    }
            elif file_path.name == "requirements.txt":
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = [line.strip() for line in f.readlines() if line.strip() and not line.startswith('#')]
                    analysis["dependencies"]["pip"] = lines
        except Exception:
            pass  # Ignore parsing errors
    
    async def _detect_frameworks(self, repo_path: Path, analysis: Dict[str, Any]) -> List[str]:
        """Detect frameworks and libraries used in the project."""
        frameworks = []
        
        # Check for framework indicators
        if "JavaScript" in analysis["languages"] or "TypeScript" in analysis["languages"]:
            package_json = repo_path / "package.json"
            if package_json.exists():
                try:
                    with open(package_json, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                        
                        if "react" in deps:
                            frameworks.append("React")
                        if "vue" in deps:
                            frameworks.append("Vue.js")
                        if "angular" in deps or "@angular/core" in deps:
                            frameworks.append("Angular")
                        if "next" in deps:
                            frameworks.append("Next.js")
                        if "express" in deps:
                            frameworks.append("Express.js")
                except Exception:
                    pass
        
        if "Python" in analysis["languages"]:
            requirements_file = repo_path / "requirements.txt"
            if requirements_file.exists():
                try:
                    with open(requirements_file, 'r', encoding='utf-8') as f:
                        content = f.read().lower()
                        if "django" in content:
                            frameworks.append("Django")
                        if "flask" in content:
                            frameworks.append("Flask")
                        if "fastapi" in content:
                            frameworks.append("FastAPI")
                        if "tensorflow" in content:
                            frameworks.append("TensorFlow")
                        if "pytorch" in content:
                            frameworks.append("PyTorch")
                except Exception:
                    pass
        
        return frameworks
    
    async def _generate_analysis_report(self, analysis_data: Dict[str, Any]) -> str:
        """Generate comprehensive analysis report using LLM."""
        prompt = f"""
        Based on the repository analysis data below, generate a comprehensive baseline report:
        
        Repository Analysis Data:
        {json.dumps(analysis_data, indent=2, default=str)}
        
        Please provide:
        1. Executive Summary of the repository
        2. Technical Architecture Overview
        3. Key Components and Modules
        4. Dependencies and Technology Stack
        5. Code Organization and Patterns
        6. Areas of Focus for Future Code Reviews
        7. Potential Security and Performance Considerations
        
        Format as structured markdown for easy reading.
        """
        
        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        
        return response.text if hasattr(response, 'text') else str(response)
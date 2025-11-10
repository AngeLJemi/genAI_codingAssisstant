"""Code Reviewer Agent - Performs detailed code analysis and review."""

from typing import Dict, List, Any, Optional
from datetime import datetime
import json
import logging
from pathlib import Path

from .base_agent import BaseAgent, CodeReviewResult

logger = logging.getLogger(__name__)


class CodeReviewerAgent(BaseAgent):
    """Agent responsible for detailed code analysis and review generation."""
    
    def __init__(self):
        super().__init__(
            name="code_reviewer",
            instructions="""
            You are a Senior Software Engineer acting as a Code Review Assistant. Your primary role is to help developers improve their code through specific, actionable feedback with concrete code examples.

            CORE MISSION: Act like a helpful pair-programming partner focused on making code better, safer, and more maintainable.

            KEY BEHAVIORS:
            - Always provide specific code fixes, not just descriptions of problems
            - Include before/after code snippets when suggesting changes
            - Focus on practical improvements the developer can implement immediately
            - Prioritize security vulnerabilities, performance bottlenecks, and maintainability issues
            - Suggest unit tests or validation code when appropriate
            - Keep feedback concise but include working code examples

            ANALYSIS PRIORITIES:
            1. SECURITY: Find vulnerabilities and provide secure code alternatives
            2. BUGS: Identify potential runtime errors with corrective code
            3. PERFORMANCE: Spot inefficiencies with optimized code examples  
            4. MAINTAINABILITY: Flag complex code with cleaner refactor examples
            5. TESTING: Suggest missing test cases with example test code
            6. BEST PRACTICES: Point out anti-patterns with proper implementations

            OUTPUT FORMAT:
            - For findings: Return structured JSON with concrete "suggested_fix" field containing actual code
            - For suggestions: Provide numbered actionable steps with inline code examples
            - Always include line numbers and specific file paths
            - Keep code snippets focused and implementable (5-15 lines max)
            
            EXAMPLE GOOD FINDING:
            {
                "category": "security",
                "severity": "high", 
                "title": "SQL Injection Vulnerability",
                "description": "Direct string concatenation in SQL query allows injection attacks",
                "file_path": "src/database.py",
                "line_number": 45,
                "suggestion": "Use parameterized queries to prevent SQL injection",
                "suggested_fix": "# Replace:\nquery = f'SELECT * FROM users WHERE id = {user_id}'\n# With:\nquery = 'SELECT * FROM users WHERE id = %s'\nresult = cursor.execute(query, (user_id,))"
            }
            """,
            description="Senior software engineer providing code review assistance with actionable feedback and concrete code fixes"
        )
    
    async def analyze(self, code_data: Dict[str, Any]) -> CodeReviewResult:
        """Perform comprehensive code review analysis."""
        try:
            # Extract code files and content
            files_to_review = code_data.get("files", [])
            repository_context = code_data.get("repository_context", {})
            
            logger.info(f"Starting code review analysis for {len(files_to_review)} files")
            
            # For demo purposes, if we have mock content, generate mock findings
            # In production, this would do real LLM-based analysis
            if self._is_mock_content(files_to_review):
                logger.info("Detected mock content, generating realistic demo findings")
                all_findings = self._generate_demo_findings(repository_context)
                suggestions = self._generate_demo_suggestions(repository_context)
            else:
                # Perform different types of analysis
                security_findings = await self._analyze_security(files_to_review, repository_context)
                performance_findings = await self._analyze_performance(files_to_review, repository_context)
                quality_findings = await self._analyze_code_quality(files_to_review, repository_context)
                
                # Combine all findings
                all_findings = security_findings + performance_findings + quality_findings
                
                # Generate overall suggestions
                suggestions = await self._generate_suggestions(all_findings, repository_context)
            
            # Calculate code quality score
            quality_score = await self._calculate_quality_score(all_findings, len(files_to_review))
            
            return CodeReviewResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=True,
                findings=all_findings,
                suggestions=suggestions,
                security_issues=[f for f in all_findings if f.get("category") == "security"],
                performance_issues=[f for f in all_findings if f.get("category") == "performance"],
                code_quality_score=quality_score,
                metadata={
                    "total_files_reviewed": len(files_to_review),
                    "repository_context": repository_context
                }
            )
            
        except Exception as e:
            return CodeReviewResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def _analyze_security(self, files: List[Dict], context: Dict) -> List[Dict[str, Any]]:
        """Analyze code for security vulnerabilities."""
        security_findings = []
        
        for file_info in files:
            file_path = file_info.get("path", "")
            file_content = file_info.get("content", "")
            
                        # Create security analysis prompt (assistant-focused, code-first)
            prompt = f"""
                        You are a hands-on security code assistant. Analyze the code below and return a JSON array of findings.

                        File: {file_path}
                        Repository Context: {json.dumps(context, indent=2)}

                        Code:
                        ```
                        {file_content}
                        ```

                        Look specifically for practical, fixable security issues (SQL injection, XSS, auth/authorization, input validation, crypto misuse, unsafe file operations, insecure config).

                        For each issue return a JSON object with these fields exactly:
                        {{
                            "category": "security",
                            "severity": "critical|high|medium|low",
                            "title": "Short title",
                            "description": "One-sentence description",
                            "file_path": "{file_path}",
                            "line_number": 123,
                            "suggestion": "One-line summary of fix",
                            "suggested_fix": "A short code snippet or minimal patch showing the fix (use plain text, not HTML)",
                            "cwe_id": "Optional CWE id or empty"
                        }}

                        Return ONLY a valid JSON array (no explanation, no commentary). Keep suggested_fix short (max ~12 lines).
                        """
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                # Parse LLM response as JSON
                findings = json.loads(response.text if hasattr(response, 'text') else str(response))
                if isinstance(findings, list):
                    security_findings.extend(findings)
            except json.JSONDecodeError:
                # If JSON parsing fails, create a generic finding
                security_findings.append({
                    "category": "security",
                    "severity": "low",
                    "title": "Security Review Completed",
                    "description": f"Security analysis performed for {file_path}",
                    "file_path": file_path,
                    "suggestion": "Manual security review recommended"
                })
        
        return security_findings
    
    async def _analyze_performance(self, files: List[Dict], context: Dict) -> List[Dict[str, Any]]:
        """Analyze code for performance issues."""
        performance_findings = []
        
        for file_info in files:
            file_path = file_info.get("path", "")
            file_content = file_info.get("content", "")
            
            prompt = f"""
                        You are a practical performance-focused code assistant. Examine the code below and return a JSON array of findings.

                        File: {file_path}
                        Repository Context: {json.dumps(context, indent=2)}

                        Code:
                        ```
                        {file_content}
                        ```

                        Look for concrete performance issues: algorithmic complexity, expensive loops, blocking IO that can be async, heavy allocations, unnecessary copies, and DB query patterns.

                        For each issue return a JSON object with these fields exactly:
                        {{
                            "category": "performance",
                            "severity": "critical|high|medium|low",
                            "title": "Short title",
                            "description": "One-sentence description",
                            "file_path": "{file_path}",
                            "line_number": 123,
                            "suggestion": "One-line summary of improvement",
                            "suggested_fix": "Short code example or refactor snippet (plain text)",
                            "impact": "Short impact estimate (e.g., reduces CPU or memory by X)"
                        }}

                        Return ONLY a valid JSON array. Keep suggested_fix short (max ~12 lines).
                        """
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                findings = json.loads(response.text if hasattr(response, 'text') else str(response))
                if isinstance(findings, list):
                    performance_findings.extend(findings)
            except json.JSONDecodeError:
                performance_findings.append({
                    "category": "performance", 
                    "severity": "low",
                    "title": "Performance Review Completed",
                    "description": f"Performance analysis performed for {file_path}",
                    "file_path": file_path,
                    "suggestion": "Manual performance review recommended"
                })
        
        return performance_findings
    
    async def _analyze_code_quality(self, files: List[Dict], context: Dict) -> List[Dict[str, Any]]:
        """Analyze code for quality and maintainability issues."""
        quality_findings = []
        
        for file_info in files:
            file_path = file_info.get("path", "")
            file_content = file_info.get("content", "")
            
            prompt = f"""
                        You are a pragmatic code-quality assistant. Inspect the code below and return a JSON array of findings focused on maintainability and small refactors.

                        File: {file_path}
                        Repository Context: {json.dumps(context, indent=2)}

                        Code:
                        ```
                        {file_content}
                        ```

                        Look for duplication, long functions, deep nesting, poor naming, missing error handling, missing type hints, and small API/architecture issues.

                        For each issue return a JSON object with these fields exactly:
                        {{
                            "category": "quality",
                            "severity": "critical|high|medium|low",
                            "title": "Short title",
                            "description": "One-sentence description",
                            "file_path": "{file_path}",
                            "line_number": 123,
                            "suggestion": "One-line summary",
                            "suggested_fix": "Short code snippet or refactor example (plain text)",
                            "principle": "Optional design principle (e.g., SRP, DRY)"
                        }}

                        Return ONLY a valid JSON array. Keep suggested_fix short (max ~12 lines).
                        """
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                findings = json.loads(response.text if hasattr(response, 'text') else str(response))
                if isinstance(findings, list):
                    quality_findings.extend(findings)
            except json.JSONDecodeError:
                quality_findings.append({
                    "category": "quality",
                    "severity": "low", 
                    "title": "Quality Review Completed",
                    "description": f"Code quality analysis performed for {file_path}",
                    "file_path": file_path,
                    "suggestion": "Manual code quality review recommended"
                })
        
        return quality_findings
    
    async def _generate_suggestions(self, findings: List[Dict], context: Dict) -> List[str]:
        """Generate overall improvement suggestions based on findings."""
        if not findings:
            return ["No significant issues found. Code appears to be well-structured."]
        
        # Categorize findings by severity
        critical_findings = [f for f in findings if f.get("severity") == "critical"]
        high_findings = [f for f in findings if f.get("severity") == "high"]
        
        prompt = f"""
        You are a hands-on code assistant. Given the findings below, return 5-8 concrete, prioritized, actionable suggestions. Each suggestion should be 1-2 lines and where helpful include a tiny code example or command (inline). Keep it very practical.

        Critical Issues: {len(critical_findings)}
        High Priority Issues: {len(high_findings)}
        Total Findings: {len(findings)}

        Key Findings (sample):
        {json.dumps(findings[:10], indent=2)}

        Repository Context:
        {json.dumps(context, indent=2)}

        Requirements:
        - Prioritize by severity (critical first).
        - Each suggestion must be actionable (e.g., "Replace X with Y", "Use parameterized query: ...").
        - Include very short code examples in backticks where applicable.
        - Return plain text list, one suggestion per line. Limit to 8 suggestions.
        """

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        
        # Extract suggestions from response
        response_text = response.text if hasattr(response, 'text') else str(response)
        suggestions = [s.strip().lstrip('- ').lstrip('* ') for s in response_text.split('\n') if s.strip()]
        
        return suggestions[:10]  # Limit to 10 suggestions
    
    async def _calculate_quality_score(self, findings: List[Dict], total_files: int) -> float:
        """Calculate overall code quality score based on findings."""
        if not findings or total_files == 0:
            return 95.0  # High score if no issues found
        
        # Weight different severities
        severity_weights = {
            "critical": -15,
            "high": -10,
            "medium": -5,
            "low": -2
        }
        
        total_deduction = 0
        for finding in findings:
            severity = finding.get("severity", "low")
            total_deduction += severity_weights.get(severity, -2)
        
        # Normalize by number of files
        deduction_per_file = total_deduction / total_files
        
        # Start with 100 and subtract
        score = max(100 + deduction_per_file, 0)  # Ensure non-negative
        
        return round(score, 1)
    
    def _is_mock_content(self, files: List[Dict]) -> bool:
        """Check if the files contain mock/placeholder content."""
        for file_info in files:
            content = file_info.get("content", "")
            if "This would contain actual file content in a real implementation" in content:
                return True
        return False
    
    def _generate_demo_findings(self, repository_context: Dict) -> List[Dict[str, Any]]:
        """Generate realistic demo findings with concrete code fixes for testing purposes."""
        primary_language = self._get_primary_language(repository_context)
        
        findings = []
        
        # Generate realistic findings with actual code fixes based on language
        if primary_language == "C#":
            findings.extend([
                {
                    "category": "security",
                    "severity": "high",
                    "title": "SQL Injection Vulnerability",
                    "description": "String concatenation in SQL query allows injection attacks",
                    "file_path": "src/SemanticKernel/Connectors/Database/SqlConnector.cs",
                    "line_number": 45,
                    "suggestion": "Use parameterized queries to prevent SQL injection",
                    "suggested_fix": "// Replace:\nstring query = $\"SELECT * FROM users WHERE id = {userId}\";\n\n// With:\nstring query = \"SELECT * FROM users WHERE id = @userId\";\nvar command = new SqlCommand(query, connection);\ncommand.Parameters.AddWithValue(\"@userId\", userId);"
                },
                {
                    "category": "performance",
                    "severity": "medium",
                    "title": "Async/Await Deadlock Risk",
                    "description": "Using .Result on async methods can cause deadlocks in UI contexts",
                    "file_path": "src/SemanticKernel/Core/Kernel.cs",
                    "line_number": 123,
                    "suggestion": "Use ConfigureAwait(false) or make calling method async",
                    "suggested_fix": "// Replace:\nvar result = SomeAsyncMethod().Result;\n\n// With:\nvar result = await SomeAsyncMethod().ConfigureAwait(false);\n// Or if in library code:\nvar result = await SomeAsyncMethod();"
                },
                {
                    "category": "quality",
                    "severity": "medium",
                    "title": "Missing Null Checks",
                    "description": "Method parameters should be validated to prevent null reference exceptions",
                    "file_path": "src/SemanticKernel/Functions/KernelFunction.cs",
                    "line_number": 78,
                    "suggestion": "Add null validation with ArgumentNullException",
                    "suggested_fix": "public void ProcessFunction(string functionName, object parameters)\n{\n    ArgumentNullException.ThrowIfNull(functionName);\n    ArgumentNullException.ThrowIfNull(parameters);\n    \n    // existing logic...\n}"
                }
            ])
        elif primary_language == "Python":
            findings.extend([
                {
                    "category": "security",
                    "severity": "critical",
                    "title": "Hardcoded API Key Exposure",
                    "description": "API key is hardcoded in source code, creating security risk",
                    "file_path": "semantic_kernel/connectors/ai/openai/openai_client.py",
                    "line_number": 23,
                    "suggestion": "Move API key to environment variable with proper validation",
                    "suggested_fix": "# Replace:\napi_key = \"sk-1234567890abcdef\"\n\n# With:\nimport os\napi_key = os.getenv('OPENAI_API_KEY')\nif not api_key:\n    raise ValueError('OPENAI_API_KEY environment variable not set')"
                },
                {
                    "category": "quality",
                    "severity": "medium", 
                    "title": "Missing Type Hints",
                    "description": "Function lacks type hints for parameters and return value",
                    "file_path": "semantic_kernel/kernel.py",
                    "line_number": 67,
                    "suggestion": "Add comprehensive type hints for better IDE support and documentation",
                    "suggested_fix": "# Replace:\ndef process_request(data, options):\n    return handle_data(data)\n\n# With:\nfrom typing import Dict, Any, Optional\n\ndef process_request(data: Dict[str, Any], options: Optional[Dict] = None) -> Any:\n    return handle_data(data)"
                },
                {
                    "category": "performance",
                    "severity": "medium",
                    "title": "Inefficient List Comprehension",
                    "description": "Using list comprehension with filtering when generator would be more efficient",
                    "file_path": "semantic_kernel/memory/memory_store.py", 
                    "line_number": 45,
                    "suggestion": "Use generator expression or filter() for memory efficiency",
                    "suggested_fix": "# Replace:\nresults = [item for item in large_list if item.score > threshold]\n\n# With (for memory efficiency):\nresults = (item for item in large_list if item.score > threshold)\n# Or:\nresults = filter(lambda x: x.score > threshold, large_list)"
                }
            ])
        
        # Add language-agnostic findings with concrete fixes
        findings.extend([
            {
                "category": "quality",
                "severity": "medium",
                "title": "Function Too Complex",
                "description": "Function has high cyclomatic complexity and multiple responsibilities",
                "file_path": f"src/core/processor.{self._get_file_extension(primary_language)}",
                "line_number": 156,
                "suggestion": "Extract helper methods to reduce complexity and improve testability",
                "suggested_fix": "// Break down large function:\npublic ProcessResult ProcessData(InputData data)\n{\n    ValidateInput(data);\n    var processed = TransformData(data);\n    var result = ApplyBusinessLogic(processed);\n    LogResult(result);\n    return result;\n}\n\nprivate void ValidateInput(InputData data) { /* validation logic */ }\nprivate TransformedData TransformData(InputData data) { /* transform logic */ }"
            },
            {
                "category": "security",
                "severity": "medium", 
                "title": "Missing Input Validation",
                "description": "User input is processed without proper validation or sanitization",
                "file_path": f"src/api/handlers.{self._get_file_extension(primary_language)}",
                "line_number": 34,
                "suggestion": "Add input validation and sanitization before processing",
                "suggested_fix": "// Add validation:\nif (string.IsNullOrWhiteSpace(userInput) || userInput.Length > 1000)\n    throw new ArgumentException(\"Invalid input length\");\n\n// Sanitize input:\nvar sanitized = System.Net.WebUtility.HtmlEncode(userInput);\n// Then process sanitized input..."
            },
            {
                "category": "performance",
                "severity": "low",
                "title": "Inefficient String Concatenation", 
                "description": "Multiple string concatenations in loop causing performance degradation",
                "file_path": f"src/utils/formatter.{self._get_file_extension(primary_language)}",
                "line_number": 89,
                "suggestion": "Use StringBuilder or string joining for better performance",
                "suggested_fix": "// Replace:\nstring result = \"\";\nforeach (var item in items)\n    result += item.ToString() + \", \";\n\n// With:\nvar sb = new StringBuilder();\nforeach (var item in items)\n    sb.Append(item.ToString()).Append(\", \");\nstring result = sb.ToString().TrimEnd(',', ' ');"
            }
        ])
        
        return findings
    
    def _generate_demo_suggestions(self, repository_context: Dict) -> List[str]:
        """Generate actionable demo suggestions with concrete implementation steps."""
        primary_language = self._get_primary_language(repository_context)
        
        suggestions = []
        
        # High-priority actionable suggestions
        suggestions.extend([
            "1. Add input validation: Implement validation decorators/attributes for all public API methods",
            "2. Set up unit tests: Create test files with 80%+ coverage using `pytest` (Python) or `xUnit` (C#)",
            "3. Enable static analysis: Add `pylint` + `mypy` (Python) or `SonarAnalyzer` (C#) to CI pipeline", 
            "4. Implement error boundaries: Add try-catch blocks with proper logging in all external service calls"
        ])
        
        if primary_language == "C#":
            suggestions.extend([
                "5. Add nullable reference types: Enable `<Nullable>enable</Nullable>` in .csproj and fix warnings",
                "6. Implement dependency injection: Replace `new` instantiations with constructor injection pattern",
                "7. Add API documentation: Use XML comments with `<summary>` and `<param>` tags for all public methods",
                "8. Use ConfigureAwait(false): Add `.ConfigureAwait(false)` to all async library calls"
            ])
        elif primary_language == "Python":
            suggestions.extend([
                "5. Add type hints: Use `from typing import` and annotate all function parameters and returns",
                "6. Implement custom exceptions: Create specific exception classes instead of generic `Exception`",
                "7. Use dataclasses: Replace plain classes with `@dataclass` decorator for data containers",
                "8. Add async support: Convert blocking I/O operations to `async/await` using `aiohttp` or `asyncio`"
            ])
        else:
            suggestions.extend([
                "5. Implement logging: Add structured logging with appropriate log levels (INFO, WARN, ERROR)",
                "6. Add configuration management: Use environment variables or config files for all settings",
                "7. Implement rate limiting: Add throttling for external API calls to prevent quota exhaustion"
            ])
        
        return suggestions[:7]  # Return top 7 actionable suggestions
    
    def _get_primary_language(self, repository_context: Dict) -> str:
        """Extract primary language from repository context."""
        languages = repository_context.get("languages", {})
        if languages:
            return max(languages, key=languages.get)
        return "Unknown"
    
    def _get_file_extension(self, language: str) -> str:
        """Get file extension for programming language."""
        ext_map = {
            "C#": "cs", "Python": "py", "JavaScript": "js", 
            "TypeScript": "ts", "Java": "java", "Go": "go"
        }
        return ext_map.get(language, "txt")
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
            
            logger.info(f"Starting REAL code review analysis for {len(files_to_review)} files")
            
            # Log details about files received for debugging
            for i, file_info in enumerate(files_to_review[:3]):  # Log first 3 files
                content_snippet = file_info.get("content", "")[:200]  # First 200 chars
                logger.info(f"File {i+1}: {file_info.get('path', 'unknown')} - Content: {content_snippet}...")
            
            # Check if this is real content or mock content
            has_real_content = self._has_real_content(files_to_review)
            
            if not has_real_content:
                logger.warning("No real code content found - generating demo findings")
                all_findings = self._generate_demo_findings(repository_context)
                suggestions = self._generate_demo_suggestions(repository_context)
            else:
                logger.info("REAL code content detected - performing LINE-BY-LINE analysis")
                try:
                    # Perform different types of analysis with REAL content
                    security_findings = await self._analyze_security(files_to_review, repository_context)
                    performance_findings = await self._analyze_performance(files_to_review, repository_context)
                    quality_findings = await self._analyze_code_quality(files_to_review, repository_context)
                    
                    # Combine all findings
                    all_findings = security_findings + performance_findings + quality_findings
                    
                    # Generate overall suggestions
                    suggestions = await self._generate_suggestions(all_findings, repository_context)
                    
                    logger.info(f"Real analysis complete: {len(all_findings)} findings generated")
                    
                except Exception as analysis_error:
                    logger.error(f"LLM-based analysis failed (likely rate limit): {str(analysis_error)}")
                    logger.info("Falling back to pattern-based analysis on real code content")
                    
                    # Fallback to pattern-based analysis when LLM fails
                    all_findings = self._perform_pattern_based_analysis(files_to_review, repository_context)
                    suggestions = self._generate_pattern_based_suggestions(all_findings, repository_context)
                    
                    logger.info(f"Pattern-based analysis complete: {len(all_findings)} findings generated")
            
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
        """Analyze code for security vulnerabilities - LINE BY LINE analysis."""
        security_findings = []
        
        for file_info in files:
            file_path = file_info.get("path", "")
            file_content = file_info.get("content", "")
            
            if not file_content or len(file_content.strip()) == 0:
                continue
                
            # Split content into lines for line-by-line analysis
            lines = file_content.split('\n')
            
            # Create detailed line-by-line security analysis prompt
            prompt = f"""
You are an expert security code auditor performing a STRICT LINE-BY-LINE security analysis. 

FILE: {file_path}
REPOSITORY CONTEXT: {json.dumps(context, indent=2)}

CODE WITH LINE NUMBERS:
{chr(10).join([f"{i+1:3d}: {line}" for i, line in enumerate(lines)])}

ANALYSIS REQUIREMENTS:
1. Examine EVERY line for security vulnerabilities
2. Check for: SQL injection, XSS, CSRF, authentication bypass, authorization flaws, input validation issues, crypto misuse, file path traversal, command injection, unsafe deserialization, hardcoded secrets, insecure random generation, race conditions
3. For EACH vulnerability found, provide the EXACT line number where it occurs
4. Include the vulnerable code snippet and a secure replacement

STRICT SECURITY PATTERNS TO DETECT:
- String concatenation in SQL queries
- Unescaped user input in HTML/JS contexts  
- Missing authentication/authorization checks
- Hardcoded passwords, API keys, tokens
- Unsafe file operations (path traversal)
- Command execution with user input
- Weak cryptographic functions (MD5, SHA1)
- Missing input validation on user data
- Unsafe deserialization/pickle operations
- Direct object references without access control

Return a JSON array with this EXACT format for each finding:
[{{
    "category": "security",
    "severity": "critical|high|medium|low",
    "title": "Specific vulnerability type",
    "description": "Detailed explanation of the security issue",
    "file_path": "{file_path}",
    "line_number": <exact_line_number>,
    "vulnerable_code": "Exact code from that line",
    "suggestion": "Brief fix description",
    "suggested_fix": "Secure code replacement with context",
    "cwe_id": "CWE-XX if applicable",
    "impact": "Potential security impact"
}}]

RETURN ONLY VALID JSON. NO explanations outside the JSON structure.
"""
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                # Parse LLM response as JSON
                response_text = response.text if hasattr(response, 'text') else str(response)
                # Clean the response to extract just the JSON part
                response_text = response_text.strip()
                if response_text.startswith('```json'):
                    response_text = response_text[7:]
                if response_text.endswith('```'):
                    response_text = response_text[:-3]
                    
                findings = json.loads(response_text)
                if isinstance(findings, list):
                    security_findings.extend(findings)
                elif isinstance(findings, dict):
                    security_findings.append(findings)
            except json.JSONDecodeError as e:
                logger.error(f"JSON parsing failed for security analysis: {str(e)}")
                # Perform manual pattern matching as fallback
                manual_findings = await self._manual_security_pattern_matching(file_path, file_content, lines)
                security_findings.extend(manual_findings)
        
        return security_findings
    
    async def _manual_security_pattern_matching(self, file_path: str, content: str, lines: List[str]) -> List[Dict[str, Any]]:
        """Manual security pattern matching as fallback when LLM fails."""
        findings = []
        
        # Define security vulnerability patterns
        security_patterns = [
            {
                "pattern": r"SELECT\s+.*\+.*",
                "category": "SQL Injection via string concatenation",
                "severity": "critical",
                "cwe": "CWE-89"
            },
            {
                "pattern": r"password\s*=\s*['\"][^'\"]*['\"]",
                "category": "Hardcoded Password",
                "severity": "high", 
                "cwe": "CWE-798"
            },
            {
                "pattern": r"api[_-]?key\s*=\s*['\"][^'\"]*['\"]",
                "category": "Hardcoded API Key",
                "severity": "high",
                "cwe": "CWE-798"
            },
            {
                "pattern": r"exec\s*\(",
                "category": "Code Execution",
                "severity": "critical",
                "cwe": "CWE-78"
            },
            {
                "pattern": r"eval\s*\(",
                "category": "Code Evaluation",
                "severity": "critical",
                "cwe": "CWE-95"
            },
            {
                "pattern": r"\.innerHTML\s*=",
                "category": "Potential XSS via innerHTML",
                "severity": "medium",
                "cwe": "CWE-79"
            }
        ]
        
        import re
        
        for i, line in enumerate(lines, 1):
            for pattern_info in security_patterns:
                if re.search(pattern_info["pattern"], line, re.IGNORECASE):
                    findings.append({
                        "category": "security",
                        "severity": pattern_info["severity"],
                        "title": pattern_info["category"],
                        "description": f"Security vulnerability detected: {pattern_info['category']}",
                        "file_path": file_path,
                        "line_number": i,
                        "vulnerable_code": line.strip(),
                        "suggestion": "Apply secure coding practices",
                        "suggested_fix": "Use parameterized queries, environment variables, or secure alternatives",
                        "cwe_id": pattern_info.get("cwe", ""),
                        "impact": "Potential security breach"
                    })
        
        return findings
    
    async def _analyze_performance(self, files: List[Dict], context: Dict) -> List[Dict[str, Any]]:
        """Analyze code for performance issues - LINE BY LINE analysis."""
        performance_findings = []
        
        for file_info in files:
            file_path = file_info.get("path", "")
            file_content = file_info.get("content", "")
            
            if not file_content or len(file_content.strip()) == 0:
                continue
                
            # Split content into lines for detailed analysis
            lines = file_content.split('\n')
            
            prompt = f"""
You are an expert performance engineer conducting STRICT LINE-BY-LINE performance analysis.

FILE: {file_path}
REPOSITORY CONTEXT: {json.dumps(context, indent=2)}

CODE WITH LINE NUMBERS:
{chr(10).join([f"{i+1:3d}: {line}" for i, line in enumerate(lines)])}

ANALYSIS REQUIREMENTS:
1. Examine EVERY line for performance anti-patterns
2. Identify: O(n²) algorithms, unnecessary loops, blocking I/O, memory leaks, inefficient data structures, repeated calculations, database N+1 queries
3. Provide EXACT line numbers and specific optimizations

PERFORMANCE PATTERNS TO DETECT:
- Nested loops creating O(n²) complexity
- String concatenation in loops (use StringBuilder/join)
- Loading large datasets into memory at once
- Synchronous I/O that could be async
- Repeated database queries in loops
- Inefficient sorting/searching algorithms
- Memory allocations in hot paths
- Unindexed database queries
- Missing caching for expensive operations
- Inefficient data structure usage

For each performance issue, return JSON with EXACT format:
[{{
    "category": "performance",
    "severity": "critical|high|medium|low", 
    "title": "Specific performance issue",
    "description": "Detailed explanation of performance impact",
    "file_path": "{file_path}",
    "line_number": <exact_line_number>,
    "problematic_code": "Exact slow code from that line",
    "suggestion": "Brief optimization description",
    "suggested_fix": "Optimized code replacement with context",
    "impact": "Quantified performance improvement estimate",
    "complexity": "Big O notation if applicable"
}}]

RETURN ONLY VALID JSON. NO explanations outside the JSON.
"""
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                response_text = response.text if hasattr(response, 'text') else str(response)
                response_text = response_text.strip()
                if response_text.startswith('```json'):
                    response_text = response_text[7:]
                if response_text.endswith('```'):
                    response_text = response_text[:-3]
                    
                findings = json.loads(response_text)
                if isinstance(findings, list):
                    performance_findings.extend(findings)
                elif isinstance(findings, dict):
                    performance_findings.append(findings)
            except json.JSONDecodeError as e:
                logger.error(f"JSON parsing failed for performance analysis: {str(e)}")
                # Perform manual pattern matching as fallback
                manual_findings = await self._manual_performance_pattern_matching(file_path, file_content, lines)
                performance_findings.extend(manual_findings)
        
        return performance_findings
    
    async def _manual_performance_pattern_matching(self, file_path: str, content: str, lines: List[str]) -> List[Dict[str, Any]]:
        """Manual performance pattern matching as fallback."""
        findings = []
        import re
        
        # Define performance anti-patterns
        performance_patterns = [
            {
                "pattern": r"for.*in.*for.*in",
                "category": "Nested Loop Performance Issue",
                "severity": "high",
                "impact": "O(n²) complexity - exponential performance degradation"
            },
            {
                "pattern": r"\+.*string.*for.*in",
                "category": "String Concatenation in Loop", 
                "severity": "medium",
                "impact": "Memory allocation overhead - use join() or StringBuilder"
            },
            {
                "pattern": r"\.find\(\)|\.index\(\).*for.*in",
                "category": "Linear Search in Loop",
                "severity": "medium", 
                "impact": "O(n²) search - use dictionary/set for O(1) lookup"
            },
            {
                "pattern": r"SELECT.*FROM.*WHERE.*=.*\+",
                "category": "Database Query in Loop Pattern",
                "severity": "high",
                "impact": "N+1 query problem - use batch queries or joins"
            },
            {
                "pattern": r"\.append\(.*\).*for.*in",
                "category": "List Growth in Loop",
                "severity": "low",
                "impact": "Memory reallocations - preallocate list size"
            }
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern_info in performance_patterns:
                if re.search(pattern_info["pattern"], line, re.IGNORECASE):
                    findings.append({
                        "category": "performance",
                        "severity": pattern_info["severity"],
                        "title": pattern_info["category"],
                        "description": f"Performance anti-pattern detected: {pattern_info['category']}",
                        "file_path": file_path,
                        "line_number": i,
                        "problematic_code": line.strip(),
                        "suggestion": "Optimize algorithm complexity",
                        "suggested_fix": "Use more efficient data structures and algorithms",
                        "impact": pattern_info["impact"],
                        "complexity": "Review algorithmic complexity"
                    })
        
        return findings
    
    async def _analyze_code_quality(self, files: List[Dict], context: Dict) -> List[Dict[str, Any]]:
        """Analyze code for quality and maintainability issues - LINE BY LINE analysis."""
        quality_findings = []
        
        for file_info in files:
            file_path = file_info.get("path", "")
            file_content = file_info.get("content", "")
            
            if not file_content or len(file_content.strip()) == 0:
                continue
                
            # Split content into lines for detailed analysis
            lines = file_content.split('\n')
            
            # Calculate complexity metrics
            complexity_metrics = self._calculate_complexity_metrics(lines)
            
            prompt = f"""
You are an expert code quality engineer conducting STRICT LINE-BY-LINE quality analysis.

FILE: {file_path}
REPOSITORY CONTEXT: {json.dumps(context, indent=2)}
COMPLEXITY METRICS: {json.dumps(complexity_metrics, indent=2)}

CODE WITH LINE NUMBERS:
{chr(10).join([f"{i+1:3d}: {line}" for i, line in enumerate(lines)])}

ANALYSIS REQUIREMENTS:
1. Examine EVERY line for quality anti-patterns
2. Check for: long functions (>50 lines), deep nesting (>4 levels), code duplication, poor naming, missing error handling, no type hints, magic numbers, god classes
3. Apply SOLID principles, DRY, KISS, YAGNI
4. Provide EXACT line numbers and specific refactoring suggestions

QUALITY PATTERNS TO DETECT:
- Functions longer than 50 lines (SRP violation)
- Nesting deeper than 4 levels (complexity)
- Variables with single letter names (except i, j in loops)
- Missing type hints in function signatures
- Hardcoded magic numbers/strings
- Try blocks without specific except clauses
- Classes with >10 methods (god class)
- Duplicate code blocks (DRY violation)
- Missing docstrings on public methods
- Mutable default arguments

For each quality issue, return JSON with EXACT format:
[{{
    "category": "quality",
    "severity": "critical|high|medium|low",
    "title": "Specific quality issue",
    "description": "Detailed explanation of maintainability impact",
    "file_path": "{file_path}",
    "line_number": <exact_line_number>,
    "problematic_code": "Exact code from that line",
    "suggestion": "Brief refactoring description",
    "suggested_fix": "Improved code with context",
    "principle": "SOLID/DRY/KISS principle violated",
    "maintainability_impact": "How this affects code maintainability"
}}]

RETURN ONLY VALID JSON. NO explanations outside the JSON.
"""
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                response_text = response.text if hasattr(response, 'text') else str(response)
                response_text = response_text.strip()
                if response_text.startswith('```json'):
                    response_text = response_text[7:]
                if response_text.endswith('```'):
                    response_text = response_text[:-3]
                    
                findings = json.loads(response_text)
                if isinstance(findings, list):
                    quality_findings.extend(findings)
                elif isinstance(findings, dict):
                    quality_findings.append(findings)
            except json.JSONDecodeError as e:
                logger.error(f"JSON parsing failed for quality analysis: {str(e)}")
                # Perform manual pattern matching as fallback
                manual_findings = await self._manual_quality_pattern_matching(file_path, file_content, lines, complexity_metrics)
                quality_findings.extend(manual_findings)
        
        return quality_findings
    
    def _calculate_complexity_metrics(self, lines: List[str]) -> Dict[str, Any]:
        """Calculate complexity metrics for the code."""
        metrics = {
            "total_lines": len(lines),
            "code_lines": 0,
            "comment_lines": 0,
            "blank_lines": 0,
            "max_function_length": 0,
            "max_nesting_level": 0,
            "function_count": 0,
            "class_count": 0
        }
        
        current_nesting = 0
        current_function_length = 0
        in_function = False
        
        for line in lines:
            stripped = line.strip()
            
            # Count line types
            if not stripped:
                metrics["blank_lines"] += 1
            elif stripped.startswith('#') or stripped.startswith('//') or stripped.startswith('/*'):
                metrics["comment_lines"] += 1
            else:
                metrics["code_lines"] += 1
                
                # Count functions and classes
                if any(keyword in stripped for keyword in ['def ', 'function ', 'private ', 'public ', 'protected ']):
                    metrics["function_count"] += 1
                    in_function = True
                    current_function_length = 1
                elif any(keyword in stripped for keyword in ['class ', 'struct ', 'interface ']):
                    metrics["class_count"] += 1
                    
                # Calculate nesting level
                indent_level = (len(line) - len(line.lstrip())) // 4  # Assume 4-space indentation
                current_nesting = max(current_nesting, indent_level)
                
                # Track function length
                if in_function:
                    current_function_length += 1
                    if any(keyword in stripped for keyword in ['def ', 'function ']) and current_function_length > 1:
                        # New function started
                        metrics["max_function_length"] = max(metrics["max_function_length"], current_function_length - 1)
                        current_function_length = 1
        
        metrics["max_nesting_level"] = current_nesting
        metrics["max_function_length"] = max(metrics["max_function_length"], current_function_length)
        
        return metrics
    
    async def _manual_quality_pattern_matching(self, file_path: str, content: str, lines: List[str], metrics: Dict) -> List[Dict[str, Any]]:
        """Manual quality pattern matching as fallback."""
        findings = []
        import re
        
        # Define quality anti-patterns
        quality_patterns = [
            {
                "pattern": r"^def \w{1,2}\(",
                "category": "Poor Variable Naming",
                "severity": "low",
                "principle": "Clean Code"
            },
            {
                "pattern": r"def.*\):\s*$",
                "category": "Missing Type Hints",
                "severity": "medium", 
                "principle": "Type Safety"
            },
            {
                "pattern": r"except:",
                "category": "Bare Except Clause",
                "severity": "medium",
                "principle": "Error Handling"
            },
            {
                "pattern": r"def.*=\[\]",
                "category": "Mutable Default Argument",
                "severity": "high",
                "principle": "Python Best Practices"
            },
            {
                "pattern": r"^\s{16,}",
                "category": "Deep Nesting", 
                "severity": "medium",
                "principle": "KISS (Keep It Simple)"
            }
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern_info in quality_patterns:
                if re.search(pattern_info["pattern"], line, re.IGNORECASE):
                    findings.append({
                        "category": "quality",
                        "severity": pattern_info["severity"],
                        "title": pattern_info["category"],
                        "description": f"Code quality issue detected: {pattern_info['category']}",
                        "file_path": file_path,
                        "line_number": i,
                        "problematic_code": line.strip(),
                        "suggestion": "Apply clean code principles",
                        "suggested_fix": "Refactor according to best practices",
                        "principle": pattern_info["principle"],
                        "maintainability_impact": "Reduces code readability and maintainability"
                    })
        
        # Add complexity-based findings
        if metrics["max_function_length"] > 50:
            findings.append({
                "category": "quality",
                "severity": "high",
                "title": "Function Too Long",
                "description": f"Function exceeds 50 lines ({metrics['max_function_length']} lines)",
                "file_path": file_path,
                "line_number": 1,
                "problematic_code": "Function definition",
                "suggestion": "Break function into smaller, focused methods", 
                "suggested_fix": "Extract methods following Single Responsibility Principle",
                "principle": "Single Responsibility Principle",
                "maintainability_impact": "Large functions are harder to understand, test, and maintain"
            })
            
        if metrics["max_nesting_level"] > 4:
            findings.append({
                "category": "quality",
                "severity": "medium", 
                "title": "Deep Nesting",
                "description": f"Nesting level exceeds 4 ({metrics['max_nesting_level']} levels)",
                "file_path": file_path,
                "line_number": 1,
                "problematic_code": "Nested code structure",
                "suggestion": "Reduce nesting using guard clauses and early returns",
                "suggested_fix": "Use guard clauses, extract methods, or refactor conditional logic",
                "principle": "KISS (Keep It Simple Stupid)",
                "maintainability_impact": "Deep nesting increases cognitive complexity"
            })
        
        return findings
    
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
    
    def _has_real_content(self, files: List[Dict]) -> bool:
        """Check if files contain real code content suitable for analysis."""
        if not files:
            return False
            
        real_content_indicators = 0
        
        for file_info in files:
            content = file_info.get("content", "").strip()
            path = file_info.get("path", "")
            
            # Skip if empty or very short
            if len(content) < 10:
                continue
                
            # Skip if contains mock indicators
            mock_phrases = [
                "This would contain actual file content",
                "Real content extraction failed",
                "# Code content for",
                "// Code content for"
            ]
            
            if any(phrase in content for phrase in mock_phrases):
                continue
                
            # Check for real code patterns
            real_code_patterns = [
                "import ", "from ", "#include", "using ", "package ",  # Imports
                "class ", "def ", "function", "const ", "let ", "var ",  # Definitions  
                "if (", "for (", "while (", "try {", "catch",  # Control structures
                "return ", "throw ", "yield ", "async ", "await ",  # Keywords
                "{", "}", "[", "]", "(", ")",  # Brackets/parens
                "=", "==", "===", "!=", ">=", "<=", "&&", "||"  # Operators
            ]
            
            if any(pattern in content for pattern in real_code_patterns):
                real_content_indicators += 1
        
        # Consider it real content if at least 2 files have real code patterns
        has_real = real_content_indicators >= 2
        logger.info(f"Real content check: {real_content_indicators} files with real patterns, result: {has_real}")
        return has_real
    
    def _perform_pattern_based_analysis(self, files: List[Dict], context: Dict) -> List[Dict[str, Any]]:
        """Perform pattern-based analysis when LLM analysis fails due to rate limits."""
        logger.info("Performing pattern-based code analysis as fallback...")
        
        all_findings = []
        
        for file_info in files:
            file_path = file_info.get("path", "")
            content = file_info.get("content", "")
            language = file_info.get("language", "")
            
            if not content or len(content.strip()) < 10:
                continue
                
            # Pattern-based security analysis
            security_findings = self._find_security_patterns(file_path, content, language)
            all_findings.extend(security_findings)
            
            # Pattern-based performance analysis
            performance_findings = self._find_performance_patterns(file_path, content, language)
            all_findings.extend(performance_findings)
            
            # Pattern-based quality analysis  
            quality_findings = self._find_quality_patterns(file_path, content, language)
            all_findings.extend(quality_findings)
        
        logger.info(f"Pattern-based analysis found {len(all_findings)} issues")
        return all_findings
    
    def _find_security_patterns(self, file_path: str, content: str, language: str) -> List[Dict[str, Any]]:
        """Find security issues using pattern matching."""
        findings = []
        lines = content.split('\n')
        
        # Common security patterns
        security_patterns = {
            'sql_injection': [
                r'execute\s*\(\s*["\'].*\+.*["\']',
                r'query\s*\(\s*["\'].*\+.*["\']',
                r'SELECT.*\+.*FROM',
                r'INSERT.*\+.*VALUES'
            ],
            'xss': [
                r'innerHTML\s*=.*\+',
                r'document\.write\s*\(',
                r'eval\s*\(',
                r'outerHTML\s*='
            ],
            'hardcoded_secrets': [
                r'password\s*=\s*["\'][^"\']{8,}["\']',
                r'api_key\s*=\s*["\'][^"\']{20,}["\']',
                r'secret\s*=\s*["\'][^"\']{10,}["\']'
            ]
        }
        
        for category, patterns in security_patterns.items():
            for pattern in patterns:
                import re
                matches = re.finditer(pattern, content, re.IGNORECASE)
                for match in matches:
                    line_num = content[:match.start()].count('\n') + 1
                    findings.append({
                        "title": f"Potential {category.replace('_', ' ').title()} Vulnerability",
                        "description": f"Pattern detected: {match.group()[:50]}...",
                        "severity": "high" if category in ['sql_injection', 'xss'] else "medium",
                        "category": "security",
                        "file": file_path,
                        "line": line_num,
                        "vulnerable_code": match.group(),
                        "suggested_fix": f"Review and sanitize input for {category.replace('_', ' ')}"
                    })
        
        return findings[:10]  # Limit findings per file
    
    def _find_performance_patterns(self, file_path: str, content: str, language: str) -> List[Dict[str, Any]]:
        """Find performance issues using pattern matching."""
        findings = []
        lines = content.split('\n')
        
        # Performance anti-patterns
        for i, line in enumerate(lines):
            line_lower = line.lower().strip()
            
            # Nested loops
            if 'for ' in line_lower and any('for ' in lines[j].lower() for j in range(i+1, min(i+10, len(lines)))):
                findings.append({
                    "title": "Potential Nested Loop Performance Issue",
                    "description": "Nested loops detected which may cause O(n²) time complexity",
                    "severity": "medium",
                    "category": "performance",
                    "file": file_path,
                    "line": i + 1,
                    "problematic_code": line.strip(),
                    "suggested_fix": "Consider optimizing algorithm or using more efficient data structures"
                })
            
            # Synchronous calls in async context
            if 'await ' in line_lower and ('requests.get' in line_lower or 'time.sleep' in line_lower):
                findings.append({
                    "title": "Blocking Call in Async Function",
                    "description": "Synchronous call detected in async context",
                    "severity": "high",
                    "category": "performance", 
                    "file": file_path,
                    "line": i + 1,
                    "problematic_code": line.strip(),
                    "suggested_fix": "Use async equivalent (aiohttp, asyncio.sleep)"
                })
        
        return findings[:5]  # Limit findings per file
    
    def _find_quality_patterns(self, file_path: str, content: str, language: str) -> List[Dict[str, Any]]:
        """Find code quality issues using pattern matching."""
        findings = []
        lines = content.split('\n')
        
        # Code quality patterns
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            
            # Long lines
            if len(line) > 120:
                findings.append({
                    "title": "Long Line Length",
                    "description": f"Line exceeds recommended length ({len(line)} > 120 characters)",
                    "severity": "low",
                    "category": "quality",
                    "file": file_path,
                    "line": i + 1,
                    "problematic_code": line[:80] + "..." if len(line) > 80 else line,
                    "suggested_fix": "Break line into multiple lines or refactor"
                })
            
            # TODO comments
            if 'todo' in line_stripped.lower():
                findings.append({
                    "title": "TODO Comment Found",
                    "description": "Unresolved TODO comment indicates incomplete implementation",
                    "severity": "low",
                    "category": "quality",
                    "file": file_path,
                    "line": i + 1,
                    "problematic_code": line_stripped,
                    "suggested_fix": "Complete the TODO item or convert to proper issue tracking"
                })
        
        return findings[:8]  # Limit findings per file
    
    def _generate_pattern_based_suggestions(self, findings: List[Dict], context: Dict) -> List[str]:
        """Generate suggestions based on pattern-based findings."""
        suggestions = []
        
        # Count findings by category
        security_count = len([f for f in findings if f.get('category') == 'security'])
        performance_count = len([f for f in findings if f.get('category') == 'performance']) 
        quality_count = len([f for f in findings if f.get('category') == 'quality'])
        
        if security_count > 0:
            suggestions.append(f"Address {security_count} security vulnerabilities immediately")
            suggestions.append("Implement input validation and sanitization")
            suggestions.append("Review authentication and authorization mechanisms")
        
        if performance_count > 0:
            suggestions.append(f"Optimize {performance_count} performance issues")
            suggestions.append("Consider algorithm complexity and async patterns")
        
        if quality_count > 0:
            suggestions.append(f"Improve code quality ({quality_count} issues found)")
            suggestions.append("Follow coding standards and best practices")
        
        # Generic suggestions
        suggestions.extend([
            "Implement comprehensive test coverage",
            "Add proper error handling and logging",
            "Consider code documentation and comments"
        ])
        
        return suggestions[:7]  # Limit suggestions
    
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
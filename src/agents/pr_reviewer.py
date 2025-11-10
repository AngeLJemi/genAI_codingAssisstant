"""PR Reviewer Agent - Specialized agent for pull request analysis."""

from typing import Dict, List, Any, Optional
from datetime import datetime
import json

from .base_agent import BaseAgent, CodeReviewResult


class PRReviewerAgent(BaseAgent):
    """Agent specialized for pull request analysis and incremental reviews."""
    
    def __init__(self):
        super().__init__(
            name="pr_reviewer",
            instructions="""
            You are a specialized PR Reviewer Agent. Your job is to analyze pull requests and provide targeted reviews focused on the changes made.
            
            Your responsibilities:
            1. Analyze PR diffs and changed files
            2. Compare changes against repository baseline
            3. Focus on incremental changes rather than entire codebase
            4. Identify potential issues introduced by the changes
            5. Suggest improvements specific to the PR changes
            6. Check for proper testing of new features
            7. Verify documentation updates for new features
            
            For PR reviews, focus on:
            - Changes that break existing functionality
            - New security vulnerabilities introduced
            - Performance regressions
            - Code quality issues in modified sections
            - Missing tests for new code
            - Documentation gaps for new features
            - Breaking changes to public APIs
            
            Provide concise, actionable feedback that helps developers improve their PR before merging.
            """,
            description="Analyzes pull requests and provides targeted reviews for changes"
        )
    
    async def analyze(self, pr_data: Dict[str, Any]) -> CodeReviewResult:
        """Analyze pull request changes."""
        try:
            pr_info = pr_data.get("pr_info", {})
            changed_files = pr_data.get("changed_files", [])
            baseline_data = pr_data.get("baseline_data", {})
            
            # Analyze PR-specific aspects
            pr_findings = await self._analyze_pr_changes(changed_files, pr_info, baseline_data)
            
            # Check for breaking changes
            breaking_changes = await self._detect_breaking_changes(changed_files, baseline_data)
            
            # Generate PR-specific suggestions
            pr_suggestions = await self._generate_pr_suggestions(pr_findings, pr_info)
            
            # Calculate PR risk score
            risk_score = await self._calculate_pr_risk(pr_findings, changed_files)
            
            return CodeReviewResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=True,
                findings=pr_findings + breaking_changes,
                suggestions=pr_suggestions,
                security_issues=[f for f in pr_findings if f.get("category") == "security"],
                performance_issues=[f for f in pr_findings if f.get("category") == "performance"],
                code_quality_score=risk_score,
                metadata={
                    "pr_info": pr_info,
                    "files_changed": len(changed_files),
                    "breaking_changes": len(breaking_changes),
                    "pr_risk_score": risk_score
                }
            )
            
        except Exception as e:
            return CodeReviewResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def _analyze_pr_changes(self, changed_files: List[Dict], pr_info: Dict, baseline: Dict) -> List[Dict[str, Any]]:
        """Analyze the specific changes in the pull request."""
        findings = []
        
        for file_change in changed_files:
            file_path = file_change.get("filename", "")
            additions = file_change.get("additions", 0)
            deletions = file_change.get("deletions", 0)
            patch = file_change.get("patch", "")
            
            # Skip if no actual changes
            if not patch or (additions == 0 and deletions == 0):
                continue
            
            prompt = f"""
            Analyze this pull request change:
            
            File: {file_path}
            Lines Added: {additions}
            Lines Deleted: {deletions}
            
            PR Info:
            - Title: {pr_info.get('title', '')}
            - Description: {pr_info.get('body', '')}
            - Author: {pr_info.get('author', '')}
            
            Changes (diff):
            ```diff
            {patch}
            ```
            
            Baseline Repository Context: {json.dumps(baseline.get('repository_context', {}), indent=2)}
            
            Focus on:
            1. Security issues introduced by these specific changes
            2. Performance impact of the modifications
            3. Code quality issues in the changed sections
            4. Potential bugs in the new/modified code
            5. Breaking changes to existing APIs
            6. Missing error handling in new code
            7. Test coverage for new functionality
            
            For each issue found, return JSON with:
            - category: "security"|"performance"|"quality"|"breaking"|"testing"
            - severity: "critical"|"high"|"medium"|"low"
            - title: Brief title
            - description: Detailed description
            - file_path: Path to file
            - line_numbers: Array of affected line numbers from the diff
            - suggestion: How to fix
            - change_type: "addition"|"modification"|"deletion"
            
            Return only valid JSON array of findings, no other text.
            """
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                file_findings = json.loads(response.text if hasattr(response, 'text') else str(response))
                if isinstance(file_findings, list):
                    findings.extend(file_findings)
            except json.JSONDecodeError:
                # Add fallback finding
                findings.append({
                    "category": "quality",
                    "severity": "low",
                    "title": f"PR Change in {file_path}",
                    "description": f"Modified {file_path} with {additions} additions and {deletions} deletions",
                    "file_path": file_path,
                    "line_numbers": [],
                    "suggestion": "Manual review recommended for this change",
                    "change_type": "modification"
                })
        
        return findings
    
    async def _detect_breaking_changes(self, changed_files: List[Dict], baseline: Dict) -> List[Dict[str, Any]]:
        """Detect potential breaking changes in the PR."""
        breaking_changes = []
        
        # Look for changes in API files, public interfaces, configuration files
        api_files = [f for f in changed_files if any(keyword in f.get("filename", "").lower() 
                    for keyword in ['api', 'interface', 'public', 'config', 'schema'])]
        
        for file_change in api_files:
            file_path = file_change.get("filename", "")
            patch = file_change.get("patch", "")
            
            prompt = f"""
            Analyze this file change for potential breaking changes:
            
            File: {file_path}
            Changes:
            ```diff
            {patch}
            ```
            
            Look for:
            1. Removed or renamed public functions/methods
            2. Changed function signatures (parameters, return types)
            3. Removed or renamed public classes/interfaces
            4. Changed configuration file structure
            5. Modified API endpoints or routes
            6. Changed database schema or data models
            7. Removed or changed environment variables
            8. Modified public constants or enums
            
            For each breaking change, return JSON with:
            - category: "breaking"
            - severity: "critical"|"high"|"medium"
            - title: "Breaking Change: [specific change]"
            - description: Detailed description of what was changed
            - file_path: Path to file
            - impact: Description of impact on users/integrations
            - migration_note: How to adapt to the change
            
            Return only valid JSON array, empty array if no breaking changes found.
            """
            
            message = self.create_message(prompt)
            response = await self.run_analysis([message])
            
            try:
                changes = json.loads(response.text if hasattr(response, 'text') else str(response))
                if isinstance(changes, list):
                    breaking_changes.extend(changes)
            except json.JSONDecodeError:
                pass  # No breaking changes detected or parsing failed
        
        return breaking_changes
    
    async def _generate_pr_suggestions(self, findings: List[Dict], pr_info: Dict) -> List[str]:
        """Generate specific suggestions for the pull request."""
        if not findings:
            return [
                "PR looks good! No major issues detected.",
                "Consider adding tests if they're not already included.",
                "Ensure documentation is updated if introducing new features."
            ]
        
        critical_issues = [f for f in findings if f.get("severity") == "critical"]
        breaking_changes = [f for f in findings if f.get("category") == "breaking"]
        
        prompt = f"""
        Based on the PR review findings, provide specific actionable suggestions for this pull request:
        
        PR Title: {pr_info.get('title', '')}
        PR Description: {pr_info.get('body', '')}
        
        Critical Issues: {len(critical_issues)}
        Breaking Changes: {len(breaking_changes)}
        Total Findings: {len(findings)}
        
        Key Issues:
        {json.dumps(findings[:5], indent=2)}  # Show top 5 issues
        
        Provide 3-7 specific suggestions that:
        1. Address the most critical issues first
        2. Are actionable and specific to this PR
        3. Help improve the PR before merging
        4. Consider the impact on existing functionality
        5. Suggest testing strategies if needed
        
        Format as a simple list of strings.
        """
        
        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        
        # Extract suggestions from response
        response_text = response.text if hasattr(response, 'text') else str(response)
        suggestions = [s.strip().lstrip('- ').lstrip('* ') for s in response_text.split('\n') if s.strip()]
        
        return suggestions[:7]  # Limit to 7 suggestions
    
    async def _calculate_pr_risk(self, findings: List[Dict], changed_files: List[Dict]) -> float:
        """Calculate risk score for the pull request (0-100, higher = riskier)."""
        if not findings:
            return 10.0  # Low risk if no issues found
        
        # Base risk factors
        risk_score = 0
        
        # Risk from severity of findings
        for finding in findings:
            severity = finding.get("severity", "low")
            if severity == "critical":
                risk_score += 25
            elif severity == "high":
                risk_score += 15
            elif severity == "medium":
                risk_score += 8
            else:
                risk_score += 3
        
        # Risk from breaking changes
        breaking_changes = [f for f in findings if f.get("category") == "breaking"]
        risk_score += len(breaking_changes) * 20
        
        # Risk from number of files changed
        files_changed = len(changed_files)
        if files_changed > 20:
            risk_score += 15
        elif files_changed > 10:
            risk_score += 10
        elif files_changed > 5:
            risk_score += 5
        
        # Cap at 100
        return min(risk_score, 100.0)
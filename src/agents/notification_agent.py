"""Notification Agent - Sends email notifications via Microsoft Graph API."""

from typing import Dict, List, Any, Optional
from datetime import datetime
import json
import logging

import msal
import requests

from .base_agent import BaseAgent, AnalysisResult

logger = logging.getLogger(__name__)


class NotificationAgent(BaseAgent):
    """Agent responsible for sending email notifications via Microsoft Graph API."""
    
    def __init__(self):
        super().__init__(
            name="notification_agent",
            instructions="""
            You are the Notification Agent responsible for sending email notifications about code review results.
            
            Your responsibilities:
            1. Format analysis results into readable email content
            2. Send emails via Microsoft Graph API
            3. Handle email delivery failures and retries
            4. Customize email content based on result type and severity
            5. Include relevant attachments or links when necessary
            
            Email Types:
            - Repository Analysis Complete: New repository baseline created
            - PR Review Complete: Pull request analysis finished
            - Documentation Generated: New documentation available
            - Critical Issues Alert: Urgent security or breaking changes found
            - Weekly Summary: Periodic summary of activity
            
            Format emails to be:
            - Professional and clear
            - Include executive summary
            - Highlight critical issues prominently
            - Provide actionable next steps
            - Include relevant links and context
            """,
            description="Sends email notifications via Microsoft Graph API"
        )
        self._access_token = None
    
    async def analyze(self, notification_data: Dict[str, Any]) -> AnalysisResult:
        """Send email notification based on the provided data."""
        try:
            recipient_email = notification_data.get("recipient_email")
            notification_type = notification_data.get("type", "general")
            results_data = notification_data.get("results", {})
            repository_info = notification_data.get("repository_info", {})
            
            # Get access token for Graph API
            access_token = await self._get_access_token()
            
            # Format email content based on type
            email_content = await self._format_email_content(
                notification_type, results_data, repository_info
            )
            
            # Send email (returns a dict with success/status/response)
            send_result = await self._send_email(
                recipient_email,
                email_content["subject"],
                email_content["body"],
                access_token
            )

            success = bool(send_result.get("success"))
            metadata = {
                "notification_type": notification_type,
                "recipient": recipient_email,
                "email_subject": email_content["subject"],
                "repository_info": repository_info,
                "send_result": send_result,
            }

            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=success,
                metadata=metadata,
            )
            
        except Exception as e:
            logger.error(f"Notification error: {str(e)}")
            return AnalysisResult(
                agent_name=self.name,
                timestamp=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    async def _get_access_token(self) -> str:
        """Get access token for Microsoft Graph API."""
        if self._access_token:
            return self._access_token
        
        try:
            # Create MSAL app
            app = msal.ConfidentialClientApplication(
                client_id=self.settings.microsoft_client_id,
                client_credential=self.settings.microsoft_client_secret,
                authority=f"https://login.microsoftonline.com/{self.settings.microsoft_tenant_id}"
            )
            
            # Get token
            result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
            
            if "access_token" in result:
                self._access_token = result["access_token"]
                return self._access_token
            else:
                raise Exception(f"Failed to acquire token: {result.get('error_description', 'Unknown error')}")
                
        except Exception as e:
            logger.error(f"Error getting access token: {str(e)}")
            raise
    
    async def _format_email_content(self, notification_type: str, results: Dict, repo_info: Dict) -> Dict[str, str]:
        """Format email content based on notification type and results."""
        
        repo_name = repo_info.get("name", "Unknown Repository")
        repo_url = repo_info.get("url", "")
        
        if notification_type == "repository_analysis":
            return await self._format_repository_analysis_email(results, repo_name, repo_url)
        elif notification_type == "pr_review":
            return await self._format_pr_review_email(results, repo_name, repo_url)
        elif notification_type == "documentation":
            return await self._format_documentation_email(results, repo_name, repo_url)
        elif notification_type == "critical_alert":
            return await self._format_critical_alert_email(results, repo_name, repo_url)
        else:
            return await self._format_general_notification_email(results, repo_name, repo_url)
    
    async def _format_repository_analysis_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format email for repository analysis completion using AI-generated content."""
        
        try:
            # Extract findings from results for analysis
            findings = []
            suggestions = []
            quality_score = None
            
            # Parse different result structures
            if isinstance(results, dict):
                # Check for orchestrator results structure
                if 'orchestrator_results' in results:
                    orchestrator_data = results['orchestrator_results']
                    if 'agent_results' in orchestrator_data:
                        for agent_result in orchestrator_data['agent_results']:
                            if 'findings' in agent_result:
                                findings.extend(agent_result.get('findings', []))
                            if 'suggestions' in agent_result:
                                suggestions.extend(agent_result.get('suggestions', []))
                            if 'code_quality_score' in agent_result:
                                quality_score = agent_result['code_quality_score']
                
                # Direct findings in results
                if 'findings' in results:
                    findings.extend(results['findings'])
                if 'suggestions' in results:
                    suggestions.extend(results['suggestions'])
                if 'code_quality_score' in results:
                    quality_score = results['code_quality_score']
            
            # Use AI to generate professional email content
            return await self._generate_ai_email_content(
                email_type="repository_analysis",
                repo_name=repo_name,
                repo_url=repo_url,
                findings=findings,
                suggestions=suggestions,
                quality_score=quality_score,
                full_results=results
            )
            
        except Exception as e:
            logger.error(f"Error formatting repository analysis email: {str(e)}")
            # Generate simple fallback email using AI
            return await self._generate_ai_fallback_email(repo_name, repo_url, results, "Repository Analysis")
    
    async def _generate_ai_email_content(self, email_type: str, repo_name: str, repo_url: str, 
                                       findings: List[Dict], suggestions: List[str], 
                                       quality_score: Optional[float], full_results: Dict) -> Dict[str, str]:
        """Generate professional email content using AI/LLM."""
        
        # Prepare analysis summary for AI
        analysis_summary = {
            "total_findings": len(findings),
            "critical_count": len([f for f in findings if f.get('severity') == 'critical']),
            "high_count": len([f for f in findings if f.get('severity') == 'high']),
            "medium_count": len([f for f in findings if f.get('severity') == 'medium']),
            "low_count": len([f for f in findings if f.get('severity') == 'low']),
            "security_issues": len([f for f in findings if f.get('category') == 'security']),
            "performance_issues": len([f for f in findings if f.get('category') == 'performance']),
            "quality_issues": len([f for f in findings if f.get('category') == 'quality']),
            "quality_score": quality_score
        }
        
        # Get top priority findings for detailed inclusion
        priority_findings = []
        critical_findings = [f for f in findings if f.get('severity') == 'critical'][:3]
        high_findings = [f for f in findings if f.get('severity') == 'high'][:2]
        priority_findings.extend(critical_findings)
        priority_findings.extend(high_findings)
        
        prompt = f"""
You are a Senior Software Engineer writing a professional code review email report. Generate a comprehensive yet concise email that developers will find actionable and valuable.

REPOSITORY INFORMATION:
- Name: {repo_name}
- URL: {repo_url}

ANALYSIS SUMMARY:
{json.dumps(analysis_summary, indent=2)}

PRIORITY FINDINGS (Top Issues):
{json.dumps(priority_findings, indent=2, default=str)}

TOP SUGGESTIONS:
{json.dumps(suggestions[:5], indent=2) if suggestions else "No specific suggestions provided"}

REQUIREMENTS:
1. Generate a professional email with clear structure and actionable content
2. Create an engaging subject line that indicates urgency/priority appropriately
3. Write in a collaborative, constructive tone (like a senior engineer's code review)
4. Focus on the most critical issues first, with specific details
5. For each major finding, include:
   - Clear issue description
   - File location and line number
   - Impact explanation
   - Specific fix recommendation
6. Include an action plan section with prioritized next steps
7. Add repository statistics and quality insights
8. Keep it professional but approachable
9. Use emojis sparingly for visual organization
10. Structure the email with clear sections and good readability

EMAIL SECTIONS TO INCLUDE:
- Brief executive summary
- Critical issues that need immediate attention
- High priority recommendations
- Quick wins and easy improvements
- Repository health overview
- Recommended next actions
- Supportive closing

Generate the email in this format:
SUBJECT: [Your suggested subject line]

BODY: [Complete HTML email content with professional styling, tables for findings, inline CSS, and proper structure]

Requirements for HTML email:
- Use inline CSS for maximum email client compatibility
- Create a professional layout with header, main content, and footer
- Use appropriate colors: Critical (red/orange), High (yellow), Medium (blue), Low (green)
- Include tables or structured divs for findings
- Make it visually appealing and easy to scan
- Use proper HTML structure (DOCTYPE, head, body)
- Style should be modern and professional

Make the email informative, actionable, and visually professional. Focus on helping the developer improve their code effectively.
"""
        
        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)
        
        # Parse AI response
        try:
            if "SUBJECT:" in response_text and "BODY:" in response_text:
                parts = response_text.split("BODY:", 1)
                subject_part = parts[0].replace("SUBJECT:", "").strip()
                body_part = parts[1].strip()
                
                # Clean up HTML code blocks from AI response
                body_part = self._clean_html_code_blocks(body_part)
                
                return {"subject": subject_part, "body": body_part}
            else:
                # Fallback parsing
                lines = response_text.split('\n')
                subject = f"🔍 Code Analysis Complete - {repo_name}"
                body = response_text
                
                # Try to extract subject if present
                for line in lines[:5]:  # Check first few lines
                    if line.lower().startswith('subject:'):
                        subject = line.split(':', 1)[1].strip()
                        body = '\n'.join(lines[lines.index(line)+1:]).strip()
                        break
                
                return {"subject": subject, "body": body}
                
        except Exception as e:
            logger.error(f"Error parsing AI email response: {str(e)}")
            # Generate structured fallback
            return await self._generate_ai_fallback_email(repo_name, repo_url, full_results, email_type)
    
    async def _generate_ai_fallback_email(self, repo_name: str, repo_url: str, results: Dict, email_type: str) -> Dict[str, str]:
        """Generate a fallback email using AI when main generation fails."""
        
        prompt = f"""
Generate a professional {email_type.replace('_', ' ').title()} email for a code repository analysis.

Repository: {repo_name}
URL: {repo_url}

Analysis Results Summary:
{json.dumps(results, indent=2, default=str)[:1500]}...

Create a concise, professional email that:
1. Has an appropriate subject line
2. Summarizes the analysis completion
3. Highlights key findings or results
4. Provides next steps
5. Is written in a professional but friendly tone
6. Uses plain text formatting (NO HTML tags)

Format as:
SUBJECT: [subject line]

BODY: [email content]
"""
        
        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)
        
        # Parse response
        try:
            if "SUBJECT:" in response_text and "BODY:" in response_text:
                parts = response_text.split("BODY:", 1)
                subject = parts[0].replace("SUBJECT:", "").strip()
                body = parts[1].strip()
                return {"subject": subject, "body": body}
            else:
                return {
                    "subject": f"📧 {email_type.replace('_', ' ').title()} Complete - {repo_name}",
                    "body": response_text
                }
        except Exception:
            return {
                "subject": f"📧 {email_type.replace('_', ' ').title()} Complete - {repo_name}",
                "body": f"""
{email_type.replace('_', ' ').title()} Complete

Repository: {repo_name}
URL: {repo_url}

The analysis has been completed for your repository. Please review the results and take appropriate action based on the findings.

Results summary: {len(str(results))} characters of analysis data generated.

Generated by AI Code Review System
{datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
"""
            }
    
    # NOTE: HTML-based email methods have been replaced with AI-generated plain text emails
    # The following methods are kept for reference but not used in the current implementation
    
    def _build_structured_email_html(self, repo_name: str, repo_url: str, findings: List[Dict], 
                                   suggestions: List[str], quality_score: Optional[float], 
                                   full_results: Dict) -> str:
        """DEPRECATED: Build a structured HTML email - replaced with AI-generated content."""
        logger.warning("HTML email generation is deprecated. Using AI-generated plain text emails instead.")
        
        # This method is kept for backward compatibility but should not be used
        # All email generation now uses AI/LLM to create professional plain text emails
        return f"""
This HTML email method has been replaced with AI-generated plain text emails.

Repository: {repo_name}
URL: {repo_url}
Findings: {len(findings)} issues found
Quality Score: {quality_score or 'N/A'}

Please use the AI-generated email methods instead.
"""
    
    def _format_finding_html(self, finding: Dict, severity_class: str) -> str:
        """DEPRECATED: Format a single finding as HTML - replaced with AI-generated content."""
        logger.warning("HTML finding formatting is deprecated. Using AI-generated plain text instead.")
        
        # Return simple text version for backward compatibility
        title = finding.get('title', 'Code Issue')
        description = finding.get('description', 'No description available')
        file_path = finding.get('file_path', 'Unknown file')
        line_number = finding.get('line_number', 'Unknown')
        
        return f"""
{severity_class.upper()}: {title}
Description: {description}
Location: {file_path} (Line {line_number})
---
"""
    
    def _format_repository_stats_html(self, results: Dict) -> str:
        """DEPRECATED: Format repository statistics as HTML - replaced with AI-generated content."""
        logger.warning("HTML stats formatting is deprecated. Using AI-generated plain text instead.")
        
        # Return simple text version for backward compatibility
        try:
            analysis_data = results.get('analysis_data', {})
            total_files = analysis_data.get('total_files', 'Unknown')
            languages = analysis_data.get('languages', {})
            
            return f"""
Repository Statistics:
- Files Analyzed: {total_files}
- Languages: {', '.join(list(languages.keys())[:3])}
"""
        except Exception as e:
            return f"Statistics unavailable: {str(e)}"
    
    def _generate_fallback_email(self, repo_name: str, repo_url: str, results: Dict, email_type: str) -> Dict[str, str]:
        """Generate a simple fallback email when advanced formatting fails - now uses plain text instead of HTML."""
        subject = f"📧 {email_type} Complete - {repo_name}"
        
        # Extract key information from results
        total_files = results.get('analysis_data', {}).get('total_files', 'Unknown')
        findings = results.get('findings', [])
        critical_count = len([f for f in findings if f.get('severity') == 'critical'])
        high_count = len([f for f in findings if f.get('severity') == 'high'])
        
        body = f"""
{email_type} Complete - {repo_name}

Repository: {repo_name}
URL: {repo_url}
Analysis Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}

SUMMARY:
- Files Analyzed: {total_files}
- Total Issues Found: {len(findings)}
- Critical Issues: {critical_count}
- High Priority Issues: {high_count}

The {email_type.lower()} has been completed for your repository. Please review the findings and take appropriate action for any critical or high-priority issues identified.

For detailed analysis results, please check the full report or contact your development team.

---
Generated by AI Code Review System
Need assistance? Contact your development team.
"""
        
        return {"subject": subject, "body": body}
    
    async def _format_pr_review_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format email for PR review completion using AI generation."""
        
        # Extract PR-specific information
        pr_info = results.get("pr_info", {})
        pr_number = pr_info.get("number", "Unknown")
        pr_title = pr_info.get("title", "Pull Request")
        
        prompt = f"""
You are a Senior Code Reviewer writing a Pull Request review email. Generate a professional, actionable PR review summary.

PULL REQUEST INFORMATION:
- Repository: {repo_name}
- URL: {repo_url}
- PR Number: #{pr_number}
- PR Title: {pr_title}

PR REVIEW RESULTS:
{json.dumps(results, indent=2, default=str)}

REQUIREMENTS:
1. Write like an experienced tech lead reviewing a pull request
2. Provide clear recommendation: Approve, Request Changes, or Comment Only
3. Focus on actionable feedback with specific file/line references
4. Include both positive aspects and areas for improvement
5. Structure with clear sections for easy scanning
6. Use professional but collaborative tone
7. Include specific next steps for the developer
8. Generate HTML email with professional styling and inline CSS

EMAIL SECTIONS:
- PR Summary and Overall Assessment
- Risk Level (Low/Medium/High) based on findings
- Issues to Address (if any)
- What's Working Well (positive feedback)
- Recommendation (Approve/Request Changes/Comment)
- Action Items for Developer
- Additional Notes or Resources

Format as:
SUBJECT: [PR review subject with clear status]

BODY: [Complete HTML email with professional styling, tables for findings, and clear visual hierarchy]

Make it constructive and helpful for the developer with proper HTML formatting.
"""

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse AI response
        return self._parse_ai_email_response(response_text, f"🔍 PR Review Complete - #{pr_number} - {repo_name}")
    
    async def _format_documentation_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format email for documentation generation completion using AI generation."""
        
        prompt = f"""
You are a Technical Documentation Specialist writing a documentation completion report. Generate a professional email about documentation generation results.

REPOSITORY INFORMATION:
- Name: {repo_name}
- URL: {repo_url}

DOCUMENTATION RESULTS:
{json.dumps(results, indent=2, default=str)}

REQUIREMENTS:
1. Write a professional email about documentation generation completion
2. Summarize what types of documentation were created
3. Highlight coverage metrics and quality assessment
4. Provide actionable next steps for documentation usage
5. Include recommendations for maintenance and improvement
6. Use clear, professional tone suitable for developers and project managers
7. Structure with logical sections for easy reading
8. Generate HTML email with professional styling and clear visual sections

EMAIL SECTIONS:
- Documentation Generation Summary
- Coverage and Quality Metrics
- Generated Documentation Types
- Access and Usage Instructions
- Recommended Next Steps
- Maintenance Guidelines

Format as:
SUBJECT: [documentation completion subject]

BODY: [Complete HTML email with professional styling, clear sections, and visual hierarchy]

Make it informative and actionable for the development team with proper HTML formatting.
"""

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse AI response
        return self._parse_ai_email_response(response_text, f"📚 Documentation Generated - {repo_name}")
    
    async def _format_critical_alert_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format email for critical security alerts using AI generation."""
        
        # Extract critical security findings
        critical_findings = []
        if isinstance(results, dict):
            all_findings = results.get('findings', [])
            critical_findings = [f for f in all_findings if f.get('severity') == 'critical' and f.get('category') == 'security']
        
        prompt = f"""
You are a Security Incident Response Engineer writing an URGENT security alert email. Generate a critical security notification that demands immediate action.

REPOSITORY INFORMATION:
- Name: {repo_name}
- URL: {repo_url}

CRITICAL SECURITY RESULTS:
{json.dumps(results, indent=2, default=str)}

CRITICAL SECURITY FINDINGS:
{json.dumps(critical_findings, indent=2, default=str) if critical_findings else "No specific critical findings extracted"}

REQUIREMENTS - URGENT SECURITY ALERT:
1. Write with URGENT tone that conveys the severity and need for immediate action
2. Focus on specific vulnerabilities and their immediate risks
3. Provide clear, actionable remediation steps with priorities
4. Include impact assessment and potential consequences
5. Give specific timelines for remediation
6. Use security-focused language appropriate for incident response
7. Structure for quick scanning during security incidents
8. Generate HTML email with urgent styling, red alerts, and clear visual priority

EMAIL SECTIONS:
- URGENT ALERT HEADER with severity level
- Executive Summary (2-3 lines max)
- Critical Vulnerabilities Detected (specific issues)
- Immediate Risk Assessment
- REQUIRED ACTIONS (prioritized steps with timelines)
- Verification Steps
- Escalation Information
- Follow-up Requirements

Format as:
SUBJECT: [URGENT security alert subject - clear action required]

BODY: [Complete URGENT HTML security alert with red styling, alert boxes, and clear visual hierarchy]

Use language that conveys urgency while remaining professional and actionable with proper HTML formatting.
"""

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse AI response
        return self._parse_ai_email_response(response_text, f"🚨 CRITICAL SECURITY ALERT - {repo_name} - IMMEDIATE ACTION REQUIRED")
    
    async def _format_general_notification_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format general notification email using AI generation."""
        
        prompt = f"""
You are a Code Quality Assistant writing a friendly code review summary email. Generate a helpful notification about completed analysis.

REPOSITORY INFORMATION:
- Name: {repo_name}
- URL: {repo_url}

ANALYSIS RESULTS:
{json.dumps(results, indent=2, default=str)}

REQUIREMENTS:
1. Write in a friendly, encouraging tone like a helpful senior developer
2. Provide a balanced view of what's working well and what could improve
3. Focus on actionable, practical suggestions rather than theoretical advice
4. Include specific examples where possible
5. Make it motivating and supportive for the developer
6. Structure for easy reading and quick action
7. Generate HTML email with friendly styling, colors, and supportive visual design

EMAIL SECTIONS:
- Brief analysis summary with positive tone
- What's Working Well (highlight strengths)
- Areas for Improvement (constructive suggestions)
- Quick Wins (easy improvements)
- Code Health Overview (metrics if available)
- Recommended Next Steps
- Encouragement and support

Format as:
SUBJECT: [friendly, encouraging subject about code improvements]

BODY: [Complete helpful HTML email with supportive styling, positive colors, and clear structure]

Keep the tone supportive and constructive, like a mentor providing helpful feedback with proper HTML formatting.
"""

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse AI response
        return self._parse_ai_email_response(response_text, f"📧 Code Review Complete - {repo_name}")
    
    def _clean_html_code_blocks(self, content: str) -> str:
        """Remove ```html``` code block markers from AI-generated content."""
        import re
        
        # Remove ```html and ``` markers
        content = re.sub(r'^```html\s*\n?', '', content, flags=re.MULTILINE)
        content = re.sub(r'^```\s*$', '', content, flags=re.MULTILINE)
        content = re.sub(r'```\s*$', '', content)
        
        # Clean up any remaining markdown code block markers
        content = re.sub(r'^```.*?\n', '', content, flags=re.MULTILINE)
        
        # Trim whitespace
        content = content.strip()
        
        return content
    
    def _parse_ai_email_response(self, response_text: str, fallback_subject: str) -> Dict[str, str]:
        """Parse AI-generated email response into subject and body."""
        try:
            if "SUBJECT:" in response_text and "BODY:" in response_text:
                parts = response_text.split("BODY:", 1)
                subject = parts[0].replace("SUBJECT:", "").strip()
                body = parts[1].strip()
                
                # Clean up HTML code blocks
                body = self._clean_html_code_blocks(body)
                
                return {"subject": subject, "body": body}
            else:
                # Try alternative parsing
                lines = response_text.split('\n')
                subject = fallback_subject
                body = response_text
                
                # Look for subject in first few lines
                for i, line in enumerate(lines[:5]):
                    if line.lower().startswith('subject:'):
                        subject = line.split(':', 1)[1].strip()
                        body = '\n'.join(lines[i+1:]).strip()
                        break
                
                # Clean up HTML code blocks
                body = self._clean_html_code_blocks(body)
                
                return {"subject": subject, "body": body}
                
        except Exception as e:
            logger.error(f"Error parsing AI email response: {str(e)}")
            return {
                "subject": fallback_subject,
                "body": f"""
Email Generation Complete

The analysis has been completed for your repository.

Repository: {fallback_subject.split(' - ')[-1] if ' - ' in fallback_subject else 'Unknown'}

Please review the results and take appropriate action based on the findings.

Generated by AI Code Review System
{datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}

Raw Response:
{response_text[:500]}...
"""
            }
    
    def _format_critical_issues_html(self, findings: List[Dict]) -> str:
        """DEPRECATED: Format critical issues as HTML - replaced with AI-generated content."""
        logger.warning("HTML critical issues formatting is deprecated. Using AI-generated plain text instead.")
        
        critical_issues = [f for f in findings if f.get("severity") == "critical"]
        
        if not critical_issues:
            return "No critical issues found."
        
        # Return simple text version for backward compatibility
        result = "CRITICAL ISSUES:\n"
        for i, issue in enumerate(critical_issues[:5], 1):
            result += f"""
{i}. {issue.get('title', 'Critical Issue')}
   File: {issue.get('file_path', 'Unknown file')}
   Description: {issue.get('description', 'No description available')}
   Suggestion: {issue.get('suggestion', 'Manual review required')}
"""
        
        if len(critical_issues) > 5:
            result += f"... and {len(critical_issues) - 5} more critical issues.\n"
        
        return result
    
    async def _send_email(self, recipient: str, subject: str, body: str, access_token: str) -> bool:
        """Send email via Microsoft Graph API."""
        try:
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json'
            }
            
            # Build message payload. When using app-only (client credentials) we must
            # call the /users/{userPrincipalName}/sendMail endpoint instead of /me/sendMail
            email_data = {
                "message": {
                    "subject": subject,
                    "body": {"contentType": "HTML", "content": body},
                    "toRecipients": [{"emailAddress": {"address": recipient}}]
                }
            }

            # Determine endpoint. Prefer sending as the configured notification sender.
            sender = self.settings.notification_email_from
            # URL-encode the sender just in case
            from urllib.parse import quote
            sender_encoded = quote(sender, safe='')

            endpoint = f"https://graph.microsoft.com/v1.0/users/{sender_encoded}/sendMail"

            # Send email via Graph API
            response = requests.post(endpoint, headers=headers, json=email_data, timeout=30)

            result = {
                "status_code": response.status_code,
                "response_text": response.text,
                "endpoint": endpoint,
            }

            if response.status_code in (200, 202):
                logger.info(f"Email sent successfully to {recipient} (status={response.status_code})")
                result["success"] = True
                return result
            else:
                # Log detailed error and include in return value
                logger.error(f"Failed to send email: {response.status_code} - {response.text}")
                result["success"] = False
                # Helpful guidance for common error
                if response.status_code == 400 and "/me request is only valid" in response.text:
                    result["note"] = (
                        "You're using an app-only token. Use the /users/{user}/sendMail endpoint "
                        "or configure delegated authentication. Ensure your Azure AD app has the "
                        "Mail.Send application permission and admin consent."
                    )
                return result
                
        except Exception as e:
            logger.error(f"Error sending email: {str(e)}")
            return {
                "success": False,
                "status_code": 500,
                "response_text": str(e),
                "endpoint": "unknown",
                "error": str(e)
            }
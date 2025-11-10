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
        """Format email for repository analysis completion using LLM generation."""
        
        # Use LLM to generate comprehensive email content
        prompt = f"""
        Act as a Senior Software Engineer writing a code-focused email report. Generate a professional HTML email that emphasizes actionable code improvements:

        Repository: {repo_name} ({repo_url})

        Analysis Results:
        {json.dumps(results, indent=2, default=str)}

        Requirements (CODE-ASSISTANT FOCUSED):
        1. Create an HTML email (inline CSS) that acts like a pair-programming session summary.
        2. Start with 1-line summary, then jump to "🔍 Key Code Issues Found" section.
        3. For EACH finding, include:
           - Issue title with severity badge (🔴 Critical, 🟡 Medium, etc.)
           - One-sentence explanation
           - "❌ Current Code:" with problematic code in <pre><code> block
           - "✅ Suggested Fix:" with corrected code in <pre><code> block
           - File path and line number reference
        4. Add "🚀 Priority Action Items" section with 3-5 numbered steps.
        5. Keep explanatory text minimal - focus on showing actual code changes.
        6. Use syntax highlighting hints in code blocks (```python, ```csharp, etc.)
        7. Include a brief repo stats summary (languages, files, quality score if available).

        Style: Professional but developer-friendly, like a senior engineer's code review comments.

        Generate both:
        EMAIL_SUBJECT: [concise subject focusing on findings count and severity]
        EMAIL_BODY: [complete HTML with inline styles, emphasizing code examples]
        """

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse the LLM response to extract subject and body
        try:
            lines = response_text.split('\n')
            subject = ""
            body = ""
            
            subject_found = False
            body_found = False
            
            for line in lines:
                if line.startswith('EMAIL_SUBJECT:'):
                    subject = line.replace('EMAIL_SUBJECT:', '').strip()
                    subject_found = True
                elif line.startswith('EMAIL_BODY:'):
                    body_found = True
                elif body_found:
                    body += line + '\n'
            
            # Fallback if parsing fails
            if not subject_found:
                subject = f"✅ Repository Analysis Complete - {repo_name}"
            
            if not body_found or not body.strip():
                body = f"""
                <html><body style="font-family: Arial, sans-serif;">
                <h2>🔍 Repository Analysis Complete</h2>
                <p>Analysis completed for repository: <strong>{repo_name}</strong></p>
                <p>Repository URL: <a href="{repo_url}">{repo_url}</a></p>
                <h3>Analysis Results:</h3>
                <pre>{json.dumps(results, indent=2, default=str)}</pre>
                <p><em>Generated by AI Code Review System - {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</em></p>
                </body></html>
                """
            
        except Exception as e:
            logger.error(f"Error parsing LLM email response: {str(e)}")
            # Fallback email
            subject = f"✅ Repository Analysis Complete - {repo_name}"
            body = f"""
            <html><body style="font-family: Arial, sans-serif; color: #333;">
            <h2>🔍 Repository Analysis Complete</h2>
            <p>Analysis completed for repository: <strong>{repo_name}</strong></p>
            <p>Repository URL: <a href="{repo_url}">{repo_url}</a></p>
            <h3>Analysis Results:</h3>
            <pre style="background: #f5f5f5; padding: 10px; border-radius: 5px;">{json.dumps(results, indent=2, default=str)}</pre>
            <p><em>Generated by AI Code Review System - {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</em></p>
            </body></html>
            """
        
        return {"subject": subject, "body": body.strip()}
    
    async def _format_pr_review_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format email for PR review completion using LLM generation."""
        
        prompt = f"""
        Act as a Senior Code Reviewer writing a Pull Request review email. Generate an HTML email that provides specific, actionable code feedback:

        Repository: {repo_name} ({repo_url})

        PR Review Results:
        {json.dumps(results, indent=2, default=str)}

        Requirements (PULL REQUEST REVIEW FOCUSED):
        1. Create an HTML email (inline CSS) that reads like a thorough GitHub PR review.
        2. Start with PR summary line and overall risk assessment (🟢 Low | 🟡 Medium | 🔴 High).
        3. Add "⚠️ Issues to Address" section with each finding showing:
           - Issue type and severity with emoji indicators
           - Specific file path and line numbers
           - "Before:" code block showing current implementation
           - "After:" code block showing recommended fix
           - Brief rationale (1 sentence)
        4. Include "✅ What's Good" section highlighting positive aspects of the PR.
        5. Add "🎯 Recommendation" section with clear decision: 
           - ✅ Approve | 🔄 Request Changes | 💬 Comment Only
        6. Provide "📋 Checklist for Developer" with specific action items.
        7. Use GitHub-style code review language and formatting.
        8. Focus heavily on showing exact code changes needed.

        Style: Direct, constructive feedback like an experienced team lead's PR review.

        Generate both:
        EMAIL_SUBJECT: [PR-focused subject with recommendation status]
        EMAIL_BODY: [complete HTML with extensive code examples and specific guidance]
        """

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse LLM response
        try:
            lines = response_text.split('\n')
            subject = ""
            body = ""
            
            subject_found = False
            body_found = False
            
            for line in lines:
                if line.startswith('EMAIL_SUBJECT:'):
                    subject = line.replace('EMAIL_SUBJECT:', '').strip()
                    subject_found = True
                elif line.startswith('EMAIL_BODY:'):
                    body_found = True
                elif body_found:
                    body += line + '\n'
            
            # Fallbacks
            if not subject_found:
                pr_info = results.get("pr_info", {})
                pr_number = pr_info.get("number", "Unknown")
                subject = f"🔍 PR Review Complete - #{pr_number} - {repo_name}"
            
            if not body_found or not body.strip():
                body = f"""
                <html><body style="font-family: Arial, sans-serif;">
                <h2>🔍 Pull Request Review Complete</h2>
                <p>PR review completed for repository: <strong>{repo_name}</strong></p>
                <p>Repository URL: <a href="{repo_url}">{repo_url}</a></p>
                <h3>Review Results:</h3>
                <pre>{json.dumps(results, indent=2, default=str)}</pre>
                <p><em>Generated by AI Code Review System - {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</em></p>
                </body></html>
                """
            
        except Exception as e:
            logger.error(f"Error parsing LLM PR email response: {str(e)}")
            subject = f"🔍 PR Review Complete - {repo_name}"
            body = f"""
            <html><body style="font-family: Arial, sans-serif;">
            <h2>🔍 Pull Request Review Complete</h2>
            <p>PR review completed for repository: <strong>{repo_name}</strong></p>
            <h3>Review Results:</h3>
            <pre style="background: #f5f5f5; padding: 10px;">{json.dumps(results, indent=2, default=str)}</pre>
            </body></html>
            """
        
        return {"subject": subject, "body": body.strip()}
    
    async def _format_documentation_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format email for documentation generation completion using LLM generation."""
        
        prompt = f"""
        Generate a professional HTML email report for completed documentation generation. Use the following data:

        Repository Information:
        - Name: {repo_name}
        - URL: {repo_url}

        Documentation Results:
        {json.dumps(results, indent=2, default=str)}

        Requirements:
        1. Create a professional HTML email with inline CSS styling
        2. Summarize what documentation was generated
        3. Show documentation coverage metrics
        4. List specific documentation types created
        5. Provide next steps and recommendations
        6. Include sections for:
           - Documentation Summary
           - Coverage Metrics
           - Generated Content Types
           - Quality Assessment
           - Usage Instructions
           - Next Steps and Recommendations
        7. Use appropriate emojis and professional styling
        8. Make it actionable and informative

        Format as:
        EMAIL_SUBJECT: [subject here]
        EMAIL_BODY: [complete HTML here]
        """

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse LLM response
        try:
            lines = response_text.split('\n')
            subject = ""
            body = ""
            
            subject_found = False
            body_found = False
            
            for line in lines:
                if line.startswith('EMAIL_SUBJECT:'):
                    subject = line.replace('EMAIL_SUBJECT:', '').strip()
                    subject_found = True
                elif line.startswith('EMAIL_BODY:'):
                    body_found = True
                elif body_found:
                    body += line + '\n'
            
            if not subject_found:
                subject = f"📚 Documentation Generated - {repo_name}"
            
            if not body_found or not body.strip():
                body = f"""
                <html><body style="font-family: Arial, sans-serif;">
                <h2>📚 Documentation Generation Complete</h2>
                <p>Documentation generated for repository: <strong>{repo_name}</strong></p>
                <p>Repository URL: <a href="{repo_url}">{repo_url}</a></p>
                <h3>Documentation Results:</h3>
                <pre>{json.dumps(results, indent=2, default=str)}</pre>
                <p><em>Generated by AI Code Review System - {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</em></p>
                </body></html>
                """
            
        except Exception as e:
            logger.error(f"Error parsing LLM documentation email response: {str(e)}")
            subject = f"📚 Documentation Generated - {repo_name}"
            body = f"""<html><body><h2>Documentation Complete</h2><p>Repository: {repo_name}</p></body></html>"""
        
        return {"subject": subject, "body": body.strip()}
    
    async def _format_critical_alert_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format email for critical security alerts using LLM generation."""
        
        prompt = f"""
        Act as a Security Engineer writing an URGENT security alert email. Generate an HTML email that provides immediate, actionable security guidance:

        Repository: {repo_name} ({repo_url})

        Critical Security Results:
        {json.dumps(results, indent=2, default=str)}

        Requirements (CRITICAL SECURITY ALERT):
        1. Create an URGENT HTML email (red/orange colors, bold styling) that demands immediate attention.
        2. Start with "🚨 CRITICAL SECURITY ALERT" header and severity assessment.
        3. Add "⚠️ Vulnerabilities Detected" section showing each critical issue:
           - Vulnerability type (SQL Injection, XSS, etc.) with CVSS score if available
           - Vulnerable code location (file + line number)
           - "🔓 Vulnerable Code:" block showing problematic implementation
           - "🔒 Secure Fix:" block showing corrected implementation
           - Risk explanation in 1-2 sentences
        4. Include "💥 Immediate Impact" section explaining potential consequences.
        5. Add "🎯 URGENT ACTION REQUIRED" section with numbered steps:
           - Immediate mitigation steps
           - Code fixes to implement
           - Testing verification steps
           - Timeline for remediation
        6. Include "📞 Need Help?" section with escalation contacts.
        7. Use prominent visual styling (red borders, bold text, warning emojis).
        8. Focus on specific code changes needed rather than general security advice.

        Style: Urgent but professional, like a security team's incident response communication.

        Generate both:
        EMAIL_SUBJECT: [URGENT security alert with clear action needed]
        EMAIL_BODY: [complete urgent HTML with extensive security-focused code examples]
        """

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse LLM response
        try:
            lines = response_text.split('\n')
            subject = ""
            body = ""
            
            subject_found = False
            body_found = False
            
            for line in lines:
                if line.startswith('EMAIL_SUBJECT:'):
                    subject = line.replace('EMAIL_SUBJECT:', '').strip()
                    subject_found = True
                elif line.startswith('EMAIL_BODY:'):
                    body_found = True
                elif body_found:
                    body += line + '\n'
            
            if not subject_found:
                subject = f"🚨 CRITICAL SECURITY ALERT - {repo_name} - IMMEDIATE ACTION REQUIRED"
            
            if not body_found or not body.strip():
                body = f"""
                <html><body style="font-family: Arial, sans-serif;">
                <h1 style="color: #dc3545;">🚨 CRITICAL SECURITY ALERT</h1>
                <p><strong>Critical security issues detected in repository: {repo_name}</strong></p>
                <p>Repository URL: <a href="{repo_url}">{repo_url}</a></p>
                <h3>Critical Issues:</h3>
                <pre style="background: #f8d7da; padding: 10px; border: 1px solid #f5c6cb;">{json.dumps(results, indent=2, default=str)}</pre>
                <p style="color: #dc3545;"><strong>IMMEDIATE ACTION REQUIRED</strong></p>
                <p><em>Generated by AI Code Review System - {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</em></p>
                </body></html>
                """
            
        except Exception as e:
            logger.error(f"Error parsing LLM critical alert email response: {str(e)}")
            subject = f"🚨 CRITICAL SECURITY ALERT - {repo_name}"
            body = f"""<html><body><h1 style="color:red;">CRITICAL SECURITY ALERT</h1><p>Repository: {repo_name}</p></body></html>"""
        
        return {"subject": subject, "body": body.strip()}
    
    async def _format_general_notification_email(self, results: Dict, repo_name: str, repo_url: str) -> Dict[str, str]:
        """Format general notification email using LLM generation."""
        
        prompt = f"""
        Act as a Code Quality Assistant writing a concise code review summary email. Generate an HTML email focused on actionable developer guidance:

        Repository: {repo_name} ({repo_url})

        Analysis Results:
        {json.dumps(results, indent=2, default=str)}

        Requirements (DEVELOPER-FOCUSED NOTIFICATION):
        1. Create a compact HTML email (inline CSS) that acts like a automated code review summary.
        2. Start with one-line analysis summary and quality score if available.
        3. Add "🔍 Top Issues to Fix" section (limit to 4-6 most important):
           - Each issue: brief title + severity indicator
           - Show problematic code pattern in <pre><code> block (3-5 lines)
           - Show improved version in <pre><code> block (3-5 lines)
           - Include file reference
        4. Add "⚡ Quick Wins" section listing 3-4 easy improvements.
        5. Include "📈 Code Health Summary" with metrics (if available):
           - Files analyzed, issues found, quality score
           - Language breakdown, test coverage insights
        6. End with "🎯 Recommended Next Actions" (2-4 prioritized steps).
        7. Keep the tone helpful and encouraging, like a mentor's guidance.
        8. Emphasize practical, implementable suggestions over theoretical advice.

        Style: Friendly but professional, like a senior developer's helpful feedback during a code walkthrough.

        Generate both:
        EMAIL_SUBJECT: [friendly subject focusing on code improvements available]
        EMAIL_BODY: [complete HTML emphasizing practical code examples and guidance]
        """

        message = self.create_message(prompt)
        response = await self.run_analysis([message])
        response_text = response.text if hasattr(response, 'text') else str(response)

        # Parse LLM response
        try:
            lines = response_text.split('\n')
            subject = ""
            body = ""
            
            subject_found = False
            body_found = False
            
            for line in lines:
                if line.startswith('EMAIL_SUBJECT:'):
                    subject = line.replace('EMAIL_SUBJECT:', '').strip()
                    subject_found = True
                elif line.startswith('EMAIL_BODY:'):
                    body_found = True
                elif body_found:
                    body += line + '\n'
            
            if not subject_found:
                subject = f"📧 Code Review Complete - {repo_name}"
            
            if not body_found or not body.strip():
                body = f"""
                <html><body style="font-family: Arial, sans-serif;">
                <h2>📧 Code Review Notification</h2>
                <p>Code review completed for repository: <strong>{repo_name}</strong></p>
                <p>Repository URL: <a href="{repo_url}">{repo_url}</a></p>
                <h3>Analysis Results:</h3>
                <pre>{json.dumps(results, indent=2, default=str)}</pre>
                <p><em>Generated by AI Code Review System - {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</em></p>
                </body></html>
                """
            
        except Exception as e:
            logger.error(f"Error parsing LLM general email response: {str(e)}")
            subject = f"📧 Code Review Complete - {repo_name}"
            body = f"""<html><body><h2>Code Review Complete</h2><p>Repository: {repo_name}</p></body></html>"""
        
        return {"subject": subject, "body": body.strip()}
    
    def _format_critical_issues_html(self, findings: List[Dict]) -> str:
        """Format critical issues as HTML."""
        critical_issues = [f for f in findings if f.get("severity") == "critical"]
        
        if not critical_issues:
            return ""
        
        html = "<ul>"
        for issue in critical_issues[:5]:  # Limit to 5 critical issues
            html += f"""
            <li style="margin: 10px 0; padding: 10px; background: #fff5f5; border-left: 4px solid #dc3545;">
                <strong>{issue.get('title', 'Critical Issue')}</strong><br>
                <span style="color: #666;">{issue.get('file_path', 'Unknown file')}</span><br>
                {issue.get('description', 'No description available')}<br>
                <em style="color: #28a745;">Suggestion: {issue.get('suggestion', 'Manual review required')}</em>
            </li>
            """
        html += "</ul>"
        
        if len(critical_issues) > 5:
            html += f"<p><em>... and {len(critical_issues) - 5} more critical issues.</em></p>"
        
        return html
    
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
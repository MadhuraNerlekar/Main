"""
Report generator for creating markdown formatted reconciliation reports.
"""

import logging
import requests
import smtplib
from datetime import datetime
from typing import List, Dict, Any, Optional
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from tabulate import tabulate
import os


class ReportGenerator:
    """Generator for creating and distributing reconciliation reports."""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the report generator.
        
        Args:
            config: Output configuration dictionary
        """
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def generate_markdown_report(self, discrepancies: List[Any], team_members: List[Any]) -> str:
        """
        Generate a comprehensive markdown report from discrepancies.
        
        Args:
            discrepancies: List of Discrepancy objects
            team_members: List of TeamMember objects
            
        Returns:
            Formatted markdown report as string
        """
        report_lines = []
        
        # Header
        report_lines.append("# Weekly Leave & Worklog Reconciliation Report")
        report_lines.append("")
        report_lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
        report_lines.append("")
        
        # Summary section
        if self.config.get('include_summary', True):
            summary = self._generate_summary(discrepancies, team_members)
            report_lines.extend(summary)
            report_lines.append("")
        
        # Main discrepancy table
        if discrepancies:
            report_lines.append("## Discrepancy Details")
            report_lines.append("")
            
            # Convert discrepancies to table format
            table_data = []
            for disc in discrepancies:
                table_data.append([
                    disc.employee_name,
                    disc.date.strftime('%Y-%m-%d'),
                    f"{disc.tempo_hours:.1f}" if disc.tempo_hours > 0 else "0",
                    disc.calendar_status,
                    disc.zoho_leave,
                    disc.discrepancy_note
                ])
            
            headers = ["Name", "Date", "Tempo Hours", "Calendar Status", "Zoho Leave", "Discrepancy Note"]
            
            # Generate markdown table
            markdown_table = tabulate(table_data, headers=headers, tablefmt="github")
            report_lines.append(markdown_table)
            report_lines.append("")
        else:
            report_lines.append("## ✅ No Discrepancies Found")
            report_lines.append("")
            report_lines.append("All worklog and leave data is consistent across systems.")
            report_lines.append("")
        
        # Breakdown by employee
        employee_breakdown = self._generate_employee_breakdown(discrepancies)
        if employee_breakdown:
            report_lines.extend(employee_breakdown)
            report_lines.append("")
        
        # Action items
        action_items = self._generate_action_items(discrepancies)
        if action_items:
            report_lines.extend(action_items)
            report_lines.append("")
        
        # Footer
        report_lines.extend(self._generate_footer())
        
        return "\n".join(report_lines)
    
    def _generate_summary(self, discrepancies: List[Any], team_members: List[Any]) -> List[str]:
        """Generate summary section of the report."""
        lines = ["## Summary"]
        lines.append("")
        
        total_discrepancies = len(discrepancies)
        affected_members = set(disc.employee_name for disc in discrepancies)
        
        lines.append(f"- **Total Discrepancies Found:** {total_discrepancies}")
        lines.append(f"- **Team Members Affected:** {len(affected_members)}")
        lines.append(f"- **Total Team Size:** {len(team_members)}")
        
        if affected_members:
            lines.append(f"- **Affected Members:** {', '.join(sorted(affected_members))}")
        
        # Discrepancy type breakdown
        type_counts = {}
        for disc in discrepancies:
            note_type = self._categorize_discrepancy(disc.discrepancy_note)
            type_counts[note_type] = type_counts.get(note_type, 0) + 1
        
        if type_counts:
            lines.append("")
            lines.append("### Discrepancy Types:")
            for disc_type, count in sorted(type_counts.items()):
                lines.append(f"- **{disc_type}:** {count}")
        
        return lines
    
    def _categorize_discrepancy(self, note: str) -> str:
        """Categorize discrepancy based on the note."""
        note_lower = note.lower()
        
        if "despite being marked out" in note_lower or "despite approved leave" in note_lower:
            return "Worked Despite Leave"
        elif "no hours logged and no leave recorded" in note_lower:
            return "Missing Data"
        elif "zoho leave, but no calendar entry" in note_lower:
            return "Calendar Missing"
        elif "calendar, but no zoho leave" in note_lower:
            return "Zoho Missing"
        elif "part day" in note_lower:
            return "Partial Work Day"
        else:
            return "Other"
    
    def _generate_employee_breakdown(self, discrepancies: List[Any]) -> List[str]:
        """Generate breakdown by employee."""
        if not discrepancies:
            return []
        
        lines = ["## Employee Breakdown"]
        lines.append("")
        
        # Group by employee
        employee_issues = {}
        for disc in discrepancies:
            if disc.employee_name not in employee_issues:
                employee_issues[disc.employee_name] = []
            employee_issues[disc.employee_name].append(disc)
        
        for employee, issues in sorted(employee_issues.items()):
            lines.append(f"### {employee}")
            lines.append("")
            
            for issue in sorted(issues, key=lambda x: x.date):
                lines.append(f"- **{issue.date.strftime('%Y-%m-%d')}:** {issue.discrepancy_note}")
                lines.append(f"  - Tempo Hours: {issue.tempo_hours:.1f}")
                lines.append(f"  - Calendar: {issue.calendar_status}")
                lines.append(f"  - Zoho: {issue.zoho_leave}")
            
            lines.append("")
        
        return lines
    
    def _generate_action_items(self, discrepancies: List[Any]) -> List[str]:
        """Generate recommended action items."""
        if not discrepancies:
            return []
        
        lines = ["## Recommended Actions"]
        lines.append("")
        
        # Group by action type
        actions = {
            "Calendar Updates": [],
            "Zoho Updates": [],
            "Worklog Reviews": [],
            "Employee Follow-ups": []
        }
        
        for disc in discrepancies:
            employee = disc.employee_name
            date = disc.date.strftime('%Y-%m-%d')
            note = disc.discrepancy_note.lower()
            
            if "calendar, but no zoho" in note:
                actions["Zoho Updates"].append(f"Add leave entry for {employee} on {date}")
            elif "zoho leave, but no calendar" in note:
                actions["Calendar Updates"].append(f"Add calendar entry for {employee} on {date}")
            elif "despite being marked out" in note or "despite approved leave" in note:
                actions["Worklog Reviews"].append(f"Review {employee}'s worklog for {date}")
            elif "no hours logged and no leave" in note:
                actions["Employee Follow-ups"].append(f"Follow up with {employee} about {date}")
        
        # Add non-empty action categories
        for action_type, items in actions.items():
            if items:
                lines.append(f"### {action_type}")
                lines.append("")
                for item in items:
                    lines.append(f"- {item}")
                lines.append("")
        
        return lines
    
    def _generate_footer(self) -> List[str]:
        """Generate report footer."""
        lines = ["---"]
        lines.append("")
        lines.append("*This report was automatically generated by the Leave Reconciliation System.*")
        lines.append("")
        lines.append("**Next Steps:**")
        lines.append("1. Review all discrepancies listed above")
        lines.append("2. Take appropriate corrective actions")
        lines.append("3. Update relevant systems (Jira, Calendar, Zoho)")
        lines.append("4. Follow up with affected team members")
        lines.append("")
        lines.append("For questions about this report, please contact the IT team.")
        
        return lines
    
    def send_to_slack(self, report: str, webhook_url: Optional[str] = None) -> bool:
        """
        Send report to Slack via webhook.
        
        Args:
            report: Markdown report content
            webhook_url: Slack webhook URL (optional, uses config if not provided)
            
        Returns:
            True if sent successfully
        """
        webhook = webhook_url or os.getenv('SLACK_WEBHOOK_URL') or self.config.get('slack_webhook')
        
        if not webhook:
            self.logger.warning("No Slack webhook URL configured")
            return False
        
        try:
            # Create a shorter summary for Slack
            summary = self._create_slack_summary(report)
            
            payload = {
                "text": "Weekly Leave Reconciliation Report",
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": "🕐 Weekly Leave Reconciliation Report"
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": summary
                        }
                    }
                ]
            }
            
            response = requests.post(webhook, json=payload)
            response.raise_for_status()
            
            self.logger.info("Report sent to Slack successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to send report to Slack: {e}")
            return False
    
    def _create_slack_summary(self, report: str) -> str:
        """Create a concise summary for Slack."""
        lines = report.split('\n')
        summary_lines = []
        
        # Extract key metrics
        for line in lines:
            if "Total Discrepancies Found:" in line:
                summary_lines.append(line.replace("- **", "").replace("**", ""))
            elif "Team Members Affected:" in line:
                summary_lines.append(line.replace("- **", "").replace("**", ""))
        
        if not summary_lines:
            summary_lines.append("No discrepancies found - all systems are in sync! ✅")
        
        summary_lines.append("\nFull report has been generated and saved.")
        
        return "\n".join(summary_lines)
    
    def send_email(self, report: str, recipients: Optional[List[str]] = None) -> bool:
        """
        Send report via email.
        
        Args:
            report: Report content
            recipients: Email recipients (optional, uses config if not provided)
            
        Returns:
            True if sent successfully
        """
        email_recipients = recipients or self.config.get('email_recipients', [])
        
        if not email_recipients:
            self.logger.warning("No email recipients configured")
            return False
        
        try:
            # Get SMTP configuration from environment
            smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
            smtp_port = int(os.getenv('SMTP_PORT', '587'))
            smtp_username = os.getenv('SMTP_USERNAME', '')
            smtp_password = os.getenv('SMTP_PASSWORD', '')
            
            if not smtp_username or not smtp_password:
                self.logger.warning("SMTP credentials not configured")
                return False
            
            # Create message
            msg = MIMEMultipart()
            msg['From'] = smtp_username
            msg['To'] = ', '.join(email_recipients)
            msg['Subject'] = f"Weekly Leave Reconciliation Report - {datetime.now().strftime('%Y-%m-%d')}"
            
            # Attach report
            msg.attach(MIMEText(report, 'plain'))
            
            # Send email
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls()
                server.login(smtp_username, smtp_password)
                server.send_message(msg)
            
            self.logger.info(f"Report sent via email to {len(email_recipients)} recipients")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to send email: {e}")
            return False
    
    def export_csv(self, discrepancies: List[Any], filename: str) -> bool:
        """
        Export discrepancies to CSV format.
        
        Args:
            discrepancies: List of discrepancy objects
            filename: Output filename
            
        Returns:
            True if exported successfully
        """
        try:
            import csv
            
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                
                # Write header
                writer.writerow([
                    'Employee Name',
                    'Date',
                    'Tempo Hours',
                    'Calendar Status',
                    'Zoho Leave',
                    'Discrepancy Note'
                ])
                
                # Write data
                for disc in discrepancies:
                    writer.writerow([
                        disc.employee_name,
                        disc.date.strftime('%Y-%m-%d'),
                        disc.tempo_hours,
                        disc.calendar_status,
                        disc.zoho_leave,
                        disc.discrepancy_note
                    ])
            
            self.logger.info(f"Discrepancies exported to {filename}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to export CSV: {e}")
            return False
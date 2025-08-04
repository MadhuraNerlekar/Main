#!/usr/bin/env python3
"""
Weekly Leave & Worklog Reconciliation Script

This script cross-checks time logged in Jira Tempo with leaves recorded in
Google Calendar and Zoho Leave to detect discrepancies and generate reports.
"""

import os
import sys
import yaml
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
import pandas as pd
from dotenv import load_dotenv
import schedule
import time

from integrations.jira_tempo import JiraTempoClient
from integrations.google_calendar import GoogleCalendarClient
from integrations.zoho_people import ZohoPeopleClient
from utils.name_matcher import NameMatcher
from utils.report_generator import ReportGenerator


@dataclass
class TeamMember:
    """Represents a team member with their various name variations."""
    name: str
    email: str
    jira_account_id: Optional[str] = None
    variations: List[str] = field(default_factory=list)


@dataclass
class WorklogEntry:
    """Represents a worklog entry from Jira Tempo."""
    employee_name: str
    date: datetime
    hours_logged: float
    description: Optional[str] = None


@dataclass
class CalendarEntry:
    """Represents a leave entry from Google Calendar."""
    employee_name: str
    start_date: datetime
    end_date: datetime
    title: str


@dataclass
class LeaveEntry:
    """Represents a leave entry from Zoho People."""
    employee_name: str
    start_date: datetime
    end_date: datetime
    leave_type: str
    status: str


@dataclass
class Discrepancy:
    """Represents a discrepancy found during reconciliation."""
    employee_name: str
    date: datetime
    tempo_hours: float
    calendar_status: str
    zoho_leave: str
    discrepancy_note: str


class LeaveReconciliationService:
    """Main service for performing leave and worklog reconciliation."""
    
    def __init__(self, config_path: str = "config.yaml"):
        """Initialize the reconciliation service."""
        load_dotenv()
        self.config = self._load_config(config_path)
        self.setup_logging()
        
        # Initialize API clients
        self.jira_client = JiraTempoClient(self.config['jira'])
        self.calendar_client = GoogleCalendarClient(self.config['google_calendar'])
        self.zoho_client = ZohoPeopleClient(self.config['zoho'])
        
        # Initialize utilities
        self.name_matcher = NameMatcher(self.config['team_members'])
        self.report_generator = ReportGenerator(self.config['output'])
        
        # Load team members
        self.team_members = [TeamMember(**member) for member in self.config['team_members']]
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        try:
            with open(config_path, 'r') as file:
                return yaml.safe_load(file)
        except FileNotFoundError:
            logging.error(f"Configuration file {config_path} not found")
            sys.exit(1)
        except yaml.YAMLError as e:
            logging.error(f"Error parsing configuration file: {e}")
            sys.exit(1)
    
    def setup_logging(self):
        """Set up logging configuration."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('reconciliation.log'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def get_current_week_dates(self) -> Tuple[datetime, datetime]:
        """Get the start and end dates of the current week (Monday to Sunday)."""
        today = datetime.now()
        monday = today - timedelta(days=today.weekday())
        sunday = monday + timedelta(days=6)
        return monday.replace(hour=0, minute=0, second=0, microsecond=0), \
               sunday.replace(hour=23, minute=59, second=59, microsecond=999999)
    
    def fetch_worklog_data(self, start_date: datetime, end_date: datetime) -> List[WorklogEntry]:
        """Fetch worklog data from Jira Tempo for all team members."""
        worklogs = []
        self.logger.info(f"Fetching worklog data from {start_date.date()} to {end_date.date()}")
        
        for member in self.team_members:
            try:
                member_worklogs = self.jira_client.get_worklogs(
                    member.jira_account_id or member.email,
                    start_date,
                    end_date
                )
                worklogs.extend(member_worklogs)
            except Exception as e:
                self.logger.error(f"Error fetching worklogs for {member.name}: {e}")
        
        return worklogs
    
    def fetch_calendar_data(self, start_date: datetime, end_date: datetime) -> List[CalendarEntry]:
        """Fetch leave entries from Google Calendar."""
        self.logger.info(f"Fetching calendar data from {start_date.date()} to {end_date.date()}")
        
        try:
            return self.calendar_client.get_leave_events(start_date, end_date)
        except Exception as e:
            self.logger.error(f"Error fetching calendar data: {e}")
            return []
    
    def fetch_zoho_data(self, start_date: datetime, end_date: datetime) -> List[LeaveEntry]:
        """Fetch leave data from Zoho People."""
        self.logger.info(f"Fetching Zoho leave data from {start_date.date()} to {end_date.date()}")
        
        try:
            return self.zoho_client.get_leave_requests(start_date, end_date)
        except Exception as e:
            self.logger.error(f"Error fetching Zoho data: {e}")
            return []
    
    def reconcile_data(self, 
                      worklogs: List[WorklogEntry],
                      calendar_entries: List[CalendarEntry],
                      leave_entries: List[LeaveEntry],
                      start_date: datetime,
                      end_date: datetime) -> List[Discrepancy]:
        """Perform reconciliation logic to detect discrepancies."""
        discrepancies = []
        self.logger.info("Starting data reconciliation")
        
        # Create date range for the week
        current_date = start_date
        work_days = self.config['report']['work_days']
        
        while current_date <= end_date:
            # Only check work days
            if current_date.strftime('%A') in work_days:
                for member in self.team_members:
                    discrepancy = self._check_member_day(
                        member, current_date, worklogs, calendar_entries, leave_entries
                    )
                    if discrepancy:
                        discrepancies.append(discrepancy)
            
            current_date += timedelta(days=1)
        
        return discrepancies
    
    def _check_member_day(self,
                         member: TeamMember,
                         date: datetime,
                         worklogs: List[WorklogEntry],
                         calendar_entries: List[CalendarEntry],
                         leave_entries: List[LeaveEntry]) -> Optional[Discrepancy]:
        """Check a specific member for a specific day and detect discrepancies."""
        
        # Get data for this member and date
        member_worklogs = [w for w in worklogs 
                          if self.name_matcher.match_name(w.employee_name, member.name) 
                          and w.date.date() == date.date()]
        
        member_calendar = [c for c in calendar_entries 
                          if self.name_matcher.match_name(c.employee_name, member.name)
                          and c.start_date.date() <= date.date() <= c.end_date.date()]
        
        member_leaves = [l for l in leave_entries 
                        if self.name_matcher.match_name(l.employee_name, member.name)
                        and l.start_date.date() <= date.date() <= l.end_date.date()]
        
        # Calculate totals
        total_hours = sum(w.hours_logged for w in member_worklogs)
        has_calendar_leave = len(member_calendar) > 0
        has_zoho_leave = len(member_leaves) > 0
        
        # Determine statuses
        calendar_status = "Out" if has_calendar_leave else "None"
        zoho_status = f"{member_leaves[0].status} ({member_leaves[0].leave_type})" if has_zoho_leave else "None"
        
        # Check for discrepancies
        discrepancy_note = None
        
        # Case 1: Marked "Out" in calendar or Zoho, but has hours logged in Jira Tempo
        if (has_calendar_leave or has_zoho_leave) and total_hours > 0:
            discrepancy_note = "Logged hours despite being marked Out or on leave"
        
        # Case 2: No leave recorded but no hours logged (and it's a work day)
        elif not has_calendar_leave and not has_zoho_leave and total_hours == 0:
            discrepancy_note = "No hours logged and no leave recorded"
        
        # Case 3: Leave in Zoho but not in calendar
        elif has_zoho_leave and not has_calendar_leave:
            discrepancy_note = "On Zoho leave, but no calendar entry"
        
        # Case 4: Calendar "out" event exists, but not in Zoho
        elif has_calendar_leave and not has_zoho_leave:
            discrepancy_note = "Out in calendar, but no Zoho leave"
        
        # Case 5: Partial hours with approved leave
        elif has_zoho_leave and total_hours > 0 and total_hours < self.config['report']['minimum_work_hours']:
            discrepancy_note = f"Worked part day ({total_hours}h) despite approved leave"
        
        if discrepancy_note:
            return Discrepancy(
                employee_name=member.name,
                date=date,
                tempo_hours=total_hours,
                calendar_status=calendar_status,
                zoho_leave=zoho_status,
                discrepancy_note=discrepancy_note
            )
        
        return None
    
    def generate_report(self, discrepancies: List[Discrepancy]) -> str:
        """Generate a markdown report from the discrepancies."""
        return self.report_generator.generate_markdown_report(discrepancies, self.team_members)
    
    def run_reconciliation(self, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None) -> str:
        """Run the complete reconciliation process."""
        if not start_date or not end_date:
            start_date, end_date = self.get_current_week_dates()
        
        self.logger.info(f"Starting reconciliation for week {start_date.date()} to {end_date.date()}")
        
        # Fetch data from all sources
        worklogs = self.fetch_worklog_data(start_date, end_date)
        calendar_entries = self.fetch_calendar_data(start_date, end_date)
        leave_entries = self.fetch_zoho_data(start_date, end_date)
        
        # Perform reconciliation
        discrepancies = self.reconcile_data(worklogs, calendar_entries, leave_entries, start_date, end_date)
        
        # Generate report
        report = self.generate_report(discrepancies)
        
        # Save report to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = f"reconciliation_report_{timestamp}.md"
        
        with open(report_filename, 'w') as f:
            f.write(report)
        
        self.logger.info(f"Report generated: {report_filename}")
        self.logger.info(f"Found {len(discrepancies)} discrepancies")
        
        return report
    
    def schedule_weekly_run(self):
        """Schedule the reconciliation to run every Monday morning."""
        run_time = self.config['schedule']['run_time']
        schedule.every().monday.at(run_time).do(self.run_reconciliation)
        
        self.logger.info(f"Scheduled weekly reconciliation for Mondays at {run_time} IST")
        
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute


def main():
    """Main entry point for the script."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Weekly Leave & Worklog Reconciliation')
    parser.add_argument('--config', default='config.yaml', help='Configuration file path')
    parser.add_argument('--start-date', help='Start date (YYYY-MM-DD) for custom date range')
    parser.add_argument('--end-date', help='End date (YYYY-MM-DD) for custom date range')
    parser.add_argument('--schedule', action='store_true', help='Run in scheduled mode')
    
    args = parser.parse_args()
    
    service = LeaveReconciliationService(args.config)
    
    if args.schedule:
        service.schedule_weekly_run()
    else:
        start_date = None
        end_date = None
        
        if args.start_date and args.end_date:
            start_date = datetime.strptime(args.start_date, '%Y-%m-%d')
            end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
        
        report = service.run_reconciliation(start_date, end_date)
        print(report)


if __name__ == "__main__":
    main()
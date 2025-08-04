"""
Jira Tempo API integration for fetching worklog data.
"""

import os
import requests
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from requests.auth import HTTPBasicAuth
from dataclasses import dataclass


@dataclass
class WorklogEntry:
    """Represents a worklog entry from Jira Tempo."""
    employee_name: str
    date: datetime
    hours_logged: float
    description: Optional[str] = None


class JiraTempoClient:
    """Client for interacting with Jira Tempo API."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Jira Tempo client."""
        self.server_url = config['server_url']
        self.username = os.getenv('JIRA_USERNAME') or config.get('username', '')
        self.api_token = os.getenv('JIRA_API_TOKEN') or config.get('api_token', '')
        
        if not self.username or not self.api_token:
            raise ValueError("Jira username and API token must be provided")
        
        self.auth = HTTPBasicAuth(self.username, self.api_token)
        self.session = requests.Session()
        self.session.auth = self.auth
        
        # Set up logging
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # Cache for user account IDs
        self._user_cache = {}
    
    def _get_user_account_id(self, email_or_account_id: str) -> str:
        """Get Jira account ID from email or return if already an account ID."""
        if email_or_account_id in self._user_cache:
            return self._user_cache[email_or_account_id]
        
        # If it looks like an account ID already, return it
        if len(email_or_account_id) > 20 and ':' in email_or_account_id:
            return email_or_account_id
        
        # Search for user by email
        try:
            url = f"{self.server_url}/rest/api/3/user/search"
            params = {'query': email_or_account_id}
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            users = response.json()
            if users:
                account_id = users[0]['accountId']
                self._user_cache[email_or_account_id] = account_id
                return account_id
            else:
                self.logger.warning(f"No user found for email: {email_or_account_id}")
                return email_or_account_id
                
        except Exception as e:
            self.logger.error(f"Error fetching user account ID for {email_or_account_id}: {e}")
            return email_or_account_id
    
    def _get_user_display_name(self, account_id: str) -> str:
        """Get user display name from account ID."""
        try:
            url = f"{self.server_url}/rest/api/3/user"
            params = {'accountId': account_id}
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            user = response.json()
            return user.get('displayName', account_id)
            
        except Exception as e:
            self.logger.error(f"Error fetching user display name for {account_id}: {e}")
            return account_id
    
    def get_worklogs(self, 
                    email_or_account_id: str,
                    start_date: datetime,
                    end_date: datetime) -> List[WorklogEntry]:
        """
        Fetch worklog entries for a user within the specified date range.
        
        Args:
            email_or_account_id: User email or Jira account ID
            start_date: Start date for the query
            end_date: End date for the query
            
        Returns:
            List of WorklogEntry objects
        """
        account_id = self._get_user_account_id(email_or_account_id)
        user_name = self._get_user_display_name(account_id)
        
        worklogs = []
        
        try:
            # Format dates for Tempo API
            from_date = start_date.strftime('%Y-%m-%d')
            to_date = end_date.strftime('%Y-%m-%d')
            
            # Try different Tempo API endpoints based on version
            endpoints_to_try = [
                f"/rest/tempo-timesheets/4/worklogs/user/{account_id}",
                f"/rest/tempo-timesheets/3/worklogs/user/{account_id}",
                f"/plugins/servlet/tempo-getWorklog/",
            ]
            
            for endpoint in endpoints_to_try:
                try:
                    url = f"{self.server_url}{endpoint}"
                    params = {
                        'from': from_date,
                        'to': to_date
                    }
                    
                    response = self.session.get(url, params=params)
                    response.raise_for_status()
                    
                    data = response.json()
                    
                    # Parse response based on Tempo API version
                    if isinstance(data, list):
                        # Tempo 4.x format
                        for worklog in data:
                            worklogs.append(self._parse_tempo_worklog(worklog, user_name))
                    elif 'worklogs' in data:
                        # Tempo 3.x format
                        for worklog in data['worklogs']:
                            worklogs.append(self._parse_tempo_worklog(worklog, user_name))
                    
                    # If we got data, break out of the loop
                    if worklogs:
                        break
                        
                except requests.exceptions.RequestException as e:
                    self.logger.debug(f"Failed endpoint {endpoint}: {e}")
                    continue
            
            # Fallback: Try Jira native worklog API
            if not worklogs:
                worklogs = self._get_jira_native_worklogs(account_id, user_name, start_date, end_date)
            
        except Exception as e:
            self.logger.error(f"Error fetching worklogs for {email_or_account_id}: {e}")
        
        return worklogs
    
    def _parse_tempo_worklog(self, worklog_data: Dict[str, Any], user_name: str) -> WorklogEntry:
        """Parse a Tempo worklog entry."""
        # Handle different date formats
        date_str = worklog_data.get('dateStarted') or worklog_data.get('date')
        if isinstance(date_str, str):
            if 'T' in date_str:
                date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            else:
                date = datetime.strptime(date_str, '%Y-%m-%d')
        else:
            date = datetime.now()  # Fallback
        
        # Convert time spent from seconds to hours
        time_spent_seconds = worklog_data.get('timeSpentSeconds', 0)
        hours = time_spent_seconds / 3600 if time_spent_seconds else 0
        
        description = worklog_data.get('description', '')
        
        return WorklogEntry(
            employee_name=user_name,
            date=date,
            hours_logged=hours,
            description=description
        )
    
    def _get_jira_native_worklogs(self,
                                 account_id: str,
                                 user_name: str,
                                 start_date: datetime,
                                 end_date: datetime) -> List[WorklogEntry]:
        """Fallback method using Jira's native worklog API."""
        worklogs = []
        
        try:
            # Get all projects (this might be limited by permissions)
            projects_url = f"{self.server_url}/rest/api/3/project"
            response = self.session.get(projects_url)
            response.raise_for_status()
            projects = response.json()
            
            # Search for worklogs in each project (this is not optimal but works as fallback)
            for project in projects[:10]:  # Limit to first 10 projects to avoid rate limits
                try:
                    # Search for issues updated in the date range
                    jql = f"project = {project['key']} AND worklogDate >= '{start_date.strftime('%Y-%m-%d')}' AND worklogDate <= '{end_date.strftime('%Y-%m-%d')}'"
                    
                    search_url = f"{self.server_url}/rest/api/3/search"
                    params = {
                        'jql': jql,
                        'fields': 'worklog',
                        'maxResults': 100
                    }
                    
                    response = self.session.get(search_url, params=params)
                    if response.status_code == 200:
                        issues = response.json().get('issues', [])
                        
                        for issue in issues:
                            # Get detailed worklog for this issue
                            worklog_url = f"{self.server_url}/rest/api/3/issue/{issue['key']}/worklog"
                            worklog_response = self.session.get(worklog_url)
                            
                            if worklog_response.status_code == 200:
                                worklog_data = worklog_response.json()
                                
                                for worklog in worklog_data.get('worklogs', []):
                                    # Check if this worklog belongs to our user and is in date range
                                    if (worklog['author']['accountId'] == account_id and
                                        start_date <= datetime.fromisoformat(worklog['started'].replace('Z', '+00:00')) <= end_date):
                                        
                                        worklogs.append(WorklogEntry(
                                            employee_name=user_name,
                                            date=datetime.fromisoformat(worklog['started'].replace('Z', '+00:00')),
                                            hours_logged=worklog['timeSpentSeconds'] / 3600,
                                            description=worklog.get('comment', {}).get('content', [{}])[0].get('content', [{}])[0].get('text', '')
                                        ))
                
                except Exception as e:
                    self.logger.debug(f"Error fetching worklogs for project {project['key']}: {e}")
                    continue
                    
        except Exception as e:
            self.logger.error(f"Error in fallback worklog fetch: {e}")
        
        return worklogs
    
    def test_connection(self) -> bool:
        """Test the connection to Jira."""
        try:
            url = f"{self.server_url}/rest/api/3/myself"
            response = self.session.get(url)
            response.raise_for_status()
            
            user = response.json()
            self.logger.info(f"Successfully connected to Jira as {user.get('displayName')}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Jira: {e}")
            return False
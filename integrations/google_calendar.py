"""
Google Calendar API integration for fetching leave events.
"""

import os
import logging
import re
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


@dataclass
class CalendarEntry:
    """Represents a leave entry from Google Calendar."""
    employee_name: str
    start_date: datetime
    end_date: datetime
    title: str


class GoogleCalendarClient:
    """Client for interacting with Google Calendar API."""
    
    # Required OAuth scopes for Calendar access
    SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Google Calendar client."""
        self.calendar_id = config['calendar_id']
        self.credentials_file = config['credentials_file']
        
        # Set up logging
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # Initialize Google Calendar service
        self.service = self._authenticate()
    
    def _authenticate(self):
        """Authenticate with Google Calendar API."""
        creds = None
        token_file = 'token.json'
        
        # Check if we have valid credentials
        if os.path.exists(token_file):
            creds = Credentials.from_authorized_user_file(token_file, self.SCOPES)
        
        # If there are no (valid) credentials available, let the user log in
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    self.logger.warning(f"Failed to refresh credentials: {e}")
                    creds = None
            
            if not creds:
                # Try service account authentication first
                try:
                    if os.path.exists(self.credentials_file):
                        creds = ServiceAccountCredentials.from_service_account_file(
                            self.credentials_file, scopes=self.SCOPES)
                        self.logger.info("Using service account authentication")
                    else:
                        # Fall back to OAuth flow
                        if os.path.exists('credentials.json'):
                            flow = InstalledAppFlow.from_client_secrets_file(
                                'credentials.json', self.SCOPES)
                            creds = flow.run_local_server(port=0)
                            
                            # Save the credentials for the next run
                            with open(token_file, 'w') as token:
                                token.write(creds.to_json())
                        else:
                            raise FileNotFoundError(
                                f"Neither service account file '{self.credentials_file}' "
                                f"nor OAuth credentials file 'credentials.json' found"
                            )
                except Exception as e:
                    self.logger.error(f"Authentication failed: {e}")
                    raise
        
        return build('calendar', 'v3', credentials=creds)
    
    def get_leave_events(self, start_date: datetime, end_date: datetime) -> List[CalendarEntry]:
        """
        Fetch leave events from Google Calendar for the specified date range.
        
        Args:
            start_date: Start date for the query
            end_date: End date for the query
            
        Returns:
            List of CalendarEntry objects for leave events
        """
        leave_events = []
        
        try:
            # Format dates for Google Calendar API
            time_min = start_date.isoformat() + 'Z'  # 'Z' indicates UTC time
            time_max = end_date.isoformat() + 'Z'
            
            self.logger.info(f"Fetching calendar events from {start_date.date()} to {end_date.date()}")
            
            # Call the Calendar API
            events_result = self.service.events().list(
                calendarId=self.calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy='startTime',
                maxResults=1000  # Adjust as needed
            ).execute()
            
            events = events_result.get('items', [])
            
            for event in events:
                # Check if this is a leave event
                if self._is_leave_event(event):
                    leave_entry = self._parse_leave_event(event)
                    if leave_entry:
                        leave_events.append(leave_entry)
            
            self.logger.info(f"Found {len(leave_events)} leave events")
            
        except Exception as e:
            self.logger.error(f"Error fetching calendar events: {e}")
        
        return leave_events
    
    def _is_leave_event(self, event: Dict[str, Any]) -> bool:
        """
        Check if a calendar event represents a leave entry.
        
        Args:
            event: Google Calendar event object
            
        Returns:
            True if the event is a leave event
        """
        summary = event.get('summary', '').lower()
        
        # Check for leave indicators in the title
        leave_patterns = [
            r'\[.+\]\s*[-–]\s*out',  # [Employee Name] - out
            r'.+\s*[-–]\s*out',      # Employee Name - out
            r'out\s*[-–]\s*.+',      # out - Employee Name
            r'leave',                # any mention of leave
            r'vacation',             # vacation
            r'holiday',              # holiday
            r'sick',                 # sick leave
            r'pto',                  # paid time off
            r'personal\s*day',       # personal day
            r'absent',               # absent
            r'off\s*day',            # off day
            r'not\s*available',      # not available
            r'unavailable',          # unavailable
        ]
        
        for pattern in leave_patterns:
            if re.search(pattern, summary, re.IGNORECASE):
                return True
        
        return False
    
    def _parse_leave_event(self, event: Dict[str, Any]) -> Optional[CalendarEntry]:
        """
        Parse a Google Calendar event into a CalendarEntry.
        
        Args:
            event: Google Calendar event object
            
        Returns:
            CalendarEntry object or None if parsing fails
        """
        try:
            summary = event.get('summary', '')
            
            # Extract employee name from title
            employee_name = self._extract_employee_name(summary)
            if not employee_name:
                self.logger.warning(f"Could not extract employee name from: {summary}")
                return None
            
            # Get start and end dates
            start = event.get('start', {})
            end = event.get('end', {})
            
            # Handle all-day events vs timed events
            if 'date' in start:
                # All-day event
                start_date = datetime.strptime(start['date'], '%Y-%m-%d')
                end_date = datetime.strptime(end['date'], '%Y-%m-%d') - timedelta(days=1)
            else:
                # Timed event
                start_date = datetime.fromisoformat(start['dateTime'].replace('Z', '+00:00'))
                end_date = datetime.fromisoformat(end['dateTime'].replace('Z', '+00:00'))
            
            return CalendarEntry(
                employee_name=employee_name,
                start_date=start_date,
                end_date=end_date,
                title=summary
            )
            
        except Exception as e:
            self.logger.error(f"Error parsing calendar event: {e}")
            return None
    
    def _extract_employee_name(self, title: str) -> Optional[str]:
        """
        Extract employee name from calendar event title.
        
        Args:
            title: Calendar event title
            
        Returns:
            Employee name or None if not found
        """
        # Common patterns for employee names in leave events
        patterns = [
            r'\[([^\]]+)\]\s*[-–]\s*out',       # [Employee Name] - out
            r'([^[\]]+)\s*[-–]\s*out',          # Employee Name - out
            r'out\s*[-–]\s*([^[\]]+)',          # out - Employee Name
            r'^([A-Za-z\s\.]+?)(?:\s*[-–]|$)',  # Employee Name at start
        ]
        
        for pattern in patterns:
            match = re.search(pattern, title, re.IGNORECASE)
            if match:
                name = match.group(1).strip()
                # Clean up the name
                name = re.sub(r'\s+', ' ', name)  # Remove extra whitespace
                name = name.replace('[', '').replace(']', '')  # Remove brackets
                
                # Validate that this looks like a name (contains letters)
                if re.search(r'[A-Za-z]', name) and len(name) > 1:
                    return name
        
        # If no specific pattern matches, try to extract the first meaningful word(s)
        words = title.split()
        if words:
            # Look for capitalized words that might be names
            name_words = []
            for word in words:
                if word[0].isupper() and len(word) > 1 and word.isalpha():
                    name_words.append(word)
                elif name_words:  # Stop at the first non-name word after finding name words
                    break
            
            if name_words:
                return ' '.join(name_words[:2])  # Return first two words max
        
        return None
    
    def test_connection(self) -> bool:
        """Test the connection to Google Calendar."""
        try:
            # Try to get basic calendar info
            calendar = self.service.calendars().get(calendarId=self.calendar_id).execute()
            self.logger.info(f"Successfully connected to calendar: {calendar.get('summary', 'Unknown')}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Google Calendar: {e}")
            return False
    
    def list_calendars(self) -> List[Dict[str, Any]]:
        """List available calendars for debugging purposes."""
        try:
            calendar_list = self.service.calendarList().list().execute()
            calendars = calendar_list.get('items', [])
            
            for calendar in calendars:
                self.logger.info(
                    f"Calendar: {calendar.get('summary')} "
                    f"(ID: {calendar.get('id')})"
                )
            
            return calendars
            
        except Exception as e:
            self.logger.error(f"Error listing calendars: {e}")
            return []
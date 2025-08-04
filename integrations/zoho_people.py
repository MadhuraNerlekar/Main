"""
Zoho People API integration for fetching leave requests.
"""

import os
import requests
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class LeaveEntry:
    """Represents a leave entry from Zoho People."""
    employee_name: str
    start_date: datetime
    end_date: datetime
    leave_type: str
    status: str


class ZohoPeopleClient:
    """Client for interacting with Zoho People API."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Zoho People client."""
        self.base_url = config['base_url']
        self.auth_token = os.getenv('ZOHO_AUTH_TOKEN') or config.get('auth_token', '')
        self.org_id = os.getenv('ZOHO_ORG_ID') or config.get('org_id', '')
        
        if not self.auth_token:
            raise ValueError("Zoho auth token must be provided")
        
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Zoho-oauthtoken {self.auth_token}',
            'Content-Type': 'application/json'
        })
        
        # Set up logging
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # Cache for employee data
        self._employee_cache = {}
    
    def _get_employees(self) -> Dict[str, Any]:
        """Fetch all employees from Zoho People."""
        if self._employee_cache:
            return self._employee_cache
        
        try:
            url = f"{self.base_url}/forms/employee/getRecords"
            params = {}
            
            if self.org_id:
                params['orgId'] = self.org_id
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            # Cache employees by ID and email for quick lookup
            employees = {}
            if 'response' in data and 'result' in data['response']:
                for emp in data['response']['result']:
                    emp_id = emp.get('EmployeeID') or emp.get('RecordId')
                    emp_name = emp.get('DisplayName') or emp.get('FullName') or emp.get('Name')
                    emp_email = emp.get('EmailID') or emp.get('Email')
                    
                    if emp_id:
                        employees[emp_id] = {
                            'name': emp_name,
                            'email': emp_email,
                            'data': emp
                        }
                    
                    if emp_email:
                        employees[emp_email] = employees[emp_id]
            
            self._employee_cache = employees
            self.logger.info(f"Cached {len(employees)} employees")
            
        except Exception as e:
            self.logger.error(f"Error fetching employees: {e}")
            self._employee_cache = {}
        
        return self._employee_cache
    
    def get_leave_requests(self, start_date: datetime, end_date: datetime) -> List[LeaveEntry]:
        """
        Fetch leave requests from Zoho People for the specified date range.
        
        Args:
            start_date: Start date for the query
            end_date: End date for the query
            
        Returns:
            List of LeaveEntry objects
        """
        leave_entries = []
        
        try:
            self.logger.info(f"Fetching leave requests from {start_date.date()} to {end_date.date()}")
            
            # Get employees first
            employees = self._get_employees()
            
            # Try different API endpoints for leave data
            endpoints_to_try = [
                '/forms/leave/getRecords',
                '/leave/getRecords',
                '/attendance/leave/getRecords',
                '/forms/P_LeaveRequest/getRecords'
            ]
            
            for endpoint in endpoints_to_try:
                try:
                    url = f"{self.base_url}{endpoint}"
                    params = self._build_leave_query_params(start_date, end_date)
                    
                    response = self.session.get(url, params=params)
                    response.raise_for_status()
                    
                    data = response.json()
                    
                    # Parse the response
                    parsed_leaves = self._parse_leave_response(data, employees)
                    if parsed_leaves:
                        leave_entries.extend(parsed_leaves)
                        self.logger.info(f"Found {len(parsed_leaves)} leave entries from {endpoint}")
                        break  # Success, no need to try other endpoints
                        
                except requests.exceptions.RequestException as e:
                    self.logger.debug(f"Failed endpoint {endpoint}: {e}")
                    continue
            
            # If no standard endpoint worked, try the general records API
            if not leave_entries:
                leave_entries = self._get_leave_via_general_api(start_date, end_date, employees)
            
        except Exception as e:
            self.logger.error(f"Error fetching leave requests: {e}")
        
        return leave_entries
    
    def _build_leave_query_params(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Build query parameters for leave API calls."""
        params = {}
        
        if self.org_id:
            params['orgId'] = self.org_id
        
        # Add date filters
        from_date = start_date.strftime('%Y-%m-%d')
        to_date = end_date.strftime('%Y-%m-%d')
        
        # Try different parameter formats
        params.update({
            'fromDate': from_date,
            'toDate': to_date,
            'startDate': from_date,
            'endDate': to_date,
            'from': from_date,
            'to': to_date
        })
        
        return params
    
    def _parse_leave_response(self, data: Dict[str, Any], employees: Dict[str, Any]) -> List[LeaveEntry]:
        """Parse leave response data into LeaveEntry objects."""
        leave_entries = []
        
        # Handle different response formats
        records = []
        
        if 'response' in data and 'result' in data['response']:
            records = data['response']['result']
        elif 'result' in data:
            records = data['result']
        elif 'data' in data:
            records = data['data']
        elif isinstance(data, list):
            records = data
        
        for record in records:
            try:
                leave_entry = self._parse_leave_record(record, employees)
                if leave_entry:
                    leave_entries.append(leave_entry)
            except Exception as e:
                self.logger.debug(f"Error parsing leave record: {e}")
                continue
        
        return leave_entries
    
    def _parse_leave_record(self, record: Dict[str, Any], employees: Dict[str, Any]) -> Optional[LeaveEntry]:
        """Parse a single leave record into a LeaveEntry."""
        try:
            # Extract employee information
            employee_id = (record.get('EmployeeID') or 
                          record.get('Employee_ID') or 
                          record.get('employeeId') or
                          record.get('ApplicantId'))
            
            employee_name = (record.get('EmployeeName') or 
                           record.get('Employee_Name') or 
                           record.get('employeeName') or
                           record.get('ApplicantName') or
                           record.get('Name'))
            
            # Try to get employee name from cache if not in record
            if not employee_name and employee_id and employee_id in employees:
                employee_name = employees[employee_id]['name']
            
            if not employee_name:
                return None
            
            # Extract leave dates
            start_date_str = (record.get('Fromdate') or 
                            record.get('FromDate') or 
                            record.get('from_date') or 
                            record.get('startDate') or
                            record.get('Start_Date'))
            
            end_date_str = (record.get('Todate') or 
                          record.get('ToDate') or 
                          record.get('to_date') or 
                          record.get('endDate') or
                          record.get('End_Date'))
            
            if not start_date_str or not end_date_str:
                return None
            
            # Parse dates
            start_date = self._parse_date(start_date_str)
            end_date = self._parse_date(end_date_str)
            
            if not start_date or not end_date:
                return None
            
            # Extract leave type and status
            leave_type = (record.get('Leavetype') or 
                         record.get('LeaveType') or 
                         record.get('leave_type') or 
                         record.get('Type') or
                         'Unknown')
            
            status = (record.get('ApprovalStatus') or 
                     record.get('Status') or 
                     record.get('status') or 
                     record.get('Approval_Status') or
                     'Unknown')
            
            return LeaveEntry(
                employee_name=employee_name,
                start_date=start_date,
                end_date=end_date,
                leave_type=leave_type,
                status=status
            )
            
        except Exception as e:
            self.logger.debug(f"Error parsing leave record: {e}")
            return None
    
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse date string in various formats."""
        if not date_str:
            return None
        
        # Common date formats used by Zoho
        date_formats = [
            '%Y-%m-%d',
            '%d-%m-%Y',
            '%m/%d/%Y',
            '%d/%m/%Y',
            '%Y-%m-%d %H:%M:%S',
            '%d-%m-%Y %H:%M:%S',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%dT%H:%M:%SZ',
            '%Y-%m-%d %H:%M:%S.%f'
        ]
        
        for fmt in date_formats:
            try:
                return datetime.strptime(str(date_str), fmt)
            except ValueError:
                continue
        
        # Try parsing with dateutil as fallback
        try:
            from dateutil import parser
            return parser.parse(str(date_str))
        except:
            pass
        
        self.logger.debug(f"Could not parse date: {date_str}")
        return None
    
    def _get_leave_via_general_api(self, 
                                  start_date: datetime, 
                                  end_date: datetime,
                                  employees: Dict[str, Any]) -> List[LeaveEntry]:
        """Fallback method to get leave data via general records API."""
        leave_entries = []
        
        try:
            # Try to get all forms and find leave-related ones
            forms_url = f"{self.base_url}/forms"
            params = {}
            
            if self.org_id:
                params['orgId'] = self.org_id
            
            response = self.session.get(forms_url, params=params)
            response.raise_for_status()
            
            forms_data = response.json()
            
            # Look for leave-related forms
            leave_forms = []
            if 'response' in forms_data and 'result' in forms_data['response']:
                for form in forms_data['response']['result']:
                    form_name = form.get('FormName', '').lower()
                    if any(keyword in form_name for keyword in ['leave', 'absence', 'vacation', 'holiday']):
                        leave_forms.append(form)
            
            # Fetch records from leave forms
            for form in leave_forms[:3]:  # Limit to first 3 forms to avoid rate limits
                try:
                    form_link_name = form.get('FormLinkName')
                    if form_link_name:
                        records_url = f"{self.base_url}/forms/{form_link_name}/getRecords"
                        response = self.session.get(records_url, params=params)
                        
                        if response.status_code == 200:
                            data = response.json()
                            parsed_leaves = self._parse_leave_response(data, employees)
                            leave_entries.extend(parsed_leaves)
                            
                except Exception as e:
                    self.logger.debug(f"Error fetching from form {form.get('FormName')}: {e}")
                    continue
        
        except Exception as e:
            self.logger.error(f"Error in fallback leave fetch: {e}")
        
        return leave_entries
    
    def test_connection(self) -> bool:
        """Test the connection to Zoho People."""
        try:
            url = f"{self.base_url}/forms"
            params = {}
            
            if self.org_id:
                params['orgId'] = self.org_id
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            self.logger.info("Successfully connected to Zoho People")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Zoho People: {e}")
            return False
    
    def get_leave_types(self) -> List[str]:
        """Get available leave types from Zoho People."""
        try:
            # Try to get leave configuration
            url = f"{self.base_url}/leave/getLeaveTypes"
            params = {}
            
            if self.org_id:
                params['orgId'] = self.org_id
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            leave_types = []
            
            if 'response' in data and 'result' in data['response']:
                for leave_type in data['response']['result']:
                    name = leave_type.get('Name') or leave_type.get('LeaveType')
                    if name:
                        leave_types.append(name)
            
            return leave_types
            
        except Exception as e:
            self.logger.error(f"Error fetching leave types: {e}")
            return []
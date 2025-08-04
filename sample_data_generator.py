#!/usr/bin/env python3
"""
Generate sample data for testing the reconciliation system.
"""

import json
import yaml
from datetime import datetime, timedelta
from typing import List, Dict, Any
from dataclasses import asdict

# Import our data classes
import sys
sys.path.append('.')

from leave_reconciliation import WorklogEntry, CalendarEntry, LeaveEntry, Discrepancy


def generate_sample_worklogs() -> List[WorklogEntry]:
    """Generate sample worklog data."""
    worklogs = []
    base_date = datetime.now() - timedelta(days=7)  # Last Monday
    
    team_members = [
        "Aparna", "Rohan", "Sneha", "Rajesh", "Priya",
        "Arjun", "Kavya", "Vikram", "Neha", "Karthik"
    ]
    
    for day in range(5):  # Monday to Friday
        current_date = base_date + timedelta(days=day)
        
        for member in team_members:
            # Most people work normal hours
            if member not in ["Aparna", "Rohan"]:  # Create some discrepancies
                hours = 8.0 if day < 4 else 6.0  # Friday half day
                worklogs.append(WorklogEntry(
                    employee_name=member,
                    date=current_date,
                    hours_logged=hours,
                    description=f"Development work on project X"
                ))
            elif member == "Aparna" and day == 1:  # Aparna works on Tuesday despite being marked out
                worklogs.append(WorklogEntry(
                    employee_name=member,
                    date=current_date,
                    hours_logged=6.5,
                    description="Emergency bug fix"
                ))
            elif member == "Rohan" and day in [3, 4]:  # Rohan doesn't log any hours
                continue
            else:
                hours = 8.0
                worklogs.append(WorklogEntry(
                    employee_name=member,
                    date=current_date,
                    hours_logged=hours,
                    description="Regular development work"
                ))
    
    return worklogs


def generate_sample_calendar_events() -> List[CalendarEntry]:
    """Generate sample calendar leave events."""
    events = []
    base_date = datetime.now() - timedelta(days=7)
    
    # Aparna is marked out on Tuesday
    events.append(CalendarEntry(
        employee_name="Aparna",
        start_date=base_date + timedelta(days=1),
        end_date=base_date + timedelta(days=1),
        title="[Aparna] - out"
    ))
    
    # Rajesh is marked out on Thursday but no Zoho leave
    events.append(CalendarEntry(
        employee_name="Rajesh",
        start_date=base_date + timedelta(days=3),
        end_date=base_date + timedelta(days=3),
        title="[Rajesh K.] – out"
    ))
    
    return events


def generate_sample_zoho_leaves() -> List[LeaveEntry]:
    """Generate sample Zoho leave data."""
    leaves = []
    base_date = datetime.now() - timedelta(days=7)
    
    # Rohan has approved leave for Thursday-Friday
    leaves.append(LeaveEntry(
        employee_name="Rohan Singh",
        start_date=base_date + timedelta(days=3),
        end_date=base_date + timedelta(days=4),
        leave_type="Vacation",
        status="Approved"
    ))
    
    # Sneha has approved leave on Friday but still works (part day)
    leaves.append(LeaveEntry(
        employee_name="Sneha Mehta",
        start_date=base_date + timedelta(days=4),
        end_date=base_date + timedelta(days=4),
        leave_type="Personal",
        status="Approved"
    ))
    
    return leaves


def generate_expected_discrepancies() -> List[Discrepancy]:
    """Generate expected discrepancies based on sample data."""
    discrepancies = []
    base_date = datetime.now() - timedelta(days=7)
    
    # Case 1: Aparna worked despite being marked out
    discrepancies.append(Discrepancy(
        employee_name="Aparna",
        date=base_date + timedelta(days=1),
        tempo_hours=6.5,
        calendar_status="Out",
        zoho_leave="None",
        discrepancy_note="Logged hours despite being marked Out"
    ))
    
    # Case 2: Rohan on Zoho leave but no calendar entry
    discrepancies.append(Discrepancy(
        employee_name="Rohan",
        date=base_date + timedelta(days=3),
        tempo_hours=0.0,
        calendar_status="None",
        zoho_leave="Approved (Vacation)",
        discrepancy_note="On Zoho leave, but no calendar entry"
    ))
    
    # Case 3: Rajesh out in calendar but no Zoho leave
    discrepancies.append(Discrepancy(
        employee_name="Rajesh",
        date=base_date + timedelta(days=3),
        tempo_hours=8.0,
        calendar_status="Out",
        zoho_leave="None",
        discrepancy_note="Out in calendar, but no Zoho leave"
    ))
    
    # Case 4: Sneha worked part day despite approved leave
    discrepancies.append(Discrepancy(
        employee_name="Sneha",
        date=base_date + timedelta(days=4),
        tempo_hours=6.0,
        calendar_status="None",
        zoho_leave="Approved (Personal)",
        discrepancy_note="Worked part day (6.0h) despite approved leave"
    ))
    
    return discrepancies


def save_sample_data():
    """Save all sample data to JSON files."""
    
    # Generate data
    worklogs = generate_sample_worklogs()
    calendar_events = generate_sample_calendar_events()
    zoho_leaves = generate_sample_zoho_leaves()
    expected_discrepancies = generate_expected_discrepancies()
    
    # Convert to dictionaries for JSON serialization
    def convert_datetime(obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return obj
    
    # Save each dataset
    datasets = {
        'sample_worklogs.json': [asdict(w) for w in worklogs],
        'sample_calendar_events.json': [asdict(e) for e in calendar_events],
        'sample_zoho_leaves.json': [asdict(l) for l in zoho_leaves],
        'expected_discrepancies.json': [asdict(d) for d in expected_discrepancies]
    }
    
    for filename, data in datasets.items():
        # Convert datetime objects to ISO format strings
        json_data = json.loads(json.dumps(data, default=convert_datetime))
        
        with open(f"test_data/{filename}", 'w') as f:
            json.dump(json_data, f, indent=2)
        
        print(f"✅ Generated {filename} with {len(data)} records")


def create_test_config():
    """Create a test configuration file."""
    test_config = {
        'jira': {
            'server_url': 'https://your-test-company.atlassian.net',
            'username': 'test@company.com',
            'api_token': 'test-token'
        },
        'google_calendar': {
            'calendar_id': 'test-calendar@company.com',
            'credentials_file': 'test_google_credentials.json'
        },
        'zoho': {
            'base_url': 'https://people.zoho.com/people/api',
            'auth_token': 'test-zoho-token',
            'org_id': 'test-org-id'
        },
        'team_members': [
            {
                'name': 'Aparna',
                'email': 'aparna@company.com',
                'jira_account_id': '',
                'variations': ['Aparna', 'Aparna N.', 'Aparna Nair']
            },
            {
                'name': 'Rohan',
                'email': 'rohan@company.com', 
                'jira_account_id': '',
                'variations': ['Rohan', 'Rohan S.', 'Rohan Singh']
            },
            {
                'name': 'Sneha',
                'email': 'sneha@company.com',
                'jira_account_id': '',
                'variations': ['Sneha', 'Sneha M.', 'Sneha Mehta']
            },
            {
                'name': 'Rajesh',
                'email': 'rajesh@company.com',
                'jira_account_id': '',
                'variations': ['Rajesh', 'Rajesh K.', 'Rajesh Kumar']
            }
        ],
        'report': {
            'timezone': 'Asia/Kolkata',
            'work_days': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
            'minimum_work_hours': 6.0
        },
        'schedule': {
            'run_time': '10:00',
            'enabled': False  # Disabled for testing
        },
        'output': {
            'format': 'markdown',
            'include_summary': True,
            'slack_webhook': '',
            'email_recipients': []
        }
    }
    
    with open('test_config.yaml', 'w') as f:
        yaml.dump(test_config, f, default_flow_style=False, indent=2)
    
    print("✅ Generated test_config.yaml")


def main():
    """Main function to generate all test data."""
    print("🧪 Generating Sample Test Data")
    print("=" * 40)
    
    # Create test data directory
    import os
    os.makedirs('test_data', exist_ok=True)
    
    # Generate sample data
    save_sample_data()
    
    # Create test configuration
    create_test_config()
    
    print("\n📋 Test Data Summary:")
    print("   - sample_worklogs.json: Jira Tempo worklog entries")
    print("   - sample_calendar_events.json: Google Calendar leave events")
    print("   - sample_zoho_leaves.json: Zoho People leave requests")
    print("   - expected_discrepancies.json: Expected reconciliation results")
    print("   - test_config.yaml: Test configuration file")
    
    print("\n🎯 Expected Discrepancies:")
    discrepancies = generate_expected_discrepancies()
    for i, disc in enumerate(discrepancies, 1):
        print(f"   {i}. {disc.employee_name} ({disc.date.strftime('%Y-%m-%d')}): {disc.discrepancy_note}")
    
    print(f"\n✅ Test data generation complete!")
    print("💡 Use 'python test_with_sample_data.py' to run tests with this data")


if __name__ == "__main__":
    main()
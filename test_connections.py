#!/usr/bin/env python3
"""
Test script to verify all API connections and basic functionality.
"""

import sys
import yaml
from datetime import datetime, timedelta
from dotenv import load_dotenv

from integrations.jira_tempo import JiraTempoClient
from integrations.google_calendar import GoogleCalendarClient
from integrations.zoho_people import ZohoPeopleClient
from utils.name_matcher import NameMatcher


def load_config():
    """Load configuration."""
    try:
        with open('config.yaml', 'r') as file:
            return yaml.safe_load(file)
    except FileNotFoundError:
        print("❌ Error: config.yaml not found")
        sys.exit(1)


def test_jira_connection(config):
    """Test Jira Tempo connection."""
    print("\n🔧 Testing Jira Tempo Connection...")
    try:
        client = JiraTempoClient(config['jira'])
        if client.test_connection():
            print("✅ Jira connection successful")
            
            # Test getting worklogs for the first team member
            if config['team_members']:
                member = config['team_members'][0]
                start_date = datetime.now() - timedelta(days=7)
                end_date = datetime.now()
                
                print(f"   Testing worklog fetch for {member['name']}...")
                worklogs = client.get_worklogs(member['email'], start_date, end_date)
                print(f"   Found {len(worklogs)} worklog entries")
            
            return True
        else:
            print("❌ Jira connection failed")
            return False
    except Exception as e:
        print(f"❌ Jira connection error: {e}")
        return False


def test_google_calendar_connection(config):
    """Test Google Calendar connection."""
    print("\n📅 Testing Google Calendar Connection...")
    try:
        client = GoogleCalendarClient(config['google_calendar'])
        if client.test_connection():
            print("✅ Google Calendar connection successful")
            
            # Test getting events
            start_date = datetime.now() - timedelta(days=7)
            end_date = datetime.now()
            
            print("   Testing event fetch...")
            events = client.get_leave_events(start_date, end_date)
            print(f"   Found {len(events)} leave events")
            
            # List available calendars for debugging
            print("   Available calendars:")
            calendars = client.list_calendars()
            for cal in calendars[:5]:  # Show first 5
                print(f"     - {cal.get('summary')} ({cal.get('id')})")
            
            return True
        else:
            print("❌ Google Calendar connection failed")
            return False
    except Exception as e:
        print(f"❌ Google Calendar connection error: {e}")
        return False


def test_zoho_connection(config):
    """Test Zoho People connection."""
    print("\n👥 Testing Zoho People Connection...")
    try:
        client = ZohoPeopleClient(config['zoho'])
        if client.test_connection():
            print("✅ Zoho People connection successful")
            
            # Test getting leave requests
            start_date = datetime.now() - timedelta(days=7)
            end_date = datetime.now()
            
            print("   Testing leave request fetch...")
            leave_requests = client.get_leave_requests(start_date, end_date)
            print(f"   Found {len(leave_requests)} leave requests")
            
            # Test getting leave types
            print("   Available leave types:")
            leave_types = client.get_leave_types()
            for leave_type in leave_types[:5]:  # Show first 5
                print(f"     - {leave_type}")
            
            return True
        else:
            print("❌ Zoho People connection failed")
            return False
    except Exception as e:
        print(f"❌ Zoho People connection error: {e}")
        return False


def test_name_matching(config):
    """Test name matching functionality."""
    print("\n🏷️  Testing Name Matching...")
    try:
        matcher = NameMatcher(config['team_members'])
        
        # Test some sample names
        test_names = [
            "Aparna N.",
            "rohan singh",
            "SNEHA MEHTA",
            "Raj Kumar",
            "kavya t",
            "Unknown Person"
        ]
        
        print("   Testing name matching:")
        for test_name in test_names:
            best_match = matcher.find_best_match(test_name)
            if best_match:
                print(f"     '{test_name}' -> '{best_match}' ✅")
            else:
                print(f"     '{test_name}' -> No match ❌")
        
        # Generate a matching report
        report = matcher.get_match_report(test_names)
        print(f"   Match report: {report['matched']}/{report['total_names']} matched")
        
        return True
    except Exception as e:
        print(f"❌ Name matching error: {e}")
        return False


def main():
    """Main test function."""
    print("🚀 Starting API Connection Tests")
    print("=" * 50)
    
    # Load environment variables
    load_dotenv()
    
    # Load configuration
    config = load_config()
    print(f"✅ Configuration loaded with {len(config['team_members'])} team members")
    
    # Test each component
    results = {
        'jira': test_jira_connection(config),
        'calendar': test_google_calendar_connection(config),
        'zoho': test_zoho_connection(config),
        'name_matching': test_name_matching(config)
    }
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Summary:")
    
    passed = sum(results.values())
    total = len(results)
    
    for component, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {component.replace('_', ' ').title()}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! System is ready to use.")
        return 0
    else:
        print("⚠️  Some tests failed. Please check your configuration and credentials.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
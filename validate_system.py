#!/usr/bin/env python3
"""
Comprehensive system validation script for the Leave Reconciliation System.
"""

import os
import sys
import importlib
import traceback
from datetime import datetime, timedelta
from pathlib import Path


def check_file_structure():
    """Check if all required files exist."""
    print("📁 Checking file structure...")
    
    required_files = [
        "leave_reconciliation.py",
        "requirements.txt",
        "config.yaml",
        ".env.example",
        "README.md",
        "integrations/__init__.py",
        "integrations/jira_tempo.py",
        "integrations/google_calendar.py", 
        "integrations/zoho_people.py",
        "utils/__init__.py",
        "utils/name_matcher.py",
        "utils/report_generator.py",
        "test_connections.py",
        "sample_data_generator.py",
        "setup.py"
    ]
    
    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
        else:
            print(f"   ✅ {file_path}")
    
    if missing_files:
        print(f"\n❌ Missing files:")
        for file_path in missing_files:
            print(f"   - {file_path}")
        return False
    
    print("✅ All required files present")
    return True


def check_dependencies():
    """Check if all dependencies are installed."""
    print("\n📦 Checking dependencies...")
    
    required_modules = [
        "requests",
        "google.auth",
        "google.oauth2",
        "google_auth_oauthlib",
        "googleapiclient",
        "pandas",
        "tabulate", 
        "schedule",
        "yaml",
        "dotenv",
        "fuzzywuzzy",
        "dateutil"
    ]
    
    missing_modules = []
    for module in required_modules:
        try:
            importlib.import_module(module)
            print(f"   ✅ {module}")
        except ImportError:
            missing_modules.append(module)
            print(f"   ❌ {module}")
    
    if missing_modules:
        print(f"\n❌ Missing dependencies: {', '.join(missing_modules)}")
        print("   Run: pip install -r requirements.txt")
        return False
    
    print("✅ All dependencies installed")
    return True


def check_module_imports():
    """Check if all custom modules can be imported."""
    print("\n🔌 Checking module imports...")
    
    modules_to_test = [
        ("integrations.jira_tempo", "JiraTempoClient"),
        ("integrations.google_calendar", "GoogleCalendarClient"),
        ("integrations.zoho_people", "ZohoPeopleClient"),
        ("utils.name_matcher", "NameMatcher"),
        ("utils.report_generator", "ReportGenerator"),
        ("leave_reconciliation", "LeaveReconciliationService")
    ]
    
    failed_imports = []
    for module_name, class_name in modules_to_test:
        try:
            module = importlib.import_module(module_name)
            getattr(module, class_name)
            print(f"   ✅ {module_name}.{class_name}")
        except Exception as e:
            failed_imports.append((module_name, class_name, str(e)))
            print(f"   ❌ {module_name}.{class_name}: {e}")
    
    if failed_imports:
        print(f"\n❌ Failed imports:")
        for module_name, class_name, error in failed_imports:
            print(f"   - {module_name}.{class_name}: {error}")
        return False
    
    print("✅ All modules import successfully")
    return True


def check_configuration():
    """Check configuration files."""
    print("\n⚙️  Checking configuration...")
    
    # Check .env file
    if Path(".env").exists():
        print("   ✅ .env file exists")
        
        # Check for required environment variables
        from dotenv import load_dotenv
        load_dotenv()
        
        env_vars = [
            "JIRA_USERNAME",
            "JIRA_API_TOKEN", 
            "ZOHO_AUTH_TOKEN",
            "ZOHO_ORG_ID"
        ]
        
        missing_env_vars = []
        for var in env_vars:
            if not os.getenv(var):
                missing_env_vars.append(var)
            else:
                print(f"   ✅ {var} configured")
        
        if missing_env_vars:
            print(f"   ⚠️  Missing environment variables: {', '.join(missing_env_vars)}")
    else:
        print("   ⚠️  .env file not found")
    
    # Check config.yaml
    if Path("config.yaml").exists():
        print("   ✅ config.yaml exists")
        
        try:
            import yaml
            with open("config.yaml", 'r') as f:
                config = yaml.safe_load(f)
            
            # Check required sections
            required_sections = ["jira", "google_calendar", "zoho", "team_members", "report"]
            missing_sections = []
            
            for section in required_sections:
                if section in config:
                    print(f"   ✅ {section} section configured")
                else:
                    missing_sections.append(section)
            
            if missing_sections:
                print(f"   ⚠️  Missing config sections: {', '.join(missing_sections)}")
            
            # Check team members
            if "team_members" in config and config["team_members"]:
                print(f"   ✅ {len(config['team_members'])} team members configured")
            else:
                print("   ⚠️  No team members configured")
                
        except Exception as e:
            print(f"   ❌ Error reading config.yaml: {e}")
            return False
    else:
        print("   ❌ config.yaml not found")
        return False
    
    return True


def test_core_functionality():
    """Test core functionality with mock data."""
    print("\n🧪 Testing core functionality...")
    
    try:
        # Test data classes
        from leave_reconciliation import WorklogEntry, CalendarEntry, LeaveEntry, Discrepancy
        
        test_date = datetime.now()
        
        # Create test instances
        worklog = WorklogEntry("Test User", test_date, 8.0, "Test work")
        calendar_entry = CalendarEntry("Test User", test_date, test_date, "[Test User] - out")
        leave_entry = LeaveEntry("Test User", test_date, test_date, "Vacation", "Approved")
        discrepancy = Discrepancy("Test User", test_date, 8.0, "Out", "Approved", "Test discrepancy")
        
        print("   ✅ Data classes working")
        
        # Test name matcher
        from utils.name_matcher import NameMatcher
        
        test_team = [{"name": "Test User", "email": "test@example.com", "variations": ["Test", "T. User"]}]
        matcher = NameMatcher(test_team)
        
        if matcher.match_name("Test User", "Test User"):
            print("   ✅ Name matching working")
        else:
            print("   ❌ Name matching failed")
            return False
        
        # Test report generator
        from utils.report_generator import ReportGenerator
        
        test_config = {"include_summary": True, "format": "markdown"}
        generator = ReportGenerator(test_config)
        
        report = generator.generate_markdown_report([discrepancy], [{"name": "Test User"}])
        if "Test User" in report and "Test discrepancy" in report:
            print("   ✅ Report generation working")
        else:
            print("   ❌ Report generation failed")
            return False
        
        print("✅ Core functionality tests passed")
        return True
        
    except Exception as e:
        print(f"   ❌ Core functionality test failed: {e}")
        traceback.print_exc()
        return False


def run_sample_data_test():
    """Test with sample data generation."""
    print("\n🎲 Testing sample data generation...")
    
    try:
        # Import and run sample data generator
        sys.path.append('.')
        from sample_data_generator import (
            generate_sample_worklogs,
            generate_sample_calendar_events,
            generate_sample_zoho_leaves,
            generate_expected_discrepancies
        )
        
        # Generate sample data
        worklogs = generate_sample_worklogs()
        calendar_events = generate_sample_calendar_events()
        zoho_leaves = generate_sample_zoho_leaves()
        expected_discrepancies = generate_expected_discrepancies()
        
        print(f"   ✅ Generated {len(worklogs)} sample worklogs")
        print(f"   ✅ Generated {len(calendar_events)} sample calendar events")
        print(f"   ✅ Generated {len(zoho_leaves)} sample leave entries")
        print(f"   ✅ Generated {len(expected_discrepancies)} expected discrepancies")
        
        print("✅ Sample data generation working")
        return True
        
    except Exception as e:
        print(f"   ❌ Sample data generation failed: {e}")
        traceback.print_exc()
        return False


def check_permissions():
    """Check file permissions and write access."""
    print("\n🔐 Checking permissions...")
    
    # Check if we can create files
    try:
        test_file = Path("test_write_permission.tmp")
        test_file.write_text("test")
        test_file.unlink()
        print("   ✅ Write permissions OK")
    except Exception as e:
        print(f"   ❌ Write permission error: {e}")
        return False
    
    # Check if scripts are executable
    scripts = ["setup.py", "leave_reconciliation.py", "test_connections.py"]
    
    for script in scripts:
        if Path(script).exists():
            if os.access(script, os.X_OK):
                print(f"   ✅ {script} is executable")
            else:
                print(f"   ⚠️  {script} is not executable (run: chmod +x {script})")
    
    return True


def main():
    """Main validation function."""
    print("🔍 Leave Reconciliation System Validation")
    print("=" * 60)
    
    checks = [
        ("File Structure", check_file_structure),
        ("Dependencies", check_dependencies),
        ("Module Imports", check_module_imports),
        ("Configuration", check_configuration),
        ("Core Functionality", test_core_functionality),
        ("Sample Data", run_sample_data_test),
        ("Permissions", check_permissions)
    ]
    
    passed = 0
    total = len(checks)
    
    for check_name, check_func in checks:
        print(f"\n{'='*20} {check_name} {'='*20}")
        try:
            if check_func():
                passed += 1
        except Exception as e:
            print(f"❌ {check_name} check failed with exception: {e}")
            traceback.print_exc()
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 Validation Summary")
    print("=" * 60)
    
    for i, (check_name, _) in enumerate(checks):
        status = "✅ PASS" if i < passed else "❌ FAIL"
        print(f"   {check_name}: {status}")
    
    print(f"\nOverall: {passed}/{total} checks passed")
    
    if passed == total:
        print("\n🎉 System validation PASSED!")
        print("   Your leave reconciliation system is ready to use.")
        print("\n📝 Next steps:")
        print("   1. Configure your API credentials in .env")
        print("   2. Set up your team members in config.yaml") 
        print("   3. Run: python test_connections.py")
        print("   4. Run: python leave_reconciliation.py")
        return 0
    else:
        print(f"\n⚠️  System validation FAILED!")
        print(f"   {total - passed} checks failed. Please fix the issues above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
#!/usr/bin/env python3
"""
Setup script for the Leave Reconciliation System.
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path


def run_command(cmd, description=""):
    """Run a command and handle errors."""
    print(f"🔄 {description or cmd}")
    try:
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        if result.stdout:
            print(f"   {result.stdout.strip()}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: {e}")
        if e.stderr:
            print(f"   {e.stderr.strip()}")
        return False


def check_python_version():
    """Check if Python version is compatible."""
    print("🐍 Checking Python version...")
    if sys.version_info < (3, 8):
        print("❌ Python 3.8 or higher is required")
        sys.exit(1)
    print(f"✅ Python {sys.version.split()[0]} is compatible")


def install_dependencies():
    """Install Python dependencies."""
    print("\n📦 Installing Python dependencies...")
    
    # Upgrade pip first
    if not run_command(f"{sys.executable} -m pip install --upgrade pip", "Upgrading pip"):
        return False
    
    # Install requirements
    if os.path.exists("requirements.txt"):
        if not run_command(f"{sys.executable} -m pip install -r requirements.txt", "Installing requirements"):
            return False
    else:
        print("❌ requirements.txt not found")
        return False
    
    print("✅ Dependencies installed successfully")
    return True


def setup_configuration():
    """Set up configuration files."""
    print("\n⚙️  Setting up configuration files...")
    
    # Copy .env.example to .env if it doesn't exist
    if not os.path.exists(".env") and os.path.exists(".env.example"):
        shutil.copy(".env.example", ".env")
        print("✅ Created .env file from template")
        print("   📝 Please edit .env with your API credentials")
    elif os.path.exists(".env"):
        print("✅ .env file already exists")
    else:
        print("⚠️  .env.example not found")
    
    # Check config.yaml
    if os.path.exists("config.yaml"):
        print("✅ config.yaml already exists")
    else:
        print("⚠️  config.yaml not found - please create one based on the template in README")
    
    return True


def create_directories():
    """Create necessary directories."""
    print("\n📁 Creating directories...")
    
    directories = ["test_data", "reports", "logs"]
    
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"✅ Created {directory}/ directory")
    
    return True


def test_installation():
    """Test the installation by running basic tests."""
    print("\n🧪 Testing installation...")
    
    # Test imports
    try:
        from integrations.jira_tempo import JiraTempoClient
        from integrations.google_calendar import GoogleCalendarClient
        from integrations.zoho_people import ZohoPeopleClient
        from utils.name_matcher import NameMatcher
        from utils.report_generator import ReportGenerator
        print("✅ All modules imported successfully")
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    
    # Test configuration loading
    try:
        import yaml
        if os.path.exists("config.yaml"):
            with open("config.yaml", 'r') as f:
                config = yaml.safe_load(f)
            print("✅ Configuration file is valid")
        else:
            print("⚠️  config.yaml not found - skipping config test")
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return False
    
    print("✅ Installation test passed")
    return True


def show_next_steps():
    """Show next steps to the user."""
    print("\n🎉 Setup Complete!")
    print("=" * 50)
    print("\n📝 Next Steps:")
    print("1. Edit .env with your API credentials:")
    print("   - JIRA_USERNAME and JIRA_API_TOKEN")
    print("   - ZOHO_AUTH_TOKEN and ZOHO_ORG_ID")
    print("   - Optional: SLACK_WEBHOOK_URL")
    
    print("\n2. Configure your team in config.yaml:")
    print("   - Add team member names, emails, and variations")
    print("   - Set up calendar and Zoho settings")
    
    print("\n3. Set up Google Calendar authentication:")
    print("   - Create service account or OAuth credentials")
    print("   - Save as google_credentials.json or credentials.json")
    
    print("\n4. Test your setup:")
    print("   python test_connections.py")
    
    print("\n5. Generate sample data (optional):")
    print("   python sample_data_generator.py")
    
    print("\n6. Run your first reconciliation:")
    print("   python leave_reconciliation.py")
    
    print("\n📚 Documentation: See README.md for detailed instructions")


def main():
    """Main setup function."""
    print("🚀 Leave Reconciliation System Setup")
    print("=" * 50)
    
    # Check Python version
    check_python_version()
    
    # Install dependencies
    if not install_dependencies():
        print("❌ Failed to install dependencies")
        sys.exit(1)
    
    # Set up configuration
    if not setup_configuration():
        print("❌ Failed to set up configuration")
        sys.exit(1)
    
    # Create directories
    if not create_directories():
        print("❌ Failed to create directories")
        sys.exit(1)
    
    # Test installation
    if not test_installation():
        print("❌ Installation test failed")
        sys.exit(1)
    
    # Show next steps
    show_next_steps()


if __name__ == "__main__":
    main()
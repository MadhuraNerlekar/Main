# Weekly Leave & Worklog Reconciliation Script

A comprehensive Python script that cross-checks time logged in **Jira Tempo** with leaves recorded in **Google Calendar** and **Zoho People** to detect discrepancies and generate detailed reports.

## 🎯 Overview

This system automatically:
- ✅ Fetches worklog data from Jira Tempo
- ✅ Retrieves leave events from Google Calendar (format: "[Employee Name] – out")
- ✅ Pulls leave requests from Zoho People
- ✅ Performs intelligent fuzzy name matching across systems
- ✅ Detects discrepancies and generates detailed markdown reports
- ✅ Supports scheduling for automatic Monday morning runs
- ✅ Optionally sends reports via Slack or email

## 📋 Features

### Core Functionality
- **Multi-system Integration**: Jira Tempo, Google Calendar, Zoho People
- **Intelligent Name Matching**: Fuzzy matching handles name variations
- **Comprehensive Discrepancy Detection**: 5 types of discrepancies identified
- **Professional Reports**: Markdown tables with summaries and action items
- **Flexible Scheduling**: Automated weekly runs or on-demand execution

### Discrepancy Types Detected
1. **Worked Despite Leave**: Hours logged despite being marked "Out" or on approved leave
2. **Missing Data**: No hours logged and no leave recorded for work days
3. **Calendar Missing**: Leave in Zoho but no calendar entry
4. **Zoho Missing**: Calendar "out" event but no Zoho leave request
5. **Partial Work Day**: Partial hours worked despite approved full-day leave

## 🚀 Quick Start

### 1. Installation

```bash
# Clone the repository
git clone <repository-url>
cd leave-reconciliation

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

1. **Copy configuration files:**
```bash
cp .env.example .env
cp config.yaml config.yaml  # Edit with your settings
```

2. **Set up API credentials in `.env`:**
```bash
# Jira/Tempo API
JIRA_USERNAME=your-email@company.com
JIRA_API_TOKEN=your-jira-api-token

# Zoho People API
ZOHO_AUTH_TOKEN=your-zoho-auth-token
ZOHO_ORG_ID=your-zoho-org-id

# Optional integrations
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK
```

3. **Configure team members in `config.yaml`:**
```yaml
team_members:
  - name: "Aparna"
    email: "aparna@company.com"
    variations: ["Aparna", "Aparna N.", "Aparna Nair"]
  # Add more team members...
```

### 3. Set up Google Calendar Authentication

**Option A: Service Account (Recommended for automation)**
1. Create a service account in Google Cloud Console
2. Download the JSON credentials file
3. Save as `google_credentials.json`
4. Share your team calendar with the service account email

**Option B: OAuth (Interactive)**
1. Create OAuth credentials in Google Cloud Console
2. Download as `credentials.json`
3. Run the script - it will prompt for authorization

### 4. Test Connections

```bash
# Test all API connections
python test_connections.py

# Generate sample test data
python sample_data_generator.py
```

## 📖 Usage

### Command Line Options

```bash
# Run reconciliation for current week
python leave_reconciliation.py

# Run for specific date range
python leave_reconciliation.py --start-date 2025-01-20 --end-date 2025-01-26

# Run in scheduled mode (every Monday at 10:00 AM IST)
python leave_reconciliation.py --schedule

# Use custom config file
python leave_reconciliation.py --config custom_config.yaml
```

### Sample Output

```markdown
# Weekly Leave & Worklog Reconciliation Report

**Generated:** 2025-01-27 10:00:15 IST

## Summary
- **Total Discrepancies Found:** 4
- **Team Members Affected:** 3
- **Total Team Size:** 10

## Discrepancy Details

| Name   | Date       | Tempo Hours | Calendar Status | Zoho Leave           | Discrepancy Note                      |
|--------|------------|-------------|-----------------|----------------------|---------------------------------------|
| Aparna | 2025-01-22 | 6.5         | Out             | None                 | Logged hours despite being marked Out |
| Rohan  | 2025-01-24 | 0           | None            | Approved (Vacation)  | On Zoho leave, but no calendar entry  |
```

## 🔧 Configuration Reference

### Team Member Configuration
```yaml
team_members:
  - name: "Primary Name"           # Canonical name for reporting
    email: "email@company.com"     # Email for Jira user lookup
    jira_account_id: ""           # Optional: Jira account ID
    variations: ["Name", "N.", "Full Name"]  # Name variations for matching
```

### API Configuration
```yaml
jira:
  server_url: "https://your-company.atlassian.net"
  
google_calendar:
  calendar_id: "team-calendar@company.com"
  credentials_file: "google_credentials.json"
  
zoho:
  base_url: "https://people.zoho.com/people/api"
```

### Report Configuration
```yaml
report:
  timezone: "Asia/Kolkata"
  work_days: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
  minimum_work_hours: 6.0
  
schedule:
  run_time: "10:00"  # IST time for Monday runs
  enabled: true
```

## 🔌 API Setup Guide

### Jira Tempo API
1. Generate API token: Jira Settings → Personal Access Tokens
2. Add username and token to `.env`

### Google Calendar API
1. Enable Calendar API in Google Cloud Console
2. Create service account or OAuth credentials
3. Share team calendar with service account (if using service account)

### Zoho People API
1. Generate auth token in Zoho People → Setup → Developer Space
2. Get organization ID from Zoho People URL
3. Add credentials to `.env`

## 📊 Sample Report Sections

### Summary
- Total discrepancies and affected members
- Breakdown by discrepancy type
- Team statistics

### Discrepancy Table
- Employee name, date, and hours logged
- Calendar and Zoho status
- Clear discrepancy descriptions

### Employee Breakdown
- Detailed view per employee
- Multiple issues per person grouped

### Recommended Actions
- Categorized action items
- Specific follow-up tasks
- System update recommendations

## 🔄 Automation

### Scheduling Options

**1. Built-in Scheduler (Recommended)**
```bash
python leave_reconciliation.py --schedule
```

**2. Cron Job**
```bash
# Add to crontab for Monday 10:00 AM
0 10 * * 1 cd /path/to/script && python leave_reconciliation.py
```

**3. GitHub Actions / CI/CD**
```yaml
schedule:
  - cron: '30 4 * * 1'  # Monday 10:00 AM IST (UTC+5:30)
```

### Notification Options

**Slack Integration**
```bash
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/YOUR/WEBHOOK"
```

**Email Reports**
```yaml
output:
  email_recipients: ["manager@company.com", "hr@company.com"]
```

## 🧪 Testing

### Test with Sample Data
```bash
# Generate test data
python sample_data_generator.py

# Run tests with sample data
python test_with_sample_data.py
```

### Manual Testing
```bash
# Test individual components
python test_connections.py

# Test specific date range
python leave_reconciliation.py --start-date 2025-01-20 --end-date 2025-01-26
```

## 🛠️ Troubleshooting

### Common Issues

**"No users found" in Jira**
- Verify email addresses in config match Jira user emails
- Check if users have Tempo worklog permissions

**Google Calendar authentication fails**
- Ensure credentials file exists and is valid
- Check if calendar is shared with service account
- Verify Calendar API is enabled

**Zoho API returns empty results**
- Confirm auth token and org ID are correct
- Check if user has API access permissions
- Verify date range format

**Name matching issues**
- Add name variations to team member config
- Check fuzzy matching threshold in name_matcher.py
- Use test_connections.py to debug matching

### Debug Mode
```bash
# Enable detailed logging
export PYTHONPATH=.
python -c "import logging; logging.basicConfig(level=logging.DEBUG)"
python leave_reconciliation.py
```

## 📁 Project Structure

```
leave-reconciliation/
├── leave_reconciliation.py     # Main script
├── config.yaml                 # Configuration file
├── requirements.txt            # Python dependencies
├── .env.example               # Environment template
├── integrations/              # API integration modules
│   ├── jira_tempo.py         # Jira Tempo API client
│   ├── google_calendar.py    # Google Calendar API client
│   └── zoho_people.py        # Zoho People API client
├── utils/                     # Utility modules
│   ├── name_matcher.py       # Name matching utilities
│   └── report_generator.py   # Report generation
├── test_connections.py        # Connection testing
├── sample_data_generator.py   # Test data generation
└── README.md                 # This file
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Update documentation
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 💡 Tips for Success

1. **Start with test data** - Use sample_data_generator.py to understand expected behavior
2. **Configure name variations** - Add all possible name formats to improve matching
3. **Test connections first** - Run test_connections.py before full reconciliation
4. **Monitor logs** - Check reconciliation.log for detailed execution information
5. **Regular validation** - Manually verify a few discrepancies to ensure accuracy

---

**Questions?** Check the troubleshooting section or create an issue in the repository.

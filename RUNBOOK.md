# AI Code Review System - Complete Runbook

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.10 or higher
- Azure OpenAI account with deployed models
- Microsoft Graph API application (for email notifications)
- GitHub Personal Access Token

---

## 📋 Step 1: Environment Setup

### 1.1 Create Python Virtual Environment
```powershell
cd c:\Users\Admin\iNextlabs_CapstoneProject
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 1.2 Install Dependencies
```powershell
pip install -r requirements.txt
```

### 1.3 Configure Environment Variables
Copy the example environment file and fill in your credentials:
```powershell
copy .env.example .env
```

Edit `.env` file with your actual values:
```env
# Azure OpenAI Configuration
AZURE_OPENAI_ENDPOINT=https://your-instance.openai.azure.com/
AZURE_OPENAI_API_KEY=your_api_key_here
AZURE_OPENAI_PRIMARY_DEPLOYMENT=gpt-4
AZURE_OPENAI_SECONDARY_DEPLOYMENT=gpt-35-turbo

# Microsoft Graph API (for email notifications)
MICROSOFT_TENANT_ID=your_tenant_id
MICROSOFT_CLIENT_ID=your_client_id  
MICROSOFT_CLIENT_SECRET=your_client_secret
NOTIFICATION_EMAIL_FROM=noreply@yourcompany.com

# GitHub Configuration
GITHUB_TOKEN=ghp_your_github_token

# Application Settings
DATA_DIRECTORY=./data
MAX_CONCURRENT_ANALYSES=3
GITHUB_RATE_LIMIT_BUFFER=100
```

---

## 🔧 Step 2: Azure OpenAI Setup

### 2.1 Create Azure OpenAI Resource
1. Go to [Azure Portal](https://portal.azure.com)
2. Create new "Azure OpenAI" resource
3. Deploy models:
   - **Primary**: `gpt-4` (for complex analysis)
   - **Secondary**: `gpt-35-turbo` (for lighter tasks)

### 2.2 Get Configuration Values
- **Endpoint**: Found in "Keys and Endpoint" section
- **API Key**: Primary or secondary key
- **Deployment Names**: Note the exact names you used when deploying models

---

## 📧 Step 3: Microsoft Graph API Setup

### 3.1 Register Azure AD Application
1. Go to [Azure Portal](https://portal.azure.com) → Azure Active Directory
2. Navigate to "App registrations" → "New registration"
3. Name: "AI Code Review System"
4. Account types: "Accounts in this organizational directory only"
5. Click "Register"

### 3.2 Configure API Permissions
1. Go to "API permissions" → "Add a permission"
2. Select "Microsoft Graph" → "Application permissions"
3. Add these permissions:
   - `Mail.Send` (Send mail as any user)
   - `User.Read.All` (Read all users' profiles)
4. Click "Grant admin consent" (requires admin rights)

### 3.3 Create Client Secret
1. Go to "Certificates & secrets" → "New client secret"
2. Description: "AI Code Review Secret"
3. Expires: 24 months (recommended)
4. Copy the **Value** (not the Secret ID) to your `.env` file

### 3.4 Get IDs
- **Tenant ID**: Found in "Overview" section
- **Client ID**: Found in "Overview" section (Application ID)

---

## 🔑 Step 4: GitHub Token Setup

### 4.1 Create Personal Access Token
1. Go to [GitHub Settings](https://github.com/settings/tokens)
2. Click "Generate new token (classic)"
3. Scopes needed:
   - `repo` (Full control of private repositories)
   - `public_repo` (Access public repositories)
   - `read:org` (Read org membership)
4. Copy token to `.env` file

---

## 🗂️ Step 5: Directory Structure

### 5.1 Create Required Directories
```powershell
mkdir data
mkdir logs
```

### 5.2 Verify Project Structure
```
iNextlabs_CapstoneProject/
├── src/
│   ├── agents/
│   ├── api/
│   ├── core/
│   └── services/
├── frontend/
├── data/           # Created above
├── logs/           # Created above  
├── .env            # Your credentials
├── .env.example
├── requirements.txt
└── README.md
```

---

## 🚀 Step 6: Launch the System

### 6.1 Start the FastAPI Server
```powershell
cd c:\Users\Admin\iNextlabs_CapstoneProject
.\venv\Scripts\Activate.ps1
python -m uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
```

### 6.2 Verify Server is Running
- Open browser to: `http://localhost:8000`
- You should see the AI Code Review Assistant interface
- Check health endpoint: `http://localhost:8000/api/health`

---

## 🌐 Step 7: Using the Web Interface

### 7.1 Submit Repository for Analysis
1. Navigate to "Submit Repository" tab
2. Enter GitHub repository URL (e.g., `https://github.com/microsoft/semantic-kernel`)
3. Enter your email address for notifications
4. Select analysis type and options
5. Click "Start Analysis"

### 7.2 Set Up PR Monitoring
1. Navigate to "PR Monitor" tab
2. Enter repository URL to monitor
3. Set notification email and check interval
4. Click "Start Monitoring"

### 7.3 Request Manual Review
1. Navigate to "Manual Review" tab  
2. Enter repository URL
3. Select specific review type (security, performance, etc.)
4. Optionally specify focus areas
5. Click "Start Manual Review"

---

## 🔍 Step 8: Testing the System

### 8.1 Test Repository Analysis
Try these public repositories for testing:
```
https://github.com/microsoft/semantic-kernel
https://github.com/openai/openai-python
https://github.com/fastapi/fastapi
```

### 8.2 Expected Workflow
1. **Submission**: Repository submitted via web interface
2. **Analysis**: AI agents analyze code (2-5 minutes)
3. **Email**: Detailed report sent with code findings and fixes
4. **Web View**: Results visible in "Repositories" tab

### 8.3 Check Logs
```powershell
# View application logs
Get-Content logs\app.log -Tail 50

# Check data files
Get-ChildItem data\
```

---

## 🛠️ Step 9: Troubleshooting

### 9.1 Common Issues

**Server won't start:**
```powershell
# Check Python version
python --version

# Reinstall dependencies  
pip install -r requirements.txt --force-reinstall
```

**Azure OpenAI errors:**
- Verify endpoint URL format: `https://your-instance.openai.azure.com/`
- Check model deployment names match `.env` exactly
- Confirm API key is valid and has quota

**Email sending fails:**
- Verify Graph API permissions are granted with admin consent
- Check client secret hasn't expired
- Ensure `NOTIFICATION_EMAIL_FROM` email exists in your tenant

**GitHub API errors:**
- Verify token has required permissions (`repo`, `public_repo`)
- Check rate limits: `curl -H "Authorization: token YOUR_TOKEN" https://api.github.com/rate_limit`

### 9.2 Debug Mode
Start server with detailed logging:
```powershell
$env:PYTHONPATH="c:\Users\Admin\iNextlabs_CapstoneProject"
python -m uvicorn src.api.main:app --reload --log-level debug
```

### 9.3 Test Individual Components
```powershell
# Test Azure OpenAI connection
python -c "from src.core.config import get_settings; print(get_settings())"

# Test GitHub API
python test_setup.py
```

---

## 📊 Step 10: Monitoring & Maintenance

### 10.1 Monitor System Health
- Check `/api/health` endpoint regularly
- Monitor `data/monitoring_logs.json` for PR monitoring activity
- Review email delivery status in application logs

### 10.2 Data Management
```powershell
# View analyzed repositories
Get-Content data\repositories.json | ConvertFrom-Json

# Check PR monitoring status  
Get-Content data\monitoring.json | ConvertFrom-Json

# Archive old logs (monthly)
Compress-Archive logs\*.log "logs\archive_$(Get-Date -Format 'yyyy-MM').zip"
```

### 10.3 Updates & Scaling
- **Model Updates**: Change deployment names in `.env`
- **Rate Limits**: Adjust `MAX_CONCURRENT_ANALYSES` and `GITHUB_RATE_LIMIT_BUFFER`  
- **Email Volume**: Monitor Graph API quotas and usage

---

## 🎯 Step 11: Production Deployment

### 11.1 Security Hardening
```powershell
# Remove development settings
$env:ENVIRONMENT="production"

# Use HTTPS in production
# Configure reverse proxy (nginx, IIS)
# Set up SSL certificates
```

### 11.2 Environment-Specific Configuration
Create separate `.env` files:
- `.env.development`
- `.env.staging` 
- `.env.production`

### 11.3 Backup Strategy
```powershell
# Backup data directory daily
robocopy data backup\$(Get-Date -Format 'yyyy-MM-dd') /E

# Backup configuration
copy .env backup\env_$(Get-Date -Format 'yyyy-MM-dd').bak
```

---

## 📞 Support & Resources

### Documentation
- **FastAPI Docs**: `http://localhost:8000/docs` (when server running)
- **Azure OpenAI**: [Microsoft Learn](https://learn.microsoft.com/azure/ai-services/openai/)
- **Microsoft Graph**: [Graph API Documentation](https://docs.microsoft.com/graph/)

### System Architecture
```
Frontend (HTML/CSS/JS) → FastAPI (Python) → AI Agents → Azure OpenAI
                                        ↓
                               Microsoft Graph (Email)
                                        ↓  
                               GitHub API (Repository Data)
```

### Contact
- **System Admin**: Check logs and configuration
- **Azure Issues**: Azure Portal support
- **Graph API**: Microsoft 365 admin center

---

**🎉 Your AI Code Review System is now ready to help developers improve their code with AI-powered assistance!**
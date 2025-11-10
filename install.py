#!/usr/bin/env python3
"""Installation and setup script for AI Code Review System."""

import os
import sys
import subprocess
from pathlib import Path

def run_command(command, description=""):
    """Run a shell command and handle errors."""
    print(f"📦 {description}")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ Success: {description}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: {description}")
        print(f"Command: {command}")
        print(f"Error: {e.stderr}")
        return False

def main():
    """Main installation process."""
    print("🚀 AI Code Review System - Installation Script")
    print("=" * 50)
    
    # Check Python version
    if sys.version_info < (3, 10):
        print("❌ Error: Python 3.10 or higher is required")
        print(f"Current version: {sys.version}")
        sys.exit(1)
    
    print(f"✅ Python version: {sys.version}")
    
    # Create virtual environment
    venv_path = Path("venv")
    if not venv_path.exists():
        if not run_command("python -m venv venv", "Creating virtual environment"):
            sys.exit(1)
    else:
        print("✅ Virtual environment already exists")
    
    # Determine activation script path
    if os.name == 'nt':  # Windows
        activate_script = "venv\\Scripts\\activate"
        pip_path = "venv\\Scripts\\pip"
    else:  # Unix-like
        activate_script = "source venv/bin/activate"
        pip_path = "venv/bin/pip"
    
    print(f"💡 To activate virtual environment: {activate_script}")
    
    # Install regular dependencies
    if not run_command(f"{pip_path} install -r requirements.txt", "Installing dependencies"):
        sys.exit(1)
    
    # Install Agent Framework with --pre flag
    if not run_command(f"{pip_path} install agent-framework --pre", "Installing Microsoft Agent Framework (--pre)"):
        sys.exit(1)
    
    # Create data directory
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    print("✅ Created data directory")
    
    # Copy environment template if .env doesn't exist
    env_file = Path(".env")
    env_example = Path(".env.example")
    
    if not env_file.exists() and env_example.exists():
        import shutil
        shutil.copy(env_example, env_file)
        print("✅ Created .env file from template")
        print("⚠️  IMPORTANT: Edit .env file with your actual configuration values")
    else:
        print("✅ .env file already exists")
    
    print("\n🎉 Installation Complete!")
    print("=" * 50)
    print("Next steps:")
    print("1. Edit .env file with your configuration:")
    print("   - Azure OpenAI endpoint and API key")
    print("   - GitHub Personal Access Token")
    print("   - Microsoft Graph API credentials")
    print("   - Email notification settings")
    print("\n2. Start the application:")
    if os.name == 'nt':  # Windows
        print("   venv\\Scripts\\activate")
    else:  # Unix-like
        print("   source venv/bin/activate")
    print("   python main.py")
    print("\n3. Access the API at: http://localhost:8000")
    print("4. API documentation: http://localhost:8000/docs")
    
    print("\n📚 For help and documentation:")
    print("   - README.md for detailed setup instructions")
    print("   - .env.example for configuration examples")
    print("   - Check logs in ai_code_review.log")

if __name__ == "__main__":
    main()
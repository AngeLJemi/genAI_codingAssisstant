"""Simple test script to verify the multi-agent system setup."""

import asyncio
import logging
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.core.config import get_settings
from src.agents.orchestrator import OrchestratorAgent
from src.services.github_client import GitHubClient

async def test_configuration():
    """Test basic configuration and connections."""
    print("🧪 Testing AI Code Review System Configuration")
    print("=" * 50)
    
    try:
        # Test settings loading
        settings = get_settings()
        print(f"✅ Settings loaded successfully")
        print(f"   - Data directory: {settings.data_directory}")
        print(f"   - Azure OpenAI endpoint: {settings.azure_openai_endpoint}")
        
        # Test GitHub client
        github_client = GitHubClient()
        github_connected = await github_client.test_connection()
        
        if github_connected:
            print("✅ GitHub API connection successful")
        else:
            print("❌ GitHub API connection failed")
            print("   Check your GITHUB_TOKEN in .env file")
        
        await github_client.close()
        
        # Test orchestrator initialization
        try:
            orchestrator = OrchestratorAgent()
            print("✅ Orchestrator agent initialized successfully")
        except Exception as e:
            print(f"❌ Orchestrator initialization failed: {str(e)}")
        
        print("\n📊 Configuration Summary:")
        print(f"   - Azure OpenAI Primary: {settings.azure_openai_primary_deployment}")
        print(f"   - Azure OpenAI Secondary: {settings.azure_openai_secondary_deployment}")
        print(f"   - Notification Email: {settings.notification_email_from}")
        print(f"   - Microsoft Tenant ID: {settings.microsoft_tenant_id[:8]}..." if settings.microsoft_tenant_id else "   - Microsoft Tenant ID: Not configured")
        
        print("\n✅ Configuration test completed!")
        print("🚀 Ready to start the application with: python main.py")
        
    except Exception as e:
        print(f"❌ Configuration test failed: {str(e)}")
        print("\n🔧 Please check:")
        print("   1. .env file exists and contains required values")
        print("   2. Virtual environment is activated")
        print("   3. Dependencies are installed correctly")
        return False
    
    return True

async def test_sample_repository():
    """Test with a sample public repository."""
    print("\n🧪 Testing Repository Validation")
    print("-" * 30)
    
    try:
        github_client = GitHubClient()
        
        # Test with a well-known public repository
        test_repo_url = "https://github.com/microsoft/semantic-kernel"
        repo_info = await github_client.validate_repository(test_repo_url)
        
        if repo_info:
            print(f"✅ Repository validation successful")
            print(f"   - Repository: {repo_info['full_name']}")
            print(f"   - Language: {repo_info.get('language', 'Unknown')}")
            print(f"   - Stars: {repo_info.get('stargazers_count', 0)}")
        else:
            print("❌ Repository validation failed")
            print("   This might be due to rate limiting or token issues")
        
        await github_client.close()
        
    except Exception as e:
        print(f"❌ Repository test failed: {str(e)}")

def main():
    """Run configuration tests."""
    logging.basicConfig(level=logging.WARNING)  # Reduce log noise during testing
    
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    success = loop.run_until_complete(test_configuration())
    
    if success:
        loop.run_until_complete(test_sample_repository())

if __name__ == "__main__":
    main()
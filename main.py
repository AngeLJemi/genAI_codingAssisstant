"""Main entry point for the AI Code Review System."""

import asyncio
import logging
import os
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.core.config import get_settings


async def main():
    """Main entry point for the application."""
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('ai_code_review.log')
        ]
    )
    
    logger = logging.getLogger(__name__)
    logger.info("Starting AI Code Review System")
    
    try:
        # Initialize settings and create data directories
        settings = get_settings()
        os.makedirs(settings.data_directory, exist_ok=True)
        
        logger.info(f"Data directory: {settings.data_directory}")
        logger.info(f"Azure OpenAI endpoint: {settings.azure_openai_endpoint}")
        
        # Start the FastAPI server
        import uvicorn
        from src.api.main import app
        
        logger.info("Starting FastAPI server...")
        
        # Run the FastAPI application
        config = uvicorn.Config(
            app,
            host="0.0.0.0",
            port=8000,
            log_level="info",
            reload=False  # Set to True for development
        )
        
        server = uvicorn.Server(config)
        await server.serve()
        
    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error(f"Application error: {str(e)}")
        raise
    finally:
        logger.info("AI Code Review System shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())
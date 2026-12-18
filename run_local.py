"""Local development launcher for AI Test Case Generator."""

from backend.app import create_app
from backend.config import Config

if __name__ == "__main__":
    app = create_app()
    print(f"Starting AI Test Case Generator at http://{Config.HOST}:{Config.PORT}")
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)

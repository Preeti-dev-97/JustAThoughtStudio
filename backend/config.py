
import os
from pathlib import Path
from dotenv import load_dotenv


# Get the backend directory path.
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from backend/.env.
load_dotenv(BASE_DIR / ".env")

# Read the Pixabay API key.
PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "").strip()

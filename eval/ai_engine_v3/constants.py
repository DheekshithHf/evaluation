# ai_engine_v3/constants.py
import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

# Get the directory where this config.py file is located (ai_engine_v3/)
BASE_DIR = Path(__file__).resolve().parent

# Define SANDBOX_DIR relative to ai_engine_v3/
SANDBOX_DIR = os.path.join(BASE_DIR, "sandbox")

# Ensure the sandbox directory exists
os.makedirs(SANDBOX_DIR, exist_ok=True)

# AWS Configuration (keep these from environment variables for security)
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION_NAME = os.getenv("AWS_REGION_NAME", "us-east-1")

import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

OPENRGB_HOST = "localhost"
OPENRGB_PORT = 6742
POLL_INTERVAL = 0.5

MODEL_ORCHESTRATOR = "claude-sonnet-4-6"
MODEL_SUBAGENT = "claude-haiku-4-5-20251001"
MAX_TOKENS = 1024
MAX_RETRIES = 3
MAX_ITERATIONS = 10

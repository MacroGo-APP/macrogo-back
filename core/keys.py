import os

GEMINI_KEY = os.getenv("GEMINI_KEY") or os.getenv("GEMINI_API_KEY")
USDA_API_KEY = os.getenv("USDA_API_KEY", "DEMO_KEY")

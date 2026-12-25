"""Check that the Gemini API key in .env works. Prints only a short status, never the key."""
import os
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("GEMINI_API_KEY", "")
model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
if not key:
    raise SystemExit("No GEMINI_API_KEY found. Is the .env file in the project folder?")
print(f"Key found: {len(key)} characters. Model: {model}")

from google import genai

client = genai.Client(api_key=key)
reply = client.models.generate_content(model=model, contents="Reply with exactly: key works")
print("Gemini says:", reply.text.strip())

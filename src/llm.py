import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
BIG = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
SMALL = os.getenv("GROQ_SMALL_MODEL", "openai/gpt-oss-20b")


def _get_client():
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is not set. Add GROQ_API_KEY=your_key to your .env file."
        )
    return OpenAI(api_key=api_key, base_url=GROQ_BASE_URL)


def chat(model, messages, **kwargs):
    """
    Send a chat completion request to Groq's OpenAI-compatible API.
    """
    client = _get_client()
    return client.chat.completions.create(
        model=model,
        messages=messages,
        **kwargs,
    )

"""Gemini adapter: sends a prompt to Gemini and returns the text answer."""
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from triage.providers.base import LLMProvider


class GeminiProvider(LLMProvider):
    def __init__(self):
        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Gemini API Key not found in environment variables. "
                "Please set GEMINI_API_KEY."
            )

        self.client = genai.Client(api_key=api_key)
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    def classify(self, prompt: str) -> str:
        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                max_output_tokens=1500,
                response_mime_type="application/json",
            ),
        )

        candidates = response.candidates or []
        if (
            candidates
            and candidates[0].finish_reason == types.FinishReason.MAX_TOKENS
        ):
            raise RuntimeError("Gemini's answer was cut off: increase max_output_tokens")

        if not response.text:
            raise RuntimeError("Gemini returned no text")

        return response.text
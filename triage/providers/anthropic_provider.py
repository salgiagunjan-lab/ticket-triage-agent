"""Anthropic adapter: sends a prompt to Claude and returns the text answer.

Reads ANTHROPIC_API_KEY, ANTHROPIC_MODEL and ANTHROPIC_THINKING from the environment.
"""
from triage.providers.base import LLMProvider
import anthropic
import os
from dotenv import load_dotenv

# model name -> what to send to turn thinking off
THINKING_OFF = {
    "claude-haiku-5-5": {"type": "disabled"},
    "claude-sonnet-5-5": {"type": "between_tools"},
}
load_dotenv()

class AnthropicProvider(LLMProvider):
     
    def __init__(self):
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise RuntimeError("Anthropic API Key not found in environment variables. Please set ANTHROPIC_API_KEY.")
        self.client = anthropic.Client(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
        self.thinking = os.getenv("ANTHROPIC_THINKING", "off")  # Default to "off" if not set
        if self.thinking not in ("on", "off"):
            raise ValueError(f"ANTHROPIC_THINKING must be 'on' or 'off', got {self.thinking!r}")
     
    def classify(self, prompt: str) -> str:
        kwargs = {
            "model": self.model,
            "max_tokens": 2500,
            "messages": [{"role": "user", "content": prompt}],
        }
        thinking = self._thinking_param()
        if thinking is not None:
            kwargs["thinking"] = thinking
        response = self.client.messages.create(**kwargs)    

        if (response.stop_reason == "max_tokens"):
            raise RuntimeError("Claude's answer was cut off: increase max_tokens")

        parts = [block.text for block in response.content if block.type == "text"]
        if not parts:
            raise RuntimeError("Claude returned no text block")
        return "".join(parts)

    def _thinking_param(self):
        """Return what to send as `thinking`, or None to leave it out."""
        if self.thinking == "on":
            return None          # thinking is on by default when the parameter is absent
        if self.model not in THINKING_OFF:
            raise ValueError(f"ANTHROPIC_THINKING is set to 'off', but the code doesn't know how to turn thinking off for {self.model!r} model.")
        return THINKING_OFF[self.model]
    
    def thinking_sent(self):
        """Return a string describing the thinking setting for this provider."""
        return self.thinking

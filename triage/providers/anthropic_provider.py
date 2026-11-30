"""TODO (Day 2 for OpenAI, Day 4 for the others): implement classify() for this vendor.

Read the API key from the environment (python-dotenv), never hard-code it.
"""
from triage.providers.base import LLMProvider
import anthropic
import os
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()

class AnthropicProvider(LLMProvider):
     
     def __init__(self):
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise RuntimeError("Anthropic API Key not found in environment variables. Please set ANTHROPIC_API_KEY.")
        self.client = anthropic.Client(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
        self.thinking = os.getenv("ANTHROPIC_THINKING", "between_tools")  # Default to between_tools if not set
        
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
        if self.thinking == "enabled":
            return None  # thinking == "on"
         # thinking == "off"
        if "haiku" in self.model:
            return {"type": "disabled"}
        elif "sonnet" in self.model:
            return {"type": "between_tools"}

    

"""Command line entry point."""
import argparse
import json
import os

from triage.classifier import classify_ticket
from triage.loader import get_ticket, load_tickets
from triage.providers.anthropic_provider import AnthropicProvider
from triage.providers.openai_provider import OpenAIProvider
from triage.providers.gemini_provider import GeminiProvider


PROVIDER_CHOICES = ("anthropic", "openai", "gemini")


def add_provider_arguments(parser, include_model_options=False):
    """Add provider selection and optionally model/thinking CLI arguments."""
    parser.add_argument(
        "--provider",
        choices=PROVIDER_CHOICES,
        required=True,
        help="AI provider to use",
    )
    if include_model_options:
        parser.add_argument("--model", default=None)
        parser.add_argument("--thinking", choices=["on", "off"], default=None)


def get_provider(name: str):
    providers = {
        "anthropic": AnthropicProvider,
        "openai": OpenAIProvider,
        "gemini": GeminiProvider,
    }
    provider_class = providers.get(name)
    if provider_class is None:
        raise ValueError(f"Unknown provider: {name}")
    return provider_class()


def configure_provider_environment(provider_name, model=None, thinking=None):
    """Set provider-specific environment values before creating the provider."""
    environment_names = {
        "anthropic": ("ANTHROPIC_MODEL", "ANTHROPIC_THINKING"),
        "openai": ("OPENAI_MODEL", None),
        "gemini": ("GEMINI_MODEL", None),
    }
    if provider_name not in environment_names:
        raise ValueError(f"Unknown provider: {provider_name}")

    model_name, thinking_name = environment_names[provider_name]
    if model:
        os.environ[model_name] = model
    if thinking and thinking_name:
        os.environ[thinking_name] = thinking


def main():
    parser = argparse.ArgumentParser(prog="triage")
    sub = parser.add_subparsers(dest="command", required=True)

    triage_cmd = sub.add_parser("triage", help="Triage one ticket")
    triage_cmd.add_argument("--ticket", required=True, help="Ticket ID to triage")
    triage_cmd.add_argument("--file", default="data/tickets.json", help="Path to the tickets file")
    add_provider_arguments(triage_cmd)
    triage_cmd.add_argument("--delay", type=float, default=0.0, help="Delay in seconds between ticket classifications")
    args = parser.parse_args()

    if args.command == "triage":
        tickets = load_tickets(args.file)
        ticket = get_ticket(tickets, args.ticket)
        provider = get_provider(args.provider)
        result = classify_ticket(ticket, provider)
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
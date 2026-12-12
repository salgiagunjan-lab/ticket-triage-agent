"""Command line entry point."""
import argparse
import json

from triage.loader import load_tickets, get_ticket
from triage.classifier import classify_ticket
from triage.providers.anthropic_provider import AnthropicProvider
from triage.providers.openai_provider import OpenAIProvider
from triage.providers.gemini_provider import GeminiProvider


def get_provider(name: str):
    if name == "anthropic":
        return AnthropicProvider()
    elif name == "openai":
        return OpenAIProvider()
    elif name == "gemini":
        return GeminiProvider()
    else:
        raise ValueError(f"Unknown provider: {name}")
def main():
    parser = argparse.ArgumentParser(prog="triage")
    sub = parser.add_subparsers(dest="command", required=True)

    triage_cmd = sub.add_parser("triage", help="Triage one ticket")
    triage_cmd.add_argument("--ticket", required=True, help="Ticket ID to triage")
    triage_cmd.add_argument("--file", default="data/tickets.json", help="Path to the tickets file")
    triage_cmd.add_argument("--provider", choices=["anthropic", "openai", "gemini"], required=True, help="AI provider to use")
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
from triage.loader import load_tickets, load_labels
from triage.classifier import classify_ticket
from triage.cli import get_provider
from pathlib import Path
import json
import argparse
import os

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--provider", choices=["anthropic", "openai"], default="anthropic")
    parser.add_argument("--model", default=None)
    parser.add_argument("--thinking", choices=["enabled", "disabled", "between_tools"], default=None)
    
    args = parser.parse_args()

    #load tickets from tickets.json
    ROOT = Path(__file__).resolve().parent.parent
    tickets = load_tickets(ROOT / "data" / "tickets.json")
    
    #load labels from labels.json
    labels = load_labels(ROOT / "data" / "labels.json")

    #initialize provider
    if args.model:
        os.environ["ANTHROPIC_MODEL"] = args.model        # the value from args
    if args.thinking:
        os.environ["ANTHROPIC_THINKING"] = args.thinking     # the value from args
    provider = get_provider(args.provider)
        
    print(f"Classifying tickets using provider: {args.provider}, model: {provider.model}, thinking: {getattr(provider, 'thinking', 'n/a')}")
    for ticket in tickets[:args.limit]: 
        answer = classify_ticket(ticket, provider)
        print(f"Ticket {ticket['id']} classified by model as: {answer['category']} with priority {answer['priority']} ||")
        print(f"                                 Expected: {labels[ticket['id']]['category']} with priority {labels[ticket['id']]['priority']}")

if __name__ == "__main__":
    main()
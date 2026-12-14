"""Load ticket and label data."""

import json
from pathlib import Path


def load_tickets(path):
    """Return a list of ticket dicts read from a JSON file."""
    with open(path, encoding="utf-8") as f:
        tickets = json.load(f)
    return tickets


def load_labels(path):
    """Return a dictionary of labels read from a JSON file."""
    with open(path, encoding="utf-8") as f:
        labels = json.load(f)
    return labels


def load_tickets_and_labels(root):
    """Load the project tickets and labels from its data directory."""
    data_dir = Path(root) / "data"
    tickets = load_tickets(data_dir / "tickets.json")
    labels = load_labels(data_dir / "labels.json")
    return tickets, labels


def get_ticket(tickets, ticket_id): 
    """Return a ticket dict from a list of tickets by ticket_id."""
    for ticket in tickets:
        if ticket["id"] == ticket_id:
            return ticket
    raise KeyError("Ticket not found: " + str(ticket_id))
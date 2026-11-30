from triage.loader import load_tickets, get_ticket
from triage.classifier import classify_ticket
from triage.providers.anthropic_provider import AnthropicProvider
import json

#load tickets from tickets.json
tickets = load_tickets("C:\\Users\\salgi\\dev\\ticket-triage-agent\\data\\tickets.json")

#load labels from labels.json
labels = json.load(open("C:\\Users\\salgi\\dev\\ticket-triage-agent\\data\\labels.json"))
for i in range(1,4): 
    ticket = get_ticket(tickets, f"T-100{i}")
    answer = classify_ticket(ticket, provider=AnthropicProvider())
    print(f"Ticket {ticket['id']} classified by model as: {answer['category']} with priority {answer['priority']} || \
    Expected: {labels[ticket['id']]['category']} with priority {labels[ticket['id']]['priority']}")
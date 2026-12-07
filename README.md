# Partner Ticket Triage Agent

> Status: in progress

A command-line agent that triages partner support tickets for a card issuing and stablecoin payments platform. It classifies each ticket, extracts technical details, runs a live health check, applies rule-based escalation, and recommends an owner and a first step.

All tickets are synthetic. No real customer data is used.

## The problem

Partner support at a card issuing and stablecoin payments platform loses time on the same first step for every ticket: working out what the problem is, how urgent it is, and who should own it. Partners report card declines, webhook failures, API errors, settlement delays and compliance holds in free text with partial details, so done by hand triage is slow, varies from engineer to engineer, and a real P1 can sit in the queue looking like a routine ticket. This project is a command-line agent that does that first pass: it classifies each ticket, extracts the technical details, and suggests a first troubleshooting step, so an engineer starts from a structured case instead of a raw message.

All tickets are synthetic; no real customer data is used. Not built yet: retry and human-review fallback, rule-based escalation, owner-queue routing and the live health check.

## Sample run

Input, ticket `T-1001` from `data/tickets.json` (synthetic):

```json
{
  "id": "T-1001",
  "partner": "Larkspur Bank",
  "subject": "Cardholder declined twice at grocery store",
  "body": "Hi team,\n\nOne of our cardholders (token crd_7c21e) was declined twice today at a grocery store, about 10 minutes apart. Funds are available on our side, the balance is well above the purchase amount. In the dashboard the decline reason shows response code 65.\n\nOther cards for the same customer worked fine this afternoon. Could you tell us why this one was declined and whether we need to change a limit on our end?\n\nThanks,\nPriya",
  "created_at": "2026-10-05T15:22:00Z"
}
```

Command:

```powershell
python -m triage.cli triage --ticket T-1001
```

Output (`claude-haiku-5-5`):

```json
{
  "category": "card_auth_decline",
  "priority": "P3",
  "confidence": 0.9,
  "reasoning": "A single cardholder's card was declined twice with response code 65 while the partner's other cards work, which affects one end user with no broken integration, so it fits P3.",
  "extracted": {
    "http_status": null,
    "endpoint": null,
    "error_code": "65",
    "request_id": null,
    "event_ids": []
  },
  "first_step": "Check the card's decline details for response code 65 in the dashboard and review the card's spending limits and transaction frequency limits to see which limit was hit.",
  "ticket_id": "T-1001"
}
```

This matches my hand label for the ticket (`card_auth_decline`, P3).

## Results

TODO: accuracy per provider, P1 recall, and where it failed.
Observation 1: Claude got T-1040 wrong on both fields compared with my labels.

            My label	                Claude (haiku, thinking off)
category	api_auth_integration_error	platform_outage_latency
priority	P1	                        P2

Observation 2: 
Three runs: First, on Haiku 5.5 with thinking off. Second, on Haiku 5.5 with thinking on. Third, on Sonnet 5.5. Here is the model-comparison result for T-1040:

Setup	                    Category	    Priority
Haiku 5.5,thinking off	    wrong	        wrong (P2)
Haiku 5.5,thinking on	      wrong	        right (P1)
Sonnet 5.5	                right	        right

Limitations: 
A few tickets are judgment calls. Example T-1040, where the symptom suggests an outage but the evidence points to the partner's side. So I took a judgement call with the issue category. I expect different LLMs to disagree on this one. So in comparing the models, results on this ticket count for less than results on clear tickets. 

## Setup

```
git clone https://github.com/salgiagunjan-lab/ticket-triage-agent.git
cd ticket-triage-agent
python -m venv .venv
.venv\Scripts\activate        # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env        # then add your API key(s)
python -m triage.cli --file data/tickets.json --provider anthropic
```


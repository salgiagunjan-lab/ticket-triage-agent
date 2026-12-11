# Partner Ticket Triage Agent

> Status: in progress

A command-line agent that triages partner support tickets for a card issuing and stablecoin payments platform. It classifies each ticket by category and priority, extracts the technical details an engineer needs first, and suggests a first troubleshooting step. Claude is the default model; OpenAI can be selected with a flag.

All tickets are synthetic. No real customer data is used.

**Built so far:** ticket loader, prompt and classifier, swappable providers (Anthropic, OpenAI), schema validation of the model's output, and an evaluation script that scores predictions against hand-written labels.

**Not built yet:** retry and human-review fallback, rule-based escalation, owner-queue routing, live health check.

## The problem

Partner support at a card issuing and stablecoin payments platform loses time on the same first step for every ticket: working out what the problem is, how urgent it is, and who should own it. Partners report card declines, webhook failures, API errors, settlement delays and compliance holds in free text with partial details, so done by hand triage is slow, varies from engineer to engineer, and a real P1 can sit in the queue looking like a routine ticket.

This project is a command-line agent that does that first pass: it classifies each ticket, extracts the technical details, and suggests a first troubleshooting step, so an engineer starts from a structured case instead of a raw message.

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

TODO: accuracy per setup across all 40 tickets, P1 recall, and where it failed.

Note: The OpenAI comparison was limited by a 50 request/day cap on my account, so that run was repeated after reset

### One ticket, three setups

T-1040 is a ticket where only the partner's production servers get 504s after an overnight data centre move; staging and the engineer's laptop work fine. My label is `api_auth_integration_error` / P1.

| Setup | Category | Priority |
| --- | --- | --- |
| Haiku 5.5, thinking off | `platform_outage_latency` — wrong | P2 — wrong, under-prioritised |
| Haiku 5.5, thinking on | wrong | P1 — correct |
| Sonnet 5.5 | `api_auth_integration_error` — correct | P1 — correct |

One run per setup on a single ticket, so this is a lead rather than a measurement. It is what made me build the evaluation across all 40 tickets instead of judging by eye.

## Limitations

- A few tickets are judgment calls. T-1040 is the clearest: the symptom suggests a platform outage, but the evidence points to the partner's side, so I made a call on the category and I expect models to disagree on it. In comparing setups, results on this ticket count for less than results on unambiguous tickets.
- The labels are my own judgment, not a consensus. They are the answer key, so any accuracy number is accuracy against one experienced support engineer's reading.
- 40 tickets is a small set. A difference of one or two tickets between setups is within run-to-run variation, not a real difference.
- The model's output varies between runs on the same ticket, so single runs are not repeatable evidence.

## Setup

Requires Python 3.11 or later and your own API key. API usage is billed to your account.

```powershell
git clone https://github.com/salgiagunjan-lab/ticket-triage-agent.git
cd ticket-triage-agent
python -m venv .venv
.venv\Scripts\activate        # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env        # then add your API key(s)
```

Triage one ticket:

```powershell
python -m triage.cli triage --ticket T-1001
python -m triage.cli triage --ticket T-1001 --provider openai
```

Run the tests (no API key needed):

```powershell
python -m pytest
```

## Notes on building the Claude provider

**Claude's response is a list of blocks, not a string.** My first run failed with `AttributeError: 'ThinkingBlock' object has no attribute 'text'` on `response.content[0].text`. With Haiku 5.5 the first block was the model's reasoning, which has no `.text` on it. I keep only the blocks whose type is `"text"` and join them, so the code doesn't depend on which block comes first.

**The JSON wasn't JSON.** `json.loads` kept failing with `Expecting value: line 1 column 1 (char 0)`, and it was intermittent, so the same ticket would parse on one run and fail on the next. Printing the raw string with `repr()` showed why: Claude had wrapped a perfectly good JSON object in a markdown code fence. OpenAI's JSON mode had been forcing clean output, so this only appeared after I switched providers. I handle the fence before parsing, and the model's output is validated against a schema afterwards either way.

**There's no way to turn thinking on explicitly.** `thinking={"type": "enabled"}` returned a 400: `thinking.enabled.budget_tokens: Field required`. Supplying a budget isn't an option either, because Haiku 5.5 rejects a fixed budget. Thinking is already on when the parameter is absent, so "on" means leaving it out of the request entirely.

**Turning thinking off is model-specific.** `{"type": "disabled"}` works on Haiku 5.5; Sonnet 5.5 needs `{"type": "between_tools"}`, which I confirmed by running it. I also got `thinking: Input should be an object` when I passed my own `"on"`/`"off"` value straight through to the API. So the setting stays `on`/`off` at the command line and the provider translates it for the model in use, rather than exposing API values that only work on some models.

**Reasoning shares the token budget with the answer.** Because thinking tokens count against `max_tokens`, a response can come back truncated with no usable answer in it. The provider checks `response.stop_reason` and fails loudly if it is `"max_tokens"`, and also if no text block came back, rather than passing an empty string to the JSON parser.

## What I'd build next

- Retry once on an invalid answer, then route the ticket to a human-review queue, along with any answer below a confidence threshold.
- Deterministic escalation rules that override the model, for the P1 signals it cannot see from a single ticket. Three partners reporting the same error within 30 minutes is one incident, not three P2s.
- Owner-queue routing from the category, using the queues in `data/taxonomy.md`.
- With real data: connect to a ticketing system, learn from engineers' corrections, and add SLA timers per priority.
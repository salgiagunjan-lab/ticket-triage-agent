# Partner Ticket Triage Agent

> Status: in progress

A command-line agent that triages partner support tickets for a card issuing and stablecoin payments platform. For each ticket it returns a category, a priority (P1–P4), a confidence score, the technical details an engineer needs first, and a suggested first step. Claude is the default; OpenAI and Gemini can be selected with a flag. All tickets are synthetic — no real customer data.

**Built:** loader, prompt and classifier, swappable providers, schema validation of the model's output, and an evaluation script that scores predictions against my own labels.
**Not built yet:** retry and human-review fallback, rule-based escalation, owner-queue routing, live health check.

## The problem

Partner support loses time on the same first step for every ticket: what is the problem, how urgent is it, who owns it. Partners report card declines, webhook failures, API errors, settlement delays and compliance holds in free text with partial details, so triage by hand is slow, varies between engineers, and a real P1 can sit in the queue looking routine. This agent does that first pass, so an engineer starts from a structured case instead of a raw message.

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

```powershell
python -m triage.cli triage --ticket T-1001
```

Output (`claude-haiku-5-5`, thinking on):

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

Matches my hand label (`card_auth_decline`, P3).

## Results

All 40 tickets, one run per setup, scored against my own labels. No ticket failed in these five runs. Under-rated means the model chose a *less* urgent priority than my label; over-rated means more urgent.

| Setup | Category | Priority | P1 recall | Under | Over | Median latency | Mean confidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Haiku 5.5, thinking off | 38/40 (95%) | 23/40 (58%) | 3/5 | 3 | 14 | 1.5s | 0.86 |
| Haiku 5.5, thinking on | 37/40 (93%) | 29/40 (73%) | 3/5 | 3 | 8 | 3.1s | 0.83 |
| **Sonnet 5.5, thinking off** | **38/40 (95%)** | **33/40 (83%)** | **4/5** | **2** | **5** | 2.1s | 0.83 |
| Sonnet 5.5, thinking on | 38/40 (95%) | 32/40 (80%) | 3/5 | 3 | 5 | 2.3s | 0.80 |
| Gemini 3.5 Flash Lite | 37/40 (93%) | 27/40 (68%) | 1/5 | 5 | 8 | 0.9s | 0.96 |

- **Category is solved; priority is the whole problem.** Every setup gets 37 or 38 of 40 categories. Priority ranges from 58% to 83%.
- **Reasoning compensates for a smaller model.** Haiku gains six correct priorities with thinking on, almost entirely by over-rating less (14 down to 8), at double the latency. Sonnet's two runs differ by one ticket, which is noise. Sonnet with thinking off is the best setup here.
- **Everything over-escalates.** Over-rated beats under-rated in every run, 14 to 3 at worst. Safer for triage, but it is what causes alert fatigue, and a single accuracy figure hides it — which is why the two directions are reported separately.
- **No setup caught all five P1s; T-1021 was missed by all five.** T-1021 to T-1023 are three partners reporting the same outage within half an hour, P1 only because of what the *other* tickets say. A model classifying one ticket at a time cannot see that, so this is not a prompt problem. It is the measured case for deterministic escalation rules.
- **Claude's confidence is usable; Gemini's is not.** Claude averages 0.80–0.86 and drops where it is wrong (T-1039 at 0.30–0.50, T-1018 at 0.60–0.70). Gemini averages 0.96 and is confidently wrong, including T-1023 at 0.95. A confidence threshold for human review would work on Claude and be useless on Gemini.

### Where every model disagrees with me

| Ticket | Field | My label | Models wrong |
| --- | --- | --- | --- |
| T-1009 | category | `api_auth_integration_error` | 5/5 (all said webhook) |
| T-1039 | category | `card_auth_decline` | 5/5 (all said platform outage) |
| T-1006, T-1021, T-1024, T-1039 | priority | P3, P1, P3, P3 | 5/5 (all said P2) |
| T-1018, T-1022, T-1036 | priority | P2, P1, P4 | 4/5 |

Unanimous disagreement means one of three things: my label is wrong, the taxonomy's signals point the wrong way, or the models genuinely over-escalate. These are the next thing to investigate, rather than tuning the prompt against aggregate accuracy.

### The anecdote that didn't reproduce

Before building the evaluation I compared one hard ticket by hand. On T-1040 — 504s from a partner's new data centre, while staging and their laptop work fine — Haiku with thinking off got category and priority wrong, Haiku with thinking on fixed the priority, and Sonnet got both right. That looked like a clean finding, and it is why I built the evaluation instead of judging by eye. In the full runs, Haiku with thinking off got T-1040 **right** on both fields. One run on one ticket is an anecdote, and I would have published it as a result.

## Limitations

- **One run per setup.** Output varies between runs, so one- or two-ticket differences are noise. The Haiku thinking comparison (six tickets) is probably real; the Sonnet one (one ticket) is not.
- **The labels are my own judgment**, not a consensus, so every figure is accuracy against one experienced support engineer's reading. 40 tickets is small, and only five are P1, so 3/5 versus 4/5 is one ticket. Some tickets are genuine judgment calls — T-1040 most clearly, where the symptom suggests a platform outage but the evidence points to the partner's side.
- **Transient API failures count as wrong answers.** A 429 or 503 produces a row with no prediction, which counts against accuracy even though the model never saw the ticket. Every run above had zero failures and I discarded runs that didn't, but with no retry yet, a clean run depends on luck.
- **The OpenAI comparison was never completed.** The free tier allows 50 requests a day plus a token budget that 40 tickets exhaust, so two attempts failed partway — and the failures landed on four of my five P1 tickets, so partial results would have been misleading on the metric I care about most. I used Gemini as the second vendor instead.
- **The Gemini run's reasoning setting is unrecorded.** The thinking abstraction is Anthropic-specific, so that run used the model's default and the column reads `NA`.
- **No cost figures.** Token counts aren't captured yet, so the comparison covers accuracy and latency only.

## Setup

Python 3.11 or later, and your own API key — usage is billed to your account.

```powershell
git clone https://github.com/salgiagunjan-lab/ticket-triage-agent.git
cd ticket-triage-agent
python -m venv .venv
.venv\Scripts\activate        # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env        # then add your API key(s)
```

```powershell
python -m triage.cli triage --ticket T-1001 --provider gemini          # triage one ticket
python -m triage.evaluate --provider anthropic --model claude-sonnet-5-5 --thinking off --output csv
python -m triage.evaluate --provider anthropic --model claude-sonnet-5-5 --thinking off --output json
python -m triage.rules --input "output/eval_<model>_<thinking>_<timestamp>.json"
python -m pytest                                                        # tests, no API key needed
```

The evaluation JSON contains the run summary and ticket results, including the predicted category, partner, and creation time. Pass its generated path to `triage.rules` to create a sibling `incidents_*.json` file. Tickets in a matching predicted-category cluster (at least three distinct partners within 30 minutes) receive `final_priority: "P1"` and the `incident_cluster_rule` identifier; other tickets retain their predicted priority and have a null rule value.

Free tiers will interrupt a 40-ticket evaluation: OpenAI caps requests per day, Gemini per minute. The per-minute limit clears on its own; the per-day one does not.

## Notes on building the providers

**Claude's response is a list of blocks, not a string.** My first run failed with `AttributeError: 'ThinkingBlock' object has no attribute 'text'` on `response.content[0].text` — the first block was the model's reasoning, which has no `.text`. I keep only blocks of type `"text"` and join them, so the code doesn't depend on block order.

**The JSON wasn't JSON.** `json.loads` kept failing with `Expecting value: line 1 column 1 (char 0)`, intermittently, so the same ticket would parse on one run and fail on the next. `repr()` on the raw string showed why: Claude had wrapped a valid JSON object in a markdown code fence. OpenAI's JSON mode had been forcing clean output, so this only appeared after switching providers. I strip the fence before parsing, and validate against a schema either way.

**There is no way to turn thinking *on* explicitly.** `thinking={"type": "enabled"}` returns `thinking.enabled.budget_tokens: Field required`, and a fixed budget is rejected on Haiku 5.5. Thinking is already on when the parameter is absent, so "on" means omitting it.

**Turning thinking off is model-specific.** `{"type": "disabled"}` works on Haiku 5.5; Sonnet 5.5 needs `{"type": "between_tools"}`. Passing my own `"on"`/`"off"` value straight through gave `thinking: Input should be an object`. So the setting stays `on`/`off` at the command line and the provider translates it per model, raising an error for a model it has no mapping for rather than silently leaving thinking on and labelling the run "off" — a mislabelled run is worse than a failed one when the point is comparing setups. Each run records both my setting and the value actually sent.

**Reasoning shares the output token budget, on two vendors.** Thinking tokens count against `max_tokens` on Claude, so a response can return truncated with no usable answer. The provider checks `response.stop_reason` and fails loudly on `"max_tokens"`, and also if no text block came back, rather than handing an empty string to the JSON parser. A newer Gemini model later produced the same failure under a different name: `max_output_tokens` is a combined budget there, and the model reasons at a high level by default, so a cap that was ample for Claude returned nothing. Same problem, different parameter, different error — the kind of difference the provider abstraction exists to absorb.

**Three kinds of API failure, needing three responses.** Gemini's free-tier 429 is a per-minute limit and clears in under a minute. OpenAI's 429 is a per-day cap and clears in a day. A Gemini 503 means brief overload and usually succeeds on retry. All three currently land in the same handler and are recorded as wrong answers, which is why a clean run depends on luck.

## What I'd build next

- **Retry on transient failures:** a shared exception type on the provider interface, each adapter translating its own 429s and 503s into it, and a few retries with a wait before recording a failure. The interface currently describes only the happy path, which is why vendor error strings would otherwise leak into the scoring code.
- **Retry once on an invalid answer**, then route to a human-review queue, along with anything below a confidence threshold — built on Claude's confidence, not Gemini's.
- **Deterministic escalation rules that override the model**, for P1 signals invisible in a single ticket. Three partners with the same error in 30 minutes is one incident, not three P2s.
- **Owner-queue routing** from the category, using `data/taxonomy.md`.
- **Re-read the tickets every model disputed** and decide whether the label or the taxonomy needs changing.
- **Repeat runs** so the comparison rests on more than one sample, and capture token counts so cost sits next to accuracy.
- With real data: connect to a ticketing system, learn from engineers' corrections, add SLA timers per priority.
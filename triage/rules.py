"""Apply deterministic incident-cluster rules to evaluation JSON output."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

INCIDENT_THRESHOLD = 3  # Example threshold for incident detection
INCIDENT_TIME_WINDOW = 1800  # Time window in seconds. Eg 30 minutes
INCIDENT_CLUSTER_RULE = (
    f"incident_cluster_{INCIDENT_THRESHOLD}_partners_"
    f"{INCIDENT_TIME_WINDOW // 60}min"
)


def _timestamp_seconds(value):
    """Convert a numeric or ISO-8601 timestamp to Unix seconds."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value

    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def _ticket_timestamp(ticket):
    """Return the ticket's timestamp as Unix seconds."""
    value = ticket.get("timestamp")
    if value is None:
        value = ticket.get("created_at")
    return _timestamp_seconds(value)


def detect_incident(tickets, created_at, category):
    """Detects if a set of tickets constitutes an incident."""
    created_at = _timestamp_seconds(created_at)
    if created_at is None:
        return None

    incident_tickets = []
    for this_ticket in tickets:
        ticket_timestamp = _ticket_timestamp(this_ticket)
        if ticket_timestamp is None:
            continue
        time_diff = abs(ticket_timestamp - created_at)
        ticket_id = this_ticket.get("ticket_id")
        ticket_category = this_ticket.get("predicted_category")
        partner = this_ticket.get("partner")
        if ticket_id is None or partner is None:
            continue
        if category == ticket_category and time_diff <= INCIDENT_TIME_WINDOW:
            incident_tickets.append((ticket_id, partner))

    partners = {partner for _, partner in incident_tickets}
    return incident_tickets if len(partners) >= INCIDENT_THRESHOLD else None


def apply_escalation_rules(tickets):
    """Return ticket rows with incident cluster priority overrides applied."""
    incident_ticket_ids = set()
    for ticket in tickets:
        category = ticket.get("predicted_category")
        created_at = _ticket_timestamp(ticket)
        if category is None or created_at is None:
            continue

        incident = detect_incident(tickets, created_at, category)
        if incident:
            incident_ticket_ids.update(ticket_id for ticket_id, _ in incident)

    updated_tickets = []
    for ticket in tickets:
        is_incident = ticket.get("ticket_id") in incident_ticket_ids
        updated_ticket = {
            **ticket,
            "final_priority": "P1" if is_incident else ticket.get("predicted_priority"),
            "incident_cluster_rule": INCIDENT_CLUSTER_RULE if is_incident else None,
        }
        updated_tickets.append(updated_ticket)

    return updated_tickets


def build_incident_output_path(input_path):
    """Return a sibling incidents JSON path based on the evaluation input."""
    input_path = Path(input_path)
    if input_path.stem.startswith("eval_"):
        output_stem = "incidents_" + input_path.stem[len("eval_"):]
    else:
        output_stem = f"incidents_{input_path.stem}"
    return input_path.with_name(f"{output_stem}.json")


def write_incident_results(data, output_path):
    """Write updated ticket priorities while preserving the evaluation metadata."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as json_file:
        json.dump(data, json_file, indent=2, ensure_ascii=False)
        json_file.write("\n")


def main():
    parser = argparse.ArgumentParser(
        description="Apply incident cluster rules to evaluation JSON."
    )
    parser.add_argument("--input", type=Path, required=True, help="Evaluation JSON file")
    parser.add_argument("--output", type=Path, help="Path for the updated JSON output")
    args = parser.parse_args()

    with args.input.open(encoding="utf-8") as json_file:
        data = json.load(json_file)

    if not isinstance(data, dict) or not isinstance(data.get("tickets"), list):
        parser.error("Input JSON must be an object containing a 'tickets' list.")

    data["tickets"] = apply_escalation_rules(data["tickets"])
    output_path = args.output or build_incident_output_path(args.input)
    write_incident_results(data, output_path)
    print(f"Updated ticket priorities written to {output_path}")


if __name__ == "__main__":
    main()
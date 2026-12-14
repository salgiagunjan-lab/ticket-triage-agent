"""Apply deterministic incident-cluster rules to evaluation JSON output."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from triage.metrics import p1_recall, priority_accuracy, priority_rating_counts

INCIDENT_THRESHOLD = 3  # Example threshold for incident detection
INCIDENT_TIME_WINDOW = 1800  # Time window in seconds. Eg 30 minutes
INCIDENT_CLUSTER_RULE = (
    f"incident_cluster_{INCIDENT_THRESHOLD}_partners_"
    f"{INCIDENT_TIME_WINDOW // 60}min"
)


def rule_metrics(rows):
    """What the rules changed, and whether they changed it correctly."""
    escalated = [row for row in rows if row.get("escalated_by_rule")]
    false_escalations = [row for row in escalated if row.get("label_priority") != "P1"]

    found_before, labelled = p1_recall(rows)
    found_after, _ = p1_recall(rows, field="final_priority")
    under_before, over_before = priority_rating_counts(rows)
    under_after, over_after = priority_rating_counts(rows, field="final_priority")

    return {
        "priority_accuracy_before": priority_accuracy(rows),
        "priority_accuracy_after": priority_accuracy(rows, field="final_priority"),
        "p1_recall_before": f"{found_before}/{labelled}",
        "p1_recall_after": f"{found_after}/{labelled}",
        "underrated_before": under_before,
        "underrated_after": under_after,
        "overrated_before": over_before,
        "overrated_after": over_after,
        "escalated_count": len(escalated),
        "false_escalations": [row["ticket_id"] for row in false_escalations],
    }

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
    escalated_count = 0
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
        escalated = is_incident and ticket.get("predicted_priority") not in (None, "P1")
        updated_ticket = {
            **ticket,
            "final_priority": "P1" if escalated else ticket.get("predicted_priority"),
            "escalated_by_rule": INCIDENT_CLUSTER_RULE if escalated else None,
        }
        if is_incident:
            escalated_count = escalated_count + 1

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
    parser.add_argument(
        "--output",
        type=Path,
        help=(
            "Optional output file path (not a format choice). "
            "Defaults to a sibling incidents_*.json file derived from --input."
        ),
    )
    args = parser.parse_args()

    with args.input.open(encoding="utf-8") as json_file:
        data = json.load(json_file)

    if not isinstance(data, dict) or not isinstance(data.get("tickets"), list):
        parser.error("Input JSON must be an object containing a 'tickets' list.")

    data["tickets"] = apply_escalation_rules(data["tickets"])
    output_path = args.output or build_incident_output_path(args.input)
    write_incident_results(data, output_path)
    print(f"Updated ticket priorities written to {output_path}")

    data["rule_metrics"] = rule_metrics(data["tickets"])

    rm = data["rule_metrics"]
    print(f"Escalated by rule: {rm['escalated_count']}")
    print(f"False escalations: {rm['false_escalations'] or 'none'}")
    print(f"Priority accuracy: {rm['priority_accuracy_before']:.2%} -> {rm['priority_accuracy_after']:.2%}")
    print(f"P1 recall:         {rm['p1_recall_before']} -> {rm['p1_recall_after']}")
    print(f"Underrated:        {rm['underrated_before']} -> {rm['underrated_after']}")
    print(f"Overrated:         {rm['overrated_before']} -> {rm['overrated_after']}")

if __name__ == "__main__":
    main()
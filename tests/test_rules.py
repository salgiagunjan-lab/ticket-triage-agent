import json

from triage.rules import (
    INCIDENT_CLUSTER_RULE,
    apply_escalation_rules,
    build_incident_output_path,
    detect_incident,
    write_incident_results,
)


def ticket(ticket_id, partner, created_at, category="platform_outage", priority="P2"):
    return {
        "ticket_id": ticket_id,
        "partner": partner,
        "created_at": created_at,
        "predicted_category": category,
        "predicted_priority": priority,
    }


def test_apply_escalation_rules_marks_all_tickets_in_qualifying_cluster():
    tickets = [
        ticket("T-1", "Partner A", "2026-01-01T00:00:00Z"),
        ticket("T-2", "Partner B", "2026-01-01T00:10:00Z"),
        ticket("T-3", "Partner C", "2026-01-01T00:20:00Z"),
        ticket("T-4", "Partner D", "2026-01-01T01:00:00Z"),
    ]

    updated = apply_escalation_rules(tickets)

    assert [row["final_priority"] for row in updated] == ["P1", "P1", "P1", "P2"]
    assert [row["incident_cluster_rule"] for row in updated] == [
        INCIDENT_CLUSTER_RULE,
        INCIDENT_CLUSTER_RULE,
        INCIDENT_CLUSTER_RULE,
        None,
    ]
    assert all(row["predicted_priority"] == "P2" for row in updated)


def test_detect_incident_requires_distinct_partners():
    tickets = [
        ticket("T-1", "Partner A", "2026-01-01T00:00:00Z"),
        ticket("T-2", "Partner A", "2026-01-01T00:05:00Z"),
        ticket("T-3", "Partner B", "2026-01-01T00:10:00Z"),
    ]

    assert detect_incident(
        tickets,
        "2026-01-01T00:00:00Z",
        "platform_outage",
    ) is None


def test_build_incident_output_path_keeps_run_timestamp(tmp_path):
    input_path = tmp_path / "eval_model_on_20260101_000000_123456.json"

    output_path = build_incident_output_path(input_path)

    assert output_path == tmp_path / "incidents_model_on_20260101_000000_123456.json"


def test_write_incident_results_preserves_metadata_and_updated_tickets(tmp_path):
    output_path = tmp_path / "incidents_run.json"
    data = {
        "run_info": {"model": "test-model"},
        "tickets": apply_escalation_rules([
            ticket("T-1", "Partner A", "2026-01-01T00:00:00Z"),
            ticket("T-2", "Partner B", "2026-01-01T00:05:00Z"),
            ticket("T-3", "Partner C", "2026-01-01T00:10:00Z"),
        ]),
    }

    write_incident_results(data, output_path)

    written = json.loads(output_path.read_text(encoding="utf-8"))
    assert written["run_info"] == {"model": "test-model"}
    assert written["tickets"][0]["final_priority"] == "P1"
    assert written["tickets"][0]["incident_cluster_rule"] == INCIDENT_CLUSTER_RULE

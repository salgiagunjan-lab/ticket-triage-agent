"""Tests for the evaluate function."""
import json

from triage.evaluate import (
    category_accuracy,
    p1_precision,
    p1_recall,
    priority_accuracy,
    priority_rating_counts,
    write_json,
)
from triage.output import build_output_path


def test_build_output_path_supports_custom_prefix(tmp_path):
    output_path = build_output_path(
        "claude-sonnet-5-5",
        "on",
        tmp_path,
        "txt",
        prefix="incidents",
    )

    assert output_path.parent == tmp_path / "output"
    assert output_path.name.startswith("incidents_claude-sonnet-5-5_on_")
    assert output_path.suffix == ".txt"


def test_write_json_includes_ticket_metadata_for_rules(tmp_path):
    output_path = tmp_path / "eval_run.json"
    write_json(
        rows=[{
            "ticket_id": "T-1",
            "predicted_category": "platform_outage",
            "predicted_priority": "P2",
        }],
        metrics={},
        run_info={"model": "test-model"},
        tickets=[{
            "id": "T-1",
            "partner": "Example Partner",
            "created_at": "2026-01-01T00:00:00Z",
        }],
        output_path=output_path,
    )

    data = json.loads(output_path.read_text(encoding="utf-8"))
    assert data["tickets"][0]["partner"] == "Example Partner"
    assert data["tickets"][0]["created_at"] == "2026-01-01T00:00:00Z"
    assert data["tickets"][0]["predicted_category"] == "platform_outage"


def row_to_dict(label_category, predicted_category, label_priority, predicted_priority):
    return {
        "label_category": label_category,
        "predicted_category": predicted_category,
        "label_priority": label_priority,
        "predicted_priority": predicted_priority
    }

def test_category_accuracy_all_correct():
    rows = [
        row_to_dict("bug", "bug", "P1", "P1"),
        row_to_dict("feature", "feature", "P2", "P2")
    ]

    assert category_accuracy(rows) == 1.0

def test_category_accuracy_one_wrong():
    rows = [
        row_to_dict("bug", "feature", "P1", "P1"),
        row_to_dict("feature", "feature", "P2", "P2")
    ]

    assert category_accuracy(rows) == 0.5

def test_priority_accuracy_one_wrong():
    rows = [
        row_to_dict("bug", "bug", "P1", "P2"),
        row_to_dict("feature", "feature", "P2", "P2")
    ]

    assert priority_accuracy(rows) == 0.5

def test_p1_recall_some_found():
    rows = [
        row_to_dict("bug", "bug", "P1", "P1"),
        row_to_dict("feature", "feature", "P3", "P3"),
        row_to_dict("bug", "bug", "P1", "P2")        
    ]

    p1_found, p1_labelled = p1_recall(rows)
    assert p1_found == 1
    assert p1_labelled == 2

def test_p1_recall_none_labelled():
    rows = [
        row_to_dict("bug", "bug", "P3", "P3"),
        row_to_dict("feature", "feature", "P2", "P2")
    ]

    p1_found, p1_labelled = p1_recall(rows)
    assert p1_found == 0
    assert p1_labelled == 0

def test_p1_recall_noP1s():
    rows = [
        row_to_dict("bug", "bug", "P3", "P3"),
        row_to_dict("feature", "feature", "P2", "P2")
    ]

    p1_found, p1_labelled = p1_recall(rows)
    assert p1_found == 0
    assert p1_labelled == 0

def test_p1_precision_counts_only_predicted_p1_tickets():
    rows = [
        row_to_dict("bug", "bug", "P1", "P1"),
        row_to_dict("feature", "feature", "P2", "P1"),
        row_to_dict("bug", "bug", "P1", "P2"),
    ]

    p1_found, p1_predicted = p1_precision(rows)
    assert p1_found == 1
    assert p1_predicted == 2

def test_priority_rating_counts_across_all_priority_levels():
    rows = [
        row_to_dict("bug", "bug", "P1", "P3"),
        row_to_dict("feature", "feature", "P4", "P2"),
        row_to_dict("bug", "bug", "P2", "P2"),
        row_to_dict("feature", None, "P3", None),
    ]

    assert priority_rating_counts(rows) == {"underrated": 1, "overrated": 1}

def test_empty_list():
    rows = []
    assert category_accuracy(rows) == 0.0
    assert priority_accuracy(rows) == 0.0
    p1_found, p1_labelled = p1_recall(rows)
    assert p1_found == 0
    assert p1_labelled == 0

def test_failed_ticket_counts_as_wrong():
    rows = [
        row_to_dict("bug", "bug", "P1", "P1"),
        row_to_dict("feature",None, "P2",None)
    ]

    assert category_accuracy(rows) == 0.5
    assert priority_accuracy(rows) == 0.5
    
#record_type,provider,model     ,thinking,thinking_sent,ticket_id,label_category            ,label_priority,predicted_category,predicted_priority,confidence,validation_problems,error,seconds,category_accuracy,priority_accuracy,p1_found,p1_labelled
#ticket     ,openai  ,gpt-6-luna,NA      ,NA           ,T-1040   ,api_auth_integration_error,P1            ,                  ,                  ,          ,                   ,"Error code: 429 - {'error': {'message': 'Rate limit reached for gpt-6-luna in organization org-2px7TnThyWPsw8qca0d9SDwM on requests per day (RPD): Limit 50, Used 50, Requested 1. Please try again in 28m48s. Visit https://platform.openai.com/account/rate-limits to learn more. You can increase your rate limit by adding a payment method to your account at https://platform.openai.com/account/billing.', 'type': 'requests', 'param': None, 'code': 'rate_limit_exceeded'}}",0.5269703001249582,,,,

from triage.loader import load_tickets, load_labels
from triage.classifier import classify_ticket
from triage.cli import get_provider
from pathlib import Path
from triage.schema import validate
import argparse
import csv
import os
import time
from datetime import datetime


TABLE_COLUMNS = (
    ("Ticket_ID", "ticket_id", 10),
    ("Label_Category", "label_category", 40),
    ("Label_Priority", "label_priority", 15),
    ("Predicted_Category", "predicted_category", 40),
    ("Predicted_Priority", "predicted_priority", 20),
    ("Confidence", "confidence", 10),
    ("Validation_Problems", "validation_problems", 30),
    ("Error", "error", 30),
    ("Seconds", "seconds", 10),
)

PRIORITY_RANK = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}


def format_row(values):
    """Format values to fit the terminal table columns."""
    return " | ".join(
        f"{str(value):<{width}}"[:width]
        for value, (_, _, width) in zip(values, TABLE_COLUMNS)
    )


def print_table(rows):
    """Print evaluation rows as an aligned terminal table."""
    for line in format_table(rows):
        print(line)


def format_table(rows):
    """Return evaluation rows as aligned terminal-table lines."""
    lines = [
        format_row(header for header, _, _ in TABLE_COLUMNS),
        "-+-".join("-" * width for _, _, width in TABLE_COLUMNS),
    ]

    for row in rows:
        validation_problems = ", ".join(row["validation_problems"])
        confidence = "" if row["confidence"] is None else f"{row['confidence']:.2f}"
        lines.append(format_row((
            row["ticket_id"],
            row["label_category"],
            row["label_priority"],
            row["predicted_category"],
            row["predicted_priority"],
            confidence,
            validation_problems,
            row["error"],
            f"{row['seconds']:.2f}",
        )))

    return lines


def write_csv(rows, metrics, run_info, output_path):
    """Write evaluation rows to a CSV file."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = ["record_type"]
    fieldnames.extend(("provider", "model", "thinking", "thinking_sent"))
    fieldnames.extend(key for _, key, _ in TABLE_COLUMNS)
    fieldnames.extend((
        "category_accuracy",
        "priority_accuracy",
        "p1_found",
        "p1_labelled",
        "p1_predicted",
        "underrated_count",
        "overrated_count",
    ))
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow({"record_type": "summary", **run_info, **metrics})
        for row in rows:
            csv_row = {"record_type": "ticket", **run_info, **row}
            csv_row["validation_problems"] = ", ".join(row["validation_problems"])
            writer.writerow(csv_row)


def write_txt(rows, metrics, run_info, output_path):
    """Write evaluation rows as a formatted text table."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as text_file:
        text_file.write(
            "Classifying tickets using provider: "
            f"{run_info['provider']}, model: {run_info['model']}, "
            f"thinking: {run_info['thinking']}\n\n"
        )
        text_file.write(f"Category accuracy: {metrics['category_accuracy']:.2%}\n")
        text_file.write(f"Priority accuracy: {metrics['priority_accuracy']:.2%}\n")
        text_file.write(
            f"P1 precision true/predicted: {metrics['p1_found']}/{metrics['p1_predicted']}"
        )
        if not metrics["p1_predicted"]:
            text_file.write(" (not applicable; model predicted no P1 tickets)")
        text_file.write("\n")
        text_file.write(f"P1 recall true/labelled: {metrics['p1_found']}/{metrics['p1_labelled']}")
        if not metrics["p1_labelled"]:
            text_file.write(" (not applicable; no labelled P1 tickets)")
        text_file.write("\n")
        text_file.write(f"Underrated count: {metrics['underrated_count']}\n")
        text_file.write(f"Overrated count: {metrics['overrated_count']}\n\n")
        text_file.write("\n".join(format_table(rows)))
        text_file.write("\n")


def build_output_path(model_name, thinking, root, extension):
    """Build an evaluation output path with model, thinking mode, and timestamp."""
    safe_model = str(model_name).strip().replace("/", "-").replace("\\", "-").replace(" ", "_")
    safe_thinking = str(thinking).strip().replace("/", "-").replace("\\", "-").replace(" ", "_")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"eval_{safe_model}_{safe_thinking}_{timestamp}.{extension}"
    return Path(root) / "output" / filename

def category_accuracy(rows):
    """Calculate the accuracy of predicted categories against the true labels."""
    correct = 0
    for row in rows:
        if row["predicted_category"] == row["label_category"]:
            correct += 1
    total = len(rows)
    return correct / total if total > 0 else 0.0

def priority_accuracy(rows):
    """Calculate the accuracy of predicted priorities against the true labels."""
    correct = 0
    for row in rows:
        if row["predicted_priority"] == row["label_priority"]:
            correct += 1
    total = len(rows)
    return correct / total if total > 0 else 0.0

def p1_recall(rows):
    """Calculate the true positives and total P1s for priority 1 tickets."""
    true_positives = 0
    false_negatives = 0
    for row in rows:
        if row["label_priority"] == "P1":
            if row["predicted_priority"] == "P1":
                true_positives += 1
            else:
                false_negatives += 1
    total_actual_positives = true_positives + false_negatives
    return true_positives, total_actual_positives 


def p1_precision(rows):
    """Return true positives and the number of predictions classified as P1."""
    true_positives = 0
    predicted_positives = 0
    for row in rows:
        if row["predicted_priority"] == "P1":
            predicted_positives += 1
            if row["label_priority"] == "P1":
                true_positives += 1
    return true_positives, predicted_positives


def priority_rating_counts(rows):
    """Count predictions rated less or more severe than their labels."""
    underrated = 0
    overrated = 0
    for row in rows:
        label_rank = PRIORITY_RANK.get(row["label_priority"])
        predicted_rank = PRIORITY_RANK.get(row["predicted_priority"])
        if label_rank is None or predicted_rank is None:
            continue
        if predicted_rank > label_rank:
            underrated += 1
        elif predicted_rank < label_rank:
            overrated += 1
    return {"underrated": underrated, "overrated": overrated}

def run_one(ticket, label, provider):
    answer = None
    start_time = time.perf_counter()  # start timer
    try:
        print(f"Classifying ticket {ticket['id']} with provider {provider.__class__.__name__}...") 
        answer = classify_ticket(ticket, provider)

        #return a dict
        return {
            "ticket_id": ticket['id'],
            "label_category": label['category'],
            "label_priority": label['priority'],
            "predicted_category": answer.get('category'),
            "predicted_priority": answer.get('priority'),
            "confidence": answer.get('confidence'),
            "validation_problems": validate(answer),
            "error": "",
            "seconds": time.perf_counter() - start_time
        }
    except Exception as e:
        print(f"Error occurred while processing ticket {ticket['id']}: {e}")
        #On failure: return a dict of ticket id, label category and priority, 
        #predicted category and priority, confidence, validation_problems (from validate(answer)), 
        #but  predictions set to None and error holding the exception text.
        return {
            "ticket_id": ticket['id'],
            "label_category": label['category'],
            "label_priority": label['priority'],
            "predicted_category": None,
            "predicted_priority": None,
            "confidence": None,
            "validation_problems": validate(answer) if answer is not None else [],
            "error": str(e),
            "seconds": time.perf_counter() - start_time 

        }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--provider", choices=["anthropic", "openai", "gemini"], required=True, help="AI provider to use")
    parser.add_argument("--model", default=None)
    parser.add_argument("--thinking", choices=["on", "off"], default=None)
    parser.add_argument("--output", choices=["csv", "txt"], default=None, help="Write results to a CSV or text file")
    parser.add_argument("--delay", type=float, default=0.0, help="Delay in seconds between ticket classifications")
    
    args = parser.parse_args()

    #load tickets from tickets.json
    ROOT = Path(__file__).resolve().parent.parent
    tickets = load_tickets(ROOT / "data" / "tickets.json")
    
    #load labels from labels.json
    labels = load_labels(ROOT / "data" / "labels.json")
    print(f"Loaded labels for {len(labels)} tickets")

    #initialize provider
    if (args.provider == "anthropic"):
        if args.model:
            os.environ["ANTHROPIC_MODEL"] = args.model        # the value from args
        if args.thinking:
            os.environ["ANTHROPIC_THINKING"] = args.thinking     # the value from args
    elif (args.provider == "openai"):
        if args.model:
            os.environ["OPENAI_MODEL"] = args.model        # the value from args
    elif (args.provider == "gemini"):
        if args.model:
            os.environ["GEMINI_MODEL"] = args.model        # the value from args

    provider = get_provider(args.provider)
    
    rows = []

    sent = provider.thinking_sent() if args.provider == "anthropic" else None
    run_info = {
        "provider": args.provider,
        "model": provider.model,
        "thinking": getattr(provider, "thinking", "NA"),
        "thinking_sent": "NA" if args.provider != "anthropic" else ("omitted" if sent is None else str(sent)),
    }
    
    print(
        "Classifying tickets using provider: "
        f"{run_info['provider']}, model: {run_info['model']}, "
        f"thinking: {run_info['thinking']}, thinking_sent: {run_info['thinking_sent']}"
    )
    # classify tickets
    for ticket in tickets[:args.limit]: 
        rows.append(run_one(ticket, labels[ticket['id']], provider))
        time.sleep(args.delay)
    
    # Calculate summary metrics and priority-rating counts.
    p1_found, p1_labelled = p1_recall(rows)
    _, p1_predicted = p1_precision(rows)
    prio_counts = priority_rating_counts(rows)
    metrics = {
        "category_accuracy": category_accuracy(rows),
        "priority_accuracy": priority_accuracy(rows),
        "p1_found": p1_found,
        "p1_labelled": p1_labelled,
        "p1_predicted": p1_predicted,
        "underrated_count": prio_counts['underrated'],
        "overrated_count": prio_counts['overrated'],
    }
    
    print(f"Category accuracy: {metrics['category_accuracy']:.2%}")
    print(f"Priority accuracy: {metrics['priority_accuracy']:.2%}") 
    if p1_predicted > 0:
        print(f"P1 precision true/predicted: {p1_found}/{p1_predicted}")
    else:
        print("P1 precision true/predicted: 0/0 — model predicted no P1 tickets, so precision is not applicable.")
    if p1_labelled > 0:
        print(f"P1 recall true/labelled: {p1_found}/{p1_labelled}")
    else:
        print(f"P1 recall true/labelled: {p1_found}/{p1_labelled} — no P1 tickets labelled in this set, so recall is not applicable.")
    print(f"Underrated count: {metrics['underrated_count']}")
    print(f"Overrated count: {metrics['overrated_count']}")
    
    print_table(rows)

    if args.output in ("csv", "txt"):
        output_path = build_output_path(provider.model, run_info["thinking"], ROOT, args.output)
        if args.output == "csv":
            write_csv(rows, metrics, run_info, output_path)
        else:
            write_txt(rows, metrics, run_info, output_path)
        print(f"Results written to {output_path}")

if __name__ == "__main__":
    main()

PRIORITY_RANK = {
    "P1": 1,
    "P2": 2,
    "P3": 3,
    "P4": 4,
}

def category_accuracy(rows):
    """Calculate the accuracy of predicted categories against the true labels."""
    correct = 0
    for row in rows:
        if row["predicted_category"] == row["label_category"]:
            correct += 1
    total = len(rows)
    return correct / total if total > 0 else 0.0

def priority_accuracy(rows, field="predicted_priority"):
    """Calculate the accuracy of predicted priorities against the true labels."""
    correct = 0
    for row in rows:
        if row[field] == row["label_priority"]:
            correct += 1
    total = len(rows)
    return correct / total if total > 0 else 0.0

def p1_recall(rows, field="predicted_priority"):
    """Calculate the true positives and total P1s for priority 1 tickets."""
    true_positives = 0
    false_negatives = 0
    for row in rows:
        if row["label_priority"] == "P1":
            if row[field] == "P1":
                true_positives += 1
            else:
                false_negatives += 1
    total_actual_positives = true_positives + false_negatives
    return true_positives, total_actual_positives 


def p1_precision(rows, field="predicted_priority"):
    """Return true positives and the number of predictions classified as P1."""
    true_positives = 0
    predicted_positives = 0
    for row in rows:
        if row[field] == "P1":
            predicted_positives += 1
            if row["label_priority"] == "P1":
                true_positives += 1
    return true_positives, predicted_positives


def priority_rating_counts(rows, field="predicted_priority"):
    """Count predictions rated less or more severe than their labels."""
    underrated = 0
    overrated = 0
    for row in rows:
        label_rank = PRIORITY_RANK.get(row["label_priority"])
        predicted_rank = PRIORITY_RANK.get(row[field])
        if label_rank is None or predicted_rank is None:
            continue
        if predicted_rank > label_rank:
            underrated += 1
        elif predicted_rank < label_rank:
            overrated += 1
    return {"underrated": underrated, "overrated": overrated}

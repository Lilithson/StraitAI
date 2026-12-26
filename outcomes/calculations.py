from decimal import Decimal


def weighted_average(contributions):
    """Average available scores using their mapping weights, retaining zero scores."""
    total = Decimal(0)
    weight_sum = Decimal(0)
    for score, weight in contributions:
        weight = Decimal(weight)
        if not weight.is_finite() or weight < 0:
            raise ValueError("Weights must be finite and non-negative.")
        if score is None:
            continue
        score = Decimal(score)
        if not score.is_finite() or not 0 <= score <= 100:
            raise ValueError("Scores must be finite and between 0 and 100.")
        total += score * weight
        weight_sum += weight
    return total / weight_sum if weight_sum else None

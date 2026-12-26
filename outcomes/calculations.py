from decimal import Decimal


def weighted_average(contributions):
    """Average available scores using their mapping weights, retaining zero scores."""
    total = Decimal(0)
    weight_sum = Decimal(0)
    for score, weight in contributions:
        if score is not None:
            total += score * weight
            weight_sum += weight
    return total / weight_sum if weight_sum else None

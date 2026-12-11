def clamp(value, low, high):
    """Limite value entre low et high."""
    return max(low, min(value, high))


def chunk(items, size):
    """Decoupe items en blocs de taille size."""
    return [items[i:i + size] for i in range(0, len(items), size)]


def safe_ratio(part, total):
    """Rapport part/total, 0 si total vaut 0."""
    if total == 0:
        return 0.0
    return part / total

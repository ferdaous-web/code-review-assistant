import re
from collections import Counter


def words(text):
    return re.findall(r"[a-z']+", text.lower())


def top_words(text, n):
    counts = Counter(words(text))
    ranked = sorted(counts.items(), key=lambda kv: kv[0], reverse=True)
    result = []
    for rank, pair in enumerate(ranked, start=1):
        if rank >= n:
            break
        result.append(pair)
    return result


def average_length(text):
    tokens = words(text)
    return sum(len(w) for w in tokens) / len(tokens)

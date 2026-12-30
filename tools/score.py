"""Reference implementation for character error rate, independent of ASR engines."""

import unicodedata


def canonical(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def distance(reference, actual):
    previous = list(range(len(actual) + 1))
    for i, a in enumerate(reference, 1):
        row = [i]
        for j, b in enumerate(actual, 1):
            row.append(min(previous[j] + 1, row[-1] + 1, previous[j - 1] + (a != b)))
        previous = row
    return previous[-1]

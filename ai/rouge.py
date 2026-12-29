"""Dependency-free Unicode ROUGE protocol for the offline evaluator."""
from collections import Counter
import unicodedata

ROUGE_PROTOCOL = "unicode-rouge-v1"
ROUGE_UNICODE_VERSION = unicodedata.unidata_version
_APOSTROPHES = str.maketrans({c: "'" for c in "‘’ʻʼ`´"})


def rouge_tokens(text: str) -> list[str]:
    """NFC/casefold; letters, numbers and attached marks; internal apostrophes."""
    text = unicodedata.normalize("NFC", unicodedata.normalize("NFC", text).casefold())
    text = text.translate(_APOSTROPHES)
    result = []
    token = []
    for i, char in enumerate(text):
        kind = unicodedata.category(char)[0]
        if kind in "LN" or (kind == "M" and token):
            token.append(char)
        elif (char == "'" and token and i + 1 < len(text)
              and unicodedata.category(token[-1])[0] in "LM"
              and unicodedata.category(text[i + 1])[0] == "L"):
            token.append(char)
        elif token:
            result.append("".join(token))
            token = []
    if token:
        result.append("".join(token))
    return result


def _f1(overlap: int, predicted: int, reference: int) -> float:
    return 2 * overlap / (predicted + reference) if predicted and reference else 0.0


def _ngram_f1(prediction: list[str], reference: list[str], n: int) -> float:
    pred = Counter(tuple(prediction[i:i+n]) for i in range(len(prediction) - n + 1))
    ref = Counter(tuple(reference[i:i+n]) for i in range(len(reference) - n + 1))
    return _f1(sum((pred & ref).values()), sum(pred.values()), sum(ref.values()))


def _lcs_length(a: list[str], b: list[str]) -> int:
    # Sequence LCS, O(min(len(a), len(b))) memory, no set shortcut.
    if len(a) < len(b):
        a, b = b, a
    previous = [0] * (len(b) + 1)
    for x in a:
        current = [0]
        for j, y in enumerate(b, 1):
            current.append(previous[j-1] + 1 if x == y else max(previous[j], current[-1]))
        previous = current
    return previous[-1]


def compute_rouge(prediction: str, reference: str) -> dict[str, float]:
    """ROUGE-1/2 multiset and ROUGE-L sequence F1, with the same tokenizer."""
    pred = rouge_tokens(prediction)
    ref = rouge_tokens(reference)
    return {
        "rouge1": _ngram_f1(pred, ref, 1),
        "rouge2": _ngram_f1(pred, ref, 2),
        "rougeL": _f1(_lcs_length(pred, ref), len(pred), len(ref)),
    }

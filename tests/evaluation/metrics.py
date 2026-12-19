import math
import re
from statistics import mean


def rank_scores(order, relevant):
    positions = [i for i, key in enumerate(order, 1) if key in relevant]
    first = positions[0] if positions else None
    scores = {"mrr": 1 / first if first else 0}
    for k in (1, 3, 5):
        hits = [i for i in positions if i <= k]
        ideal = sum(1 / math.log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
        scores[f"precision@{k}"] = len(hits) / k
        scores[f"recall@{k}"] = len(hits) / len(relevant)
        scores[f"hit@{k}"] = int(bool(hits))
        scores[f"ndcg@{k}"] = sum(1 / math.log2(i + 1) for i in hits) / ideal
    return first, scores


def normalize(text):
    text = text.lower().replace(",", "").replace("\u20b9", "inr ")
    text = re.sub(r"\btwo\b", "2", text)
    text = re.sub(r"\bthree\b", "3", text)
    return " ".join(re.findall(r"\w+", text))


def fact_score(text, facts):
    answer = " " + normalize(text) + " "
    return mean(int(" " + normalize(f) + " " in answer) for f in facts)

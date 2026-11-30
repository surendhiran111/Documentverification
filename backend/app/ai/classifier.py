"""Automatic document classification for uploaded certificates."""

from typing import Dict, List, Tuple


CATEGORY_KEYWORDS: Dict[str, List[Tuple[str, float]]] = {
    "degree": [
        ("bachelor", 2.0), ("master", 2.0), ("doctor of philosophy", 2.5),
        ("b.tech", 2.2), ("b.e.", 1.8), ("m.tech", 2.2), ("b.sc", 2.0),
        ("m.sc", 2.0), ("mba", 2.0), ("degree", 1.8), ("conferred", 2.0),
        ("convocation", 2.2), ("senate", 1.5), ("chancellor", 1.5),
    ],
    "university": [
        ("university", 1.6), ("institute of technology", 1.6),
        ("registrar", 1.4), ("transcript", 1.8), ("cgpa", 1.5),
        ("semester", 1.3), ("autonomous", 1.2), ("provisional certificate", 2.0),
    ],
    "school": [
        ("secondary school", 2.5), ("high school", 2.4), ("senior secondary", 2.5),
        ("matriculation", 2.2), ("cbse", 2.5), ("icse", 2.5),
        ("board of secondary", 2.5), ("class xii", 2.2), ("class x", 2.0),
        ("marks statement", 1.8),
    ],
    "course": [
        ("course completion", 2.6), ("successfully completed the course", 2.5),
        ("online course", 2.2), ("bootcamp", 2.0), ("curriculum", 1.4),
        ("modules", 1.3), ("completion certificate", 2.2), ("certificate of completion", 2.2),
    ],
    "internship": [
        ("internship", 3.0), ("intern", 2.2), ("stipend", 1.6),
        ("industrial training", 2.2), ("summer training", 2.0),
        ("worked as an intern", 2.5), ("mentor", 1.3),
    ],
    "professional": [
        ("certified", 1.8), ("professional certification", 2.8),
        ("associate", 1.4), ("solutions architect", 2.2), ("credential id", 2.0),
        ("license", 1.8), ("accredited", 1.6), ("pmp", 2.0), ("cissp", 2.0),
        ("aws", 1.8), ("google cloud", 1.8), ("microsoft certified", 2.2),
    ],
}


def classify_certificate_text(text: str, filename: str = "") -> Tuple[str, float, Dict[str, float]]:
    """Classify a certificate into one of the supported document categories.

    Returns (document_type, confidence_0_to_1, raw_category_scores).
    """
    combined = f"{text} {filename}".lower()
    scores: Dict[str, float] = {}

    for category, keywords in CATEGORY_KEYWORDS.items():
        score = 0.0
        for kw, weight in keywords:
            if kw in combined:
                score += weight
        scores[category] = round(score, 3)

    best_cat = max(scores, key=lambda k: scores[k])
    best_score = scores[best_cat]
    total = sum(scores.values())

    if best_score <= 0.0:
        return "course", 0.35, scores

    confidence = min(0.98, round(0.45 + 0.53 * (best_score / max(total, best_score + 1.5)), 4))
    return best_cat, confidence, scores

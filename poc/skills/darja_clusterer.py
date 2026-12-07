"""Normalise la darja arabizi, détecte la catégorie et regroupe les doublons
par similarité de trigrammes (Phase 9)."""
import hashlib
import re
import difflib

from .base import BaseAgentSkill

ARABIZI = {"9": "q", "7": "h", "3": "a", "5": "kh", "2": "a", "8": "gh"}

KEYWORDS = {
    "voirie": ["tari9", "trik", "route", "tarik", "chemin", "trottoir", "asphalte", "7foura"],
    "ecole": ["madrasa", "ecole", "school", "lycee", "college"],
    "eclairage": ["dhaw", "lampadaire", "eclairage", "nour", "lumiere"],
    "dechets": ["zbel", "zbela", "nadhafa", "dechet", "poubelle", "ordure"],
}


def normalize(text: str) -> list[str]:
    t = text.lower()
    for key, value in ARABIZI.items():
        t = t.replace(key, value)
    return re.sub(r"[^a-z ]", " ", t).split()


def trigrams(tokens: list[str]) -> set[str]:
    s = " ".join(tokens)
    return {s[i : i + 3] for i in range(max(1, len(s) - 2))}


def similarity(a: str, b: str) -> float:
    ta, tb = trigrams(normalize(a)), trigrams(normalize(b))
    jaccard = len(ta & tb) / max(1, len(ta | tb))
    # Les variantes darja abrègent les mots (« n7ebbou » vs « n7eb ») : la
    # similarité de séquence complète rattrape ce que les trigrammes ratent.
    sequence = difflib.SequenceMatcher(None, " ".join(normalize(a)), " ".join(normalize(b))).ratio()
    return max(jaccard, sequence)


class DarjaProposalClustererSkill(BaseAgentSkill):
    name = "darja_clusterer"

    def run(self, text, municipality, known=(), threshold=0.5):
        tokens = normalize(text)
        category = "autre"
        joined = " ".join(tokens)
        for candidate, words in KEYWORDS.items():
            if any(" ".join(normalize(word)) in joined for word in words):
                category = candidate
                break

        best, best_score = None, 0.0
        for cluster_id, other in known:
            score = similarity(text, other)
            if score > best_score:
                best, best_score = cluster_id, score

        duplicate = best is not None and best_score >= threshold
        cluster_id = (
            best
            if duplicate
            else "CL-" + hashlib.sha1((municipality + " ".join(tokens)).encode()).hexdigest()[:8]
        )
        return {
            "category": category,
            "cluster_id": cluster_id,
            "is_duplicate": duplicate,
            "similarity": round(best_score, 2),
            "municipality": municipality,
            "text": text,
        }

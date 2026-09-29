"""Lightweight keyword retrieval over local Markdown guidance."""
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


def retrieve_knowledge(query: str, limit: int = 3) -> list[dict]:
    """Rank documents by simple query-word overlap."""
    terms = {w.lower().strip(".,?!:;") for w in query.split() if len(w) > 2}
    ranked = []
    for path in KNOWLEDGE_DIR.glob("*.md"):
        content = path.read_text(encoding="utf-8")
        tokens = [w.strip(".,?!:;#*-") for w in content.lower().split()]
        score = sum(any(term in token for token in tokens) for term in terms)
        if score:
            ranked.append({"source": path.name, "content": content, "match_score": score})
    return sorted(ranked, key=lambda x: x["match_score"], reverse=True)[:limit]

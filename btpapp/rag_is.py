import json
from typing import List, Dict
from pathlib import Path

class ISRetriever:
    def __init__(self, json_path: str):
        self.items = []
        p = Path(json_path)
        if p.exists():
            self.items = json.loads(p.read_text(encoding="utf-8"))

    def _score(self, query: str, text: str) -> int:
        q = query.lower().split()
        t = text.lower()
        return sum(1 for w in q if w in t)

    def search(self, query: str, k: int = 8) -> List[Dict]:
        scored = []
        for it in self.items:
            bloc = f"{it.get('code','')} {it.get('clause','')} {it.get('title','')} {it.get('text','')}"
            scored.append((self._score(query, bloc), it))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [x[1] for x in scored[:k] if x[0] > 0] or self.items[:min(k, len(self.items))]
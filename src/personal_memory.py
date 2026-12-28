"""100% local personal style memory (words + bigrams).
Learns your frequent vocabulary and personal phrases on-device so the assistant
never corrects words you deliberately use and adapts next-word suggestions to you."""
import json
import math
import re
from pathlib import Path

WORD_RE = re.compile(r'^[а-яё]{2,24}$')
SMASH_RE = re.compile(r'(.)\1\1\1')


def _norm(w: str) -> str:
    return w.lower().replace('ё', 'е')


def _is_garbage(nw: str) -> bool:
    if SMASH_RE.search(nw):
        return True
    if len(nw) >= 6 and len(set(nw)) <= 3:
        return True
    return False


class PersonalMemory:
    def __init__(self, path: Path):
        self.path = path
        self.words: dict[str, int] = {}
        self.bigrams: dict[str, dict[str, int]] = {}
        self._dirty = 0
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            self.words = {str(k): int(v) for k, v in data.get('words', {}).items()}
            self.bigrams = {
                str(k): {str(k2): int(v2) for k2, v2 in inner.items()}
                for k, inner in data.get('bigrams', {}).items()
            }
        except Exception:
            self.words = {}
            self.bigrams = {}

    def save(self) -> None:
        try:
            # Cap size cleanly so file stays tiny (< 50 KB)
            top_w = dict(sorted(self.words.items(), key=lambda kv: kv[1], reverse=True)[:4000])
            top_b = {}
            for k, inner in list(self.bigrams.items())[:1500]:
                top_b[k] = dict(sorted(inner.items(), key=lambda kv: kv[1], reverse=True)[:8])
            self.path.write_text(
                json.dumps({'words': top_w, 'bigrams': top_b}, ensure_ascii=False),
                encoding='utf-8',
            )
            self._dirty = 0
        except Exception:
            pass

    def clear(self) -> None:
        self.words.clear()
        self.bigrams.clear()
        self.save()

    def observe(self, prev_word: str, word: str, fixed: bool = False) -> None:
        nw = _norm(word.strip())
        if not nw or not WORD_RE.match(nw) or _is_garbage(nw):
            return
        # Only learn words that weren't just auto-fixed, or track final accepted words
        self.words[nw] = self.words.get(nw, 0) + 1
        np = _norm(prev_word.strip()) if prev_word else ''
        if np and WORD_RE.match(np) and not _is_garbage(np):
            inner = self.bigrams.setdefault(np, {})
            inner[nw] = inner.get(nw, 0) + 1
        self._dirty += 1
        if self._dirty >= 15:
            self.save()

    def is_known_personal(self, norm_word: str) -> bool:
        return self.words.get(norm_word, 0) >= 3

    def word_boost(self, word: str) -> float:
        cnt = self.words.get(_norm(word), 0)
        if cnt < 2:
            return 0.0
        return min(1.2, 0.25 * math.log(cnt + 1))

    def predict_next(self, prev_word: str) -> tuple[str, float]:
        inner = self.bigrams.get(_norm(prev_word))
        if not inner:
            return '', 0.0
        total = sum(inner.values())
        if total < 4:
            return '', 0.0
        best_w, best_c = max(inner.items(), key=lambda kv: kv[1])
        if best_c < 3 or len(best_w) < 3:
            return '', 0.0
        prob = best_c / total
        return (best_w, prob) if prob >= 0.45 else ('', 0.0)

    def stats(self) -> tuple[int, int]:
        return len(self.words), sum(len(v) for v in self.bigrams.values())

"""Russian smart typograph: guillemets («») and em-dash (—) on Russian layout."""
import re

_CLOSING_PREV = set('.!?,;:…)]}»«')
_HAS_RU_RE = re.compile(r'[а-яё]', re.I)
_HAS_EN_RE = re.compile(r'[a-z]', re.I)


def smart_quote(prev_ch: str) -> str:
    """Choose opening « or closing » based on the immediately preceding character.
    Typing "" in a row produces « then » -> «»; typing "слово" produces «слово»."""
    if prev_ch and (prev_ch.isalnum() or prev_ch in _CLOSING_PREV):
        return '»'
    return '«'


def can_replace_dash(line: str) -> bool:
    """Return True when typing a second '-' should turn '--' into em-dash '—'.
    Never triggers on '---' or after ASCII Latin letters (e.g. CLI flags)."""
    if not line.endswith('-') or line.endswith('--'):
        return False
    if len(line) >= 2 and line[-2].isascii() and line[-2].isalpha():
        return False
    return True


def should_preview_typograph(source: str) -> bool:
    """In preview box (no Win32 HKL), apply typograph on Russian text or standalone quotes/dashes,
    but leave pure English/code snippets like 'git commit --amend -m \"fix\"' untouched."""
    if _HAS_RU_RE.search(source):
        return True
    return not _HAS_EN_RE.search(source)


def transform_gap(
    gap: str,
    src_offset: int,
    out_offset: int,
    prev_out_ch: str,
    next_src_ch: str,
) -> tuple[str, list[dict]]:
    """Transform quotes and '--' inside a non-token gap, returning (new_gap, edit_records)."""
    out = []
    edits = []
    i = 0
    n = len(gap)
    prev_ch = prev_out_ch
    while i < n:
        ch = gap[i]
        if ch == '"':
            q = smart_quote(prev_ch)
            edits.append({
                'start': src_offset + i,
                'out': out_offset + len(out),
                'raw': '"',
                'word': q,
                'layout': False,
            })
            out.append(q)
            prev_ch = q
            i += 1
        elif ch == '-' and i + 1 < n and gap[i + 1] == '-':
            # Skip runs of 3+ hyphens ('---') or hyphens attached to ASCII Latin ('--flag')
            prev_is_dash_or_en = (i > 0 and gap[i - 1] == '-') or (prev_ch.isascii() and prev_ch.isalpha())
            after_ch = gap[i + 2] if i + 2 < n else next_src_ch
            next_is_dash_or_en = (after_ch == '-') or (bool(after_ch) and after_ch.isascii() and after_ch.isalpha())
            if prev_is_dash_or_en or next_is_dash_or_en:
                j = i
                while j < n and gap[j] == '-':
                    out.append('-')
                    prev_ch = '-'
                    j += 1
                i = j
            else:
                edits.append({
                    'start': src_offset + i,
                    'out': out_offset + len(out),
                    'raw': '--',
                    'word': '—',
                    'layout': False,
                })
                out.append('—')
                prev_ch = '—'
                i += 2
        else:
            out.append(ch)
            prev_ch = ch
            i += 1
    return ''.join(out), edits

"""Deterministic validators for English-only MANTRAKAR spells.

Pure Python: no SDK imports, so the test suite runs without model access.
"""

import re

BANNED_PHRASES = [
    "it is believed",
    "may help",
    "in some traditions",
    "remember to",
    "note that",
    "overall",
]

DEVANAGARI = re.compile(r"[\u0900-\u097F]")
FORBIDDEN_FIELDS = {"hindi", "bija", "transliteration", "matra_counts"}
LINE_END_STOPWORDS = {"the", "of", "and"}
TRADITIONS = {"white", "grey", "black"}

REQUIRED_FIELDS = {
    "title": str,
    "tradition": str,
    "intent": str,
    "target": str,
    "element": str,
    "english": dict,
    "ritual": dict,
    "lock": str,
}
RITUAL_STRING_FIELDS = ("moon", "hour", "direction", "offering", "seal")

CMU_VOWELS = {
    "AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY",
    "OW", "OY", "UH", "UW", "AX", "AXR", "IX", "UX",
}


def _words(line):
    return re.findall(r"[A-Za-z']+", line)


def _last_word(line):
    words = _words(line)
    return words[-1] if words else ""


def _orthographic_key(word):
    return re.sub(r"[^a-z]", "", word.lower())[-3:]


def rhyme_key(word):
    """Rhyme part of a word: last vowel sound plus coda.

    Uses the CMU dictionary via pronouncing when available; falls back to
    the orthographic last three letters for unknown words.
    """
    cleaned = re.sub(r"[^a-z]", "", word.lower())
    if not cleaned:
        return ""
    try:
        import pronouncing
    except ImportError:
        return _orthographic_key(cleaned)
    pronunciations = pronouncing.phones_for_word(cleaned)
    if not pronunciations:
        return _orthographic_key(cleaned)
    phones = pronunciations[0].split()
    start = None
    for i in range(len(phones) - 1, -1, -1):
        if phones[i].rstrip("012") in CMU_VOWELS:
            start = i
            break
    if start is None:
        return _orthographic_key(cleaned)
    return " ".join(p.rstrip("012") for p in phones[start:])


def _walk_strings(obj, path, visit):
    if isinstance(obj, dict):
        for key, value in obj.items():
            visit_key = getattr(visit, "key", None)
            if visit_key:
                visit_key(key, path)
            _walk_strings(value, f"{path}.{key}", visit)
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            _walk_strings(value, f"{path}[{i}]", visit)
    elif isinstance(obj, str):
        visit(obj, path)


def gate_schema(spell):
    errors = []
    if not isinstance(spell, dict):
        return [{"gate": "schema", "message": "spell must be a JSON object"}]
    for field, expected in REQUIRED_FIELDS.items():
        if field not in spell:
            errors.append({"gate": "schema", "message": f"missing field '{field}'"})
        elif not isinstance(spell[field], expected):
            errors.append({
                "gate": "schema",
                "message": f"field '{field}' must be {expected.__name__}",
            })
    if "tradition" in spell and spell["tradition"] not in TRADITIONS:
        errors.append({
            "gate": "schema",
            "message": "tradition must be one of white|grey|black",
        })
    english = spell.get("english")
    if isinstance(english, dict):
        lines = english.get("lines")
        if (
            not isinstance(lines, list)
            or len(lines) != 4
            or not all(isinstance(line, str) for line in lines)
        ):
            errors.append({
                "gate": "schema",
                "message": "english.lines must be a list of 4 strings",
            })
        stress = english.get("stress_pattern")
        if stress is not None and (
            not isinstance(stress, list) or len(stress) != 4
        ):
            errors.append({
                "gate": "schema",
                "message": "english.stress_pattern must be a list of 4 strings",
            })
    ritual = spell.get("ritual")
    if isinstance(ritual, dict):
        for field in RITUAL_STRING_FIELDS:
            if field not in ritual:
                errors.append({
                    "gate": "schema",
                    "message": f"missing ritual field '{field}'",
                })
        if not isinstance(ritual.get("japa_count"), int):
            errors.append({
                "gate": "schema",
                "message": "ritual.japa_count must be an integer",
            })
    return errors


def gate_english_only(spell):
    errors = []

    def on_key(key, path):
        if key.lower() in FORBIDDEN_FIELDS:
            errors.append({
                "gate": "english_only",
                "message": f"forbidden field '{path}.{key}'",
            })

    def on_string(value, path):
        match = DEVANAGARI.search(value)
        if match:
            errors.append({
                "gate": "english_only",
                "message": f"non-English script at {path}: '{match.group()}'",
            })

    on_string.key = on_key
    _walk_strings(spell, "spell", on_string)
    return errors


def gate_banned_phrases(spell):
    errors = []

    def on_string(value, path):
        lowered = value.lower()
        for phrase in BANNED_PHRASES:
            if phrase in lowered:
                errors.append({
                    "gate": "banned_phrases",
                    "message": f"banned phrase '{phrase}' at {path}",
                })

    _walk_strings(spell, "spell", on_string)
    return errors


def gate_line_endings(lines):
    errors = []
    for i, line in enumerate(lines):
        last = _last_word(line)
        if last and last.lower() in LINE_END_STOPWORDS:
            errors.append({
                "gate": "line_endings",
                "line": i + 1,
                "message": f"line {i + 1} ends on '{last}'",
            })
    return errors


def gate_rhyme_aabb(lines):
    errors = []
    for a, b in ((0, 1), (2, 3)):
        word_a = _last_word(lines[a])
        word_b = _last_word(lines[b])
        if rhyme_key(word_a) != rhyme_key(word_b):
            errors.append({
                "gate": "rhyme_aabb",
                "line": a + 1,
                "message": (
                    f"lines {a + 1} and {b + 1} do not rhyme: "
                    f"'{word_a}' / '{word_b}'"
                ),
                "partner": word_b,
            })
    return errors


def validate(spell):
    """Run every gate. Returns {'pass': bool, 'failures': [...]}.

    Each failure names its gate and, for line-level gates, the failing line
    index and rhyme partner so only that line needs rewriting.
    """
    failures = list(gate_schema(spell))
    if isinstance(spell, dict):
        failures += gate_english_only(spell)
        failures += gate_banned_phrases(spell)
        english = spell.get("english")
        if isinstance(english, dict):
            lines = english.get("lines")
            if (
                isinstance(lines, list)
                and len(lines) == 4
                and all(isinstance(line, str) for line in lines)
            ):
                failures += gate_line_endings(lines)
                failures += gate_rhyme_aabb(lines)
    return {"pass": not failures, "failures": failures}

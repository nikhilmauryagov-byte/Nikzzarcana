import copy

import pytest

from validator import validate


def make_spell():
    return {
        "title": "Binding of the Rival's Speech",
        "tradition": "black",
        "intent": "silence a rival's speech",
        "target": "the rival",
        "element": "air",
        "english": {
            "lines": [
                "Hush, speech — speak nevermore,",
                "Your tongue stays stilled, locked in its store",
                "Keep shut your tongue — open no door",
                "Your speech confounded to the core",
            ],
            "stress_pattern": ["x / x / x / x /"] * 4,
        },
        "ritual": {
            "moon": "new moon",
            "hour": "Saturn's hour",
            "direction": "south",
            "offering": "mustard oil and black sesame",
            "japa_count": 21,
            "seal": "silence bound",
        },
        "lock": "Let this binding of speech stand firm.",
    }


def failures_for(spell, gate):
    return [f for f in validate(spell)["failures"] if f["gate"] == gate]


def test_valid_spell_passes():
    assert validate(make_spell()) == {"pass": True, "failures": []}


def test_banned_phrase_rejected():
    spell = make_spell()
    spell["lock"] = "This may help your rival."
    assert failures_for(spell, "banned_phrases")


def test_devanagari_rejected():
    spell = make_spell()
    spell["english"]["lines"][0] = "हूँ वानी मा बोल"
    assert failures_for(spell, "english_only")


def test_forbidden_field_rejected():
    spell = make_spell()
    spell["bija"] = "hum phat"
    assert failures_for(spell, "english_only")


@pytest.mark.parametrize("stopword", ["the", "of", "and"])
def test_line_ending_stopword_rejected(stopword):
    spell = make_spell()
    spell["english"]["lines"][2] = f"Keep shut your tongue, open the {stopword}"
    assert failures_for(spell, "line_endings")


def test_rhyme_break_first_pair_rejected():
    spell = make_spell()
    spell["english"]["lines"][1] = "Your tongue stays stilled and standing tall"
    failures = failures_for(spell, "rhyme_aabb")
    assert failures and failures[0]["line"] == 1
    assert failures[0]["partner"] == "tall"


def test_rhyme_break_second_pair_rejected():
    spell = make_spell()
    spell["english"]["lines"][3] = "Your speech confounded, lost in stone"
    failures = failures_for(spell, "rhyme_aabb")
    assert failures and failures[0]["line"] == 3


def test_missing_field_rejected():
    spell = make_spell()
    del spell["title"]
    assert failures_for(spell, "schema")


def test_bad_tradition_rejected():
    spell = make_spell()
    spell["tradition"] = "pink"
    assert failures_for(spell, "schema")


def test_wrong_line_count_rejected():
    spell = make_spell()
    spell["english"]["lines"] = spell["english"]["lines"][:3]
    assert failures_for(spell, "schema")


def test_japa_count_must_be_integer():
    spell = make_spell()
    spell["ritual"]["japa_count"] = "21 times"
    assert failures_for(spell, "schema")


def test_missing_ritual_field_rejected():
    spell = make_spell()
    del spell["ritual"]["moon"]
    assert failures_for(spell, "schema")


def test_non_object_spell_rejected():
    result = validate(["not", "an", "object"])
    assert not result["pass"]
    assert result["failures"][0]["gate"] == "schema"


def test_impossible_intent_still_passes_structure():
    spell = make_spell()
    spell["intent"] = "make a song unhearable"
    assert validate(spell)["pass"]


def test_punctuation_allowed():
    spell = make_spell()
    spell["english"]["lines"][0] = "Hush, speech — speak nevermore!"
    assert validate(spell)["pass"]


def test_multiple_failures_reported_together():
    spell = make_spell()
    spell["lock"] = "It is believed this may help."
    spell["english"]["lines"][1] = "Your tongue stays stilled and standing tall"
    result = validate(spell)
    gates = {f["gate"] for f in result["failures"]}
    assert {"banned_phrases", "rhyme_aabb"} <= gates


def test_rhyme_partner_word_included_for_repair():
    spell = make_spell()
    spell["english"]["lines"][3] = "Your speech confounded, lost in stone"
    failure = failures_for(spell, "rhyme_aabb")[0]
    assert failure["partner"] == "stone"
    assert failure["line"] == 3


def test_original_spell_has_no_hindi_fields():
    spell = make_spell()
    for forbidden in ("hindi", "bija", "transliteration", "matra_counts"):
        assert forbidden not in spell


def test_validation_does_not_mutate_spell():
    spell = make_spell()
    snapshot = copy.deepcopy(spell)
    validate(spell)
    assert spell == snapshot

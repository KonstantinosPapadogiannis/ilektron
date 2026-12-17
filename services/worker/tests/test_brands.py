from __future__ import annotations

from pathlib import Path

import pytest

from ilektron_worker.brands import (
    BrandRule,
    BrandsError,
    load_brand_rules,
    resolve_brand,
)

REPO_FILE = Path(__file__).resolve().parents[3] / "config" / "brands.yaml"


def test_the_repo_file_merges_the_known_brand_aliases() -> None:
    rules = load_brand_rules(REPO_FILE)
    protergia = next(r for r in rules if r.slug == "protergia")
    names = {m.name_raw for m in protergia.match}
    assert names == {"Protergia", "Protergia Roaming", "Chargespot"}

    joltie = next(r for r in rules if r.slug == "joltie")
    assert {m.name_raw for m in joltie.match} == {"Joltie", "Joltie Greece"}

    dalast = next(r for r in rules if r.slug == "dalast")
    assert {m.name_raw for m in dalast.match} == {"DALAST", "DALAST Α.Ε."}  # noqa: RUF001


def test_the_repo_file_marks_individuals_per_decision_n6() -> None:
    rules = load_brand_rules(REPO_FILE)
    individuals = [r for r in rules if r.individual]
    assert len(individuals) >= 2
    assert all(r.display_name == "Ανεξάρτητος φορέας λειτουργίας" for r in individuals)


def test_an_empty_file_has_no_rules(tmp_path: Path) -> None:
    path = tmp_path / "brands.yaml"
    path.write_text("", encoding="utf-8")
    assert load_brand_rules(path) == ()


@pytest.mark.parametrize(
    "body",
    [
        "brands:\n  - display_name: X\n    match: [{party_id: AAA, name_raw: X}]\n",
        "brands:\n  - slug: x\n    match: [{party_id: AAA, name_raw: X}]\n",
        "brands:\n  - slug: x\n    display_name: X\n",
        "brands:\n  - slug: x\n    display_name: X\n    match: [{name_raw: X}]\n",
        (
            "brands:\n"
            "  - slug: x\n    display_name: X\n    match: [{party_id: AAA, name_raw: X}]\n"
            "  - slug: x\n    display_name: Y\n    match: [{party_id: BBB, name_raw: Y}]\n"
        ),
    ],
    ids=[
        "no slug",
        "no match",
        "no display_name and no unnamed",
        "match missing name_raw",
        "repeated slug",
    ],
)
def test_bad_entries_are_refused(tmp_path: Path, body: str) -> None:
    path = tmp_path / "brands.yaml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(BrandsError):
        load_brand_rules(path)


def test_unnamed_entries_allow_a_null_display_name(tmp_path: Path) -> None:
    path = tmp_path / "brands.yaml"
    path.write_text(
        "brands:\n  - slug: x\n    display_name: null\n    unnamed: true\n"
        "    match: [{party_id: AAA, name_raw: null}]\n",
        encoding="utf-8",
    )
    rules = load_brand_rules(path)
    assert rules[0].display_name is None
    assert rules[0].unnamed is True


# --- resolve_brand ----------------------------------------------------------------------

_RULES = (
    BrandRule(
        slug="protergia",
        display_name="Protergia",
        match=(
            BrandRule.Match(party_id="WAV", name_raw="Protergia", suboperator_name=None),
            BrandRule.Match(party_id="WAV", name_raw="Chargespot", suboperator_name=None),
        ),
    ),
    BrandRule(
        slug="nrg",
        display_name="nrg",
        match=(
            BrandRule.Match(party_id="NRG", name_raw="ERMIS A.E.M.E.E.", suboperator_name="nrg"),
        ),
    ),
    BrandRule(
        slug="ermis",
        display_name="ERMIS",
        match=(
            BrandRule.Match(party_id="NRG", name_raw="ERMIS A.E.M.E.E.", suboperator_name=None),
        ),
    ),
    BrandRule(
        slug="individual",
        display_name="Ανεξάρτητος φορέας λειτουργίας",
        individual=True,
        match=(
            BrandRule.Match(party_id="WOR", name_raw="Νίκος Καλλίγερος", suboperator_name=None),
        ),
    ),
)


def test_resolve_merges_aliases_under_one_party_id() -> None:
    assert (
        resolve_brand(_RULES, party_id="WAV", name_raw="Protergia", suboperator_name=None).slug
        == "protergia"
    )
    assert (
        resolve_brand(_RULES, party_id="WAV", name_raw="Chargespot", suboperator_name=None).slug
        == "protergia"
    )


def test_resolve_prefers_a_rule_naming_the_exact_suboperator() -> None:
    rule = resolve_brand(
        _RULES, party_id="NRG", name_raw="ERMIS A.E.M.E.E.", suboperator_name="nrg"
    )
    assert rule is not None and rule.slug == "nrg"


def test_resolve_falls_back_to_the_no_suboperator_rule() -> None:
    rule = resolve_brand(_RULES, party_id="NRG", name_raw="ERMIS A.E.M.E.E.", suboperator_name=None)
    assert rule is not None and rule.slug == "ermis"

    # A suboperator name the file doesn't know about falls back the same way.
    rule = resolve_brand(
        _RULES, party_id="NRG", name_raw="ERMIS A.E.M.E.E.", suboperator_name="unknown"
    )
    assert rule is not None and rule.slug == "ermis"


def test_resolve_returns_none_for_an_unmapped_operator() -> None:
    assert (
        resolve_brand(_RULES, party_id="ZZZ", name_raw="Nobody Yet", suboperator_name=None) is None
    )


def test_resolve_is_exact_on_name_raw_not_just_party_id() -> None:
    # WAV/"Watt&Volt Roaming" is a real operator but not in this rule set; party_id
    # alone must never be enough to match.
    assert (
        resolve_brand(_RULES, party_id="WAV", name_raw="Watt&Volt Roaming", suboperator_name=None)
        is None
    )

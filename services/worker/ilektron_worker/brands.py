"""``config/brands.yaml``: operator/suboperator -> brand the driver sees (Φ1-T6, N6).

A location's ``brand_id`` is resolved here, by hand-maintained rule, never guessed
from ``operator``/``owner_name`` at read time (ADR 0012). An operator the file does not
mention keeps ``brand_id = NULL``; the API already treats that as "no brand" rather
than falling back to the raw operator name. A rule marked ``unnamed: true`` documents
an operator the feed itself names with no ``operator.name`` (plan §1.1): it resolves
like any other rule, but the caller never stores it as a ``brands`` row or a
``brand_id`` -- there is no name to brand.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULT_PATH = Path("config/brands.yaml")


class BrandsError(ValueError):
    """The file is missing a field, repeats a slug, or a match entry is incomplete."""


@dataclass(frozen=True)
class BrandRule:
    @dataclass(frozen=True)
    class Match:
        party_id: str
        name_raw: str | None
        suboperator_name: str | None = None

    slug: str
    display_name: str | None
    match: tuple[Match, ...] = field(default_factory=tuple)
    individual: bool = False
    unnamed: bool = False
    source: str | None = None


def _match(entry: Any, *, slug: str, path: Path) -> BrandRule.Match:
    if not isinstance(entry, dict) or "party_id" not in entry or "name_raw" not in entry:
        raise BrandsError(f"{path}: brand {slug!r} has a match entry without party_id/name_raw")
    return BrandRule.Match(
        party_id=str(entry["party_id"]),
        name_raw=entry["name_raw"] if entry["name_raw"] is None else str(entry["name_raw"]),
        suboperator_name=(
            None if entry.get("suboperator_name") is None else str(entry["suboperator_name"])
        ),
    )


def load_brand_rules(path: Path = DEFAULT_PATH) -> tuple[BrandRule, ...]:
    doc: Any = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = doc.get("brands") or []
    rules: list[BrandRule] = []
    slugs: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("slug"):
            raise BrandsError(f"{path}: every brand needs a slug")
        slug = str(entry["slug"])
        unnamed = bool(entry.get("unnamed", False))
        if entry.get("display_name") is None and not unnamed:
            raise BrandsError(f"{path}: brand {slug!r} needs a display_name (or unnamed: true)")
        raw_matches = entry.get("match") or []
        if not raw_matches:
            raise BrandsError(f"{path}: brand {slug!r} has no match rules")
        rules.append(
            BrandRule(
                slug=slug,
                display_name=entry.get("display_name"),
                match=tuple(_match(m, slug=slug, path=path) for m in raw_matches),
                individual=bool(entry.get("individual", False)),
                unnamed=unnamed,
                source=entry.get("source"),
            )
        )
        slugs.append(slug)
    if len(slugs) != len(set(slugs)):
        raise BrandsError(f"{path}: a brand slug repeats")
    return tuple(rules)


def resolve_brand(
    rules: tuple[BrandRule, ...],
    *,
    party_id: str,
    name_raw: str | None,
    suboperator_name: str | None,
) -> BrandRule | None:
    """The first rule whose ``(party_id, name_raw)`` matches, preferring a match entry
    that names this exact ``suboperator_name`` over one that matches any suboperator."""
    fallback: BrandRule | None = None
    for rule in rules:
        for m in rule.match:
            if m.party_id != party_id or m.name_raw != name_raw:
                continue
            if m.suboperator_name == suboperator_name:
                return rule
            if m.suboperator_name is None and fallback is None:
                fallback = rule
    return fallback

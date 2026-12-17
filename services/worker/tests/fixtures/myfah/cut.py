"""Cut the contract fixtures out of a real MYFAH download.

Usage (from the repo root, after downloading both files into data/myfah/):

    uv run python services/worker/tests/fixtures/myfah/cut.py data/myfah

Each location below is kept because it carries a case the parser must handle; the
reason sits next to its id. The output keeps the source's UTF-8 BOM on purpose.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent

# id -> why it is in the fixture
LOCATIONS: dict[str, str] = {
    "GR-PPC-Scs32622-L": "plain AC site; UNKNOWN and OUTOFORDER statuses; VAT '6'",
    "GR-PPC-Scs32679-L": "DEFAULT tariff type (outside OCPI) and components without VAT",
    "GR-PPC-Scs32660-L": "island VAT '4' (Chalki)",
    "GR-HEC-SR140": "VAT written as '6.0'",
    "GR-ZAP-S1": "24% VAT on ENERGY; three tariffs on one connector",
    "GR-EMU-S3267215084545057262019699-L": "FLAT step_size 0; no owner; publish=false",
    "GR-EVR-S6": "tariffs with two elements",
    "GR-PPC-Scs32640-L": "DEI Blue connectors with two tariffs (decision N3)",
    "GR-FRZ-S157889": "no operator",
    "GR-EVZ-Sveefil-62200316": "connector without max_electric_power",
    "GR-NRG-S5": "suboperator nrg; operator logo; fractional timestamps; missing step_size",
    "GR-NRG-S27": "connectors without any tariff",
    "GR-PPC-Scs32624-L": "publish=false; regular_hours; EVSE uid repeated at another location",
    "GR-PPC-Scs42741-L": "the other location that repeats an EVSE uid of GR-PPC-Scs32624-L",
    "GR-PPC-Scs32649-L": "CHADEMO and CCS connectors",
    "GR-PPC-Scs32667-L": "RESERVED status in the dynamic file",
    "GR-PPC-Scs43238-L": "present in the static file only",
    "GR-PPC-Scs43245-L": "present in the dynamic file only",
}


def cut(src: Path, kind: str) -> dict[str, object]:
    raw = json.loads((src / f"GR.IDRO.{kind}.data.latest.json").read_text(encoding="utf-8-sig"))
    keep = [loc for loc in raw["Locations"] if loc["id"] in LOCATIONS]
    return {"Locations": keep, "status": raw["status"], "statusDesc": raw["statusDesc"]}


def main(src: Path) -> None:
    for kind in ("static", "dynamic"):
        doc = cut(src, kind)
        text = json.dumps(doc, ensure_ascii=False, indent=1)
        (HERE / f"{kind}.json").write_text(text + "\n", encoding="utf-8-sig")
        print(f"{kind}: {len(doc['Locations'])} locations")  # type: ignore[arg-type]


if __name__ == "__main__":
    main(Path(sys.argv[1]))

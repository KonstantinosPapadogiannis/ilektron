from __future__ import annotations

from decimal import Decimal

import pytest

from ilektron_api.stations.router import _parse_bbox
from ilektron_api.stations.schemas import GeoFeature, GeoFeatureCollection, GeoPoint, GeoProperties
from ilektron_common.problem import ProblemError


def test_parse_bbox_reads_the_four_numbers() -> None:
    assert _parse_bbox("23.5,37.7,24.1,38.1") == (23.5, 37.7, 24.1, 38.1)


@pytest.mark.parametrize(
    "bbox",
    [
        "23.5,37.7,24.1",  # missing a number
        "23.5,37.7,24.1,38.1,1",  # one too many
        "a,37.7,24.1,38.1",  # not a number
        "24.1,37.7,23.5,38.1",  # min_lon >= max_lon
        "23.5,38.1,24.1,37.7",  # min_lat >= max_lat
    ],
)
def test_parse_bbox_rejects_malformed_input(bbox: str) -> None:
    with pytest.raises(ProblemError) as exc_info:
        _parse_bbox(bbox)
    assert exc_info.value.problem.code == "invalid_bbox"
    assert exc_info.value.problem.status == 400


def test_geo_feature_collection_serializes_as_geojson() -> None:
    fc = GeoFeatureCollection(
        features=[
            GeoFeature(
                geometry=GeoPoint(coordinates=(23.73, 37.98)),
                properties=GeoProperties(id="GR-PPC-Scs43238-L", name="Σταθμός", brand="DEI Blue"),
            )
        ]
    )
    dumped = fc.model_dump()
    assert dumped["type"] == "FeatureCollection"
    feature = dumped["features"][0]
    assert feature["type"] == "Feature"
    assert feature["geometry"] == {
        "type": "Point",
        "coordinates": (Decimal("23.73"), Decimal("37.98")),
    }
    assert feature["properties"] == {
        "id": "GR-PPC-Scs43238-L",
        "name": "Σταθμός",
        "brand": "DEI Blue",
    }
    # No evse/connector payload at all -- that is the whole point of this endpoint.
    assert "evses" not in feature["properties"]

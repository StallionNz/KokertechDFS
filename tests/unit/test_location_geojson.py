import json
import pathlib

from dfs.modules.extraction.location import (
    CellTower,
    LocationArtifacts,
    LocationSnapshot,
    WifiAccessPoint,
    export_location_geojson,
    format_location_geojson,
)


def test_format_location_geojson_snapshot() -> None:
    snap = LocationSnapshot(
        provider="gps", latitude=-36.8485, longitude=174.7633, raw="lat=-36.8485"
    )
    res = format_location_geojson(snap)
    assert res["type"] == "FeatureCollection"
    assert len(res["features"]) == 1
    f = res["features"][0]
    assert f["geometry"]["type"] == "Point"
    assert f["geometry"]["coordinates"] == [174.7633, -36.8485]
    assert f["properties"]["provider"] == "gps"


def test_format_location_geojson_artifacts() -> None:
    snap = LocationSnapshot(provider="fused", latitude=37.7749, longitude=-122.4194, raw="...")
    wifi = [
        WifiAccessPoint(
            ssid="TestNet", bssid="aa:bb:cc:dd:ee:ff", level=-60, frequency=2412, raw=""
        )
    ]
    cell = [CellTower(kind="lte", mcc=310, mnc=260)]
    artifacts = LocationArtifacts(
        snapshot=snap,
        wifi=wifi,
        cell=cell,
        location_raw="",
        wifi_raw="",
        telephony_raw="",
    )
    res = format_location_geojson(artifacts)
    assert res["type"] == "FeatureCollection"
    assert len(res["features"]) == 1
    assert res["features"][0]["properties"]["wifi_count"] == 1


def test_export_location_geojson(tmp_path: pathlib.Path) -> None:
    items = [
        {"lat": 40.7128, "lon": -74.0060, "name": "Point A", "accuracy": 5.0},
        {"latitude": 34.0522, "longitude": -118.2437, "name": "Point B"},
    ]
    out_file = tmp_path / "track.geojson"
    export_location_geojson(items, out_file)
    assert out_file.exists()
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 2
    assert data["features"][0]["properties"]["name"] == "Point A"

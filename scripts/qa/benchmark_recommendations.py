"""Benchmark API /api/v1/recommendations/contextual qua 6 kịch bản ngữ cảnh giả lập."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import REPORTS_DIR, ensure_repo_paths

ensure_repo_paths()

from fastapi.testclient import TestClient
from server.app.main import app


SCENARIOS: List[Dict[str, Any]] = [
    {
        "id": "KB-01",
        "name": "Mưa lạnh buổi tối",
        "endpoint": "/api/v1/recommendations/contextual",
        "params": {
            "lat": 21.0062,
            "lon": 105.9341,
            "temp": 16.0,
            "weather_code": "rainy",
            "humidity": 88.0,
            "precipitation": 8.5,
            "condition": "Rain",
            "seed": 42,
        },
    },
    {
        "id": "KB-02",
        "name": "Trưa nắng gắt",
        "endpoint": "/api/v1/recommendations/contextual",
        "params": {
            "lat": 21.0062,
            "lon": 105.9341,
            "temp": 36.5,
            "weather_code": "hot",
            "humidity": 52.0,
            "precipitation": 0.0,
            "condition": "Clear",
            "seed": 42,
        },
    },
    {
        "id": "KB-03",
        "name": "Sáng sớm mát mẻ",
        "endpoint": "/api/v1/recommendations/contextual",
        "params": {
            "lat": 21.0062,
            "lon": 105.9341,
            "temp": 22.0,
            "weather_code": "mild",
            "humidity": 70.0,
            "precipitation": 0.0,
            "condition": "Clouds",
            "seed": 42,
        },
    },
    {
        "id": "KB-04",
        "name": "Khu vực Ocean Park 1 (trời lạnh khô)",
        "endpoint": "/api/v1/recommendations/contextual",
        "params": {
            "lat": 20.9955,
            "lon": 105.9430,
            "temp": 14.5,
            "weather_code": "cold",
            "humidity": 60.0,
            "precipitation": 0.0,
            "condition": "Clear",
            "seed": 42,
        },
    },
    {
        "id": "KB-05",
        "name": "Tìm quán bán kính gần (< 500m)",
        "endpoint": "/api/v1/restaurants/nearby",
        "params": {
            "lat": 21.0062,
            "lon": 105.9341,
            "radius": 0.5,
            "auto_expand": True,
        },
    },
    {
        "id": "KB-06",
        "name": "Thời tiết nồm ẩm (độ ẩm > 90%)",
        "endpoint": "/api/v1/recommendations/contextual",
        "params": {
            "lat": 21.0062,
            "lon": 105.9341,
            "temp": 24.0,
            "weather_code": "mild",
            "humidity": 92.0,
            "precipitation": 1.2,
            "condition": "Mist",
            "seed": 42,
        },
    },
]


def run_benchmark() -> List[Dict[str, Any]]:
    client = TestClient(app)
    # Warm-up 1 request to avoid cold-start skewing DB pool
    client.get("/api/v1/recommendations/contextual", params={"lat": 21.0062, "lon": 105.9341})

    results: List[Dict[str, Any]] = []
    for sc in SCENARIOS:
        t0 = time.perf_counter()
        resp = client.get(sc["endpoint"], params=sc["params"])
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        top5: List[str] = []
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list):
                top5 = [f"{r.get('name')} ({r.get('distance_km', '?')} km)" for r in data[:5]]
            elif isinstance(data, dict):
                recs = data.get("recommended_restaurants") or []
                top5 = [
                    f"{r.get('name') or r.get('restaurant_name')} (score={r.get('final_score', r.get('score', '?'))})"
                    for r in recs[:5]
                ]

        results.append(
            {
                "id": sc["id"],
                "name": sc["name"],
                "endpoint": sc["endpoint"],
                "status_code": resp.status_code,
                "elapsed_ms": elapsed_ms,
                "under_500ms": elapsed_ms < 500.0,
                "top5": top5,
            }
        )
    return results


if __name__ == "__main__":
    rows = run_benchmark()
    out_file = REPORTS_DIR / "recommendations_benchmark.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in rows:
        print(f"[{r['id']}] {r['name']}: {r['status_code']} in {r['elapsed_ms']} ms (<500ms: {r['under_500ms']}) | Top: {len(r['top5'])}")

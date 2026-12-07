"""在能联网的环境里跑一遍四个数据源，结果存成 JSON 供 preview.py 出图。

用法：python try_fetch.py <utils/fetch.py 路径> [输出.json]
"""

import asyncio
import base64
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("fetch", sys.argv[1])
fetch = importlib.util.module_from_spec(spec)
sys.modules["fetch"] = fetch
spec.loader.exec_module(fetch)

d = asyncio.run(fetch.fetch_all({"GameCount": 6, "SkipDeals": True}))
print("errors", d["errors"])
print("60s", d["60s"].date, len(d["60s"].news), d["60s"].tip)
print("ai", d["ai"].date, len(d["ai"].items))
print("it", len(d["it"]))
print("games", [(g.name, g.released, len(g.cover or b"")) for g in d["games"]])

games = [
    {"name": g.name, "released": g.released, "cover": base64.b64encode(g.cover).decode() if g.cover else None}
    for g in d["games"]
]
out = {
    "60s": vars(d["60s"]),
    "ai": {"date": d["ai"].date, "items": d["ai"].items},
    "it": d["it"],
    "games": games,
    "errors": d["errors"],
}
path = sys.argv[2] if len(sys.argv) > 2 else "brief_data.json"
with open(path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)

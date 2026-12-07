"""本机出图预览，不需要 gsuid_core。

用法：python tests/preview.py <brief_data.json> <输出.jpg> [头图]
字体用环境变量 DAILYBRIEF_FONT 指定（MiSans 可变字体）。
"""

import base64
import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "DailyBrief"))

from utils.calendar_info import day_info  # noqa: E402
from utils.render import BriefData, render  # noqa: E402

raw = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
day = date.fromisoformat(raw["60s"]["date"]) if raw["60s"]["date"] else date.today()
data = BriefData(
    title="娅娅日报",
    subtitle="DENIA DAILY",
    day=day_info(day),
    news=raw["60s"]["news"],
    tip=raw["60s"]["tip"],
    ai=[tuple(x) for x in raw["ai"]["items"]],
    it=raw["it"][:10],
    games=[(g["name"], g["released"], base64.b64decode(g["cover"]) if g["cover"] else None) for g in raw["games"]],
    header=Path(sys.argv[3]) if len(sys.argv) > 3 else None,
    notes=raw.get("errors") or [],
    header_focus=float(sys.argv[4]) / 100 if len(sys.argv) > 4 else 0.35,
    slot_label="",
)
Path(sys.argv[2]).write_bytes(render(data))
print("ok", Path(sys.argv[2]).stat().st_size)

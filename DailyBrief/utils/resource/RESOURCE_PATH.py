from pathlib import Path

from gsuid_core.data_store import get_res_path

MAIN_PATH = get_res_path("DailyBrief")
CACHE_PATH = MAIN_PATH / "cache"
CONFIG_PATH = MAIN_PATH / "config.json"
ASSETS_PATH = Path(__file__).parents[3] / "assets"

for _p in (MAIN_PATH, CACHE_PATH):
    _p.mkdir(parents=True, exist_ok=True)

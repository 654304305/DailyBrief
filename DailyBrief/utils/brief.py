"""生成当天的日报图，按日期缓存。"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from gsuid_core.logger import logger

from ..dailybrief_config import DailyBriefConfig
from .calendar_info import day_info
from .fetch import fetch_all
from .render import BriefData, render
from .resource.RESOURCE_PATH import ASSETS_PATH, CACHE_PATH, MAIN_PATH

_lock = asyncio.Lock()
_EXTS = (".png", ".jpg", ".jpeg", ".webp")
KEEP_DAYS = 7


def _cfg(key: str):
    return DailyBriefConfig.get_config(key).data


def header_path() -> Optional[Path]:
    custom = str(_cfg("HeaderImage") or "").strip()
    if custom:
        p = Path(custom)
        if not p.is_absolute():
            p = MAIN_PATH / p
        if p.is_file():
            return p
        logger.warning(f"[每日日报] 头图路径不存在：{p}，改用默认位置")
    for folder in (MAIN_PATH, ASSETS_PATH):
        for ext in _EXTS:
            p = folder / f"header{ext}"
            if p.is_file():
                return p
    return None


def _cache_file(day: date) -> Path:
    return CACHE_PATH / f"{day.isoformat()}.jpg"


def _clean_cache(today: date) -> None:
    edge = today - timedelta(days=KEEP_DAYS)
    for f in CACHE_PATH.glob("*.jpg"):
        try:
            if date.fromisoformat(f.stem) < edge:
                f.unlink()
        except (ValueError, OSError):
            continue


async def build_brief(force: bool = False) -> bytes:
    """返回当天日报 JPEG。60s 已更新到今天时才写缓存，没更新的话下次再取。"""
    today = date.today()
    cache = _cache_file(today)
    if not force and cache.is_file():
        return cache.read_bytes()

    async with _lock:
        if not force and cache.is_file():
            return cache.read_bytes()

        cfg = {"GameCount": int(_cfg("GameCount")), "SkipDeals": bool(_cfg("SkipDeals"))}
        raw = await fetch_all(cfg)
        n60 = raw["60s"]
        notes = list(raw["errors"])
        fresh = n60.date == today.isoformat()
        if n60.news and not fresh:
            notes.insert(0, f"60 秒新闻还没更新到今天，下面是 {n60.date} 的内容")
        for e in raw["errors"]:
            logger.warning(f"[每日日报] 数据源失败：{e}")

        data = BriefData(
            title=str(_cfg("Title") or "娅娅日报"),
            subtitle=str(_cfg("Subtitle") or ""),
            day=day_info(today),
            news=n60.news[: int(_cfg("NewsCount"))],
            tip=n60.tip if fresh else "",
            ai=raw["ai"].items[: int(_cfg("AICount"))],
            it=raw["it"][: int(_cfg("ITCount"))],
            games=[(g.name, g.released, g.cover) for g in raw["games"]],
            header=header_path(),
            header_focus=min(100, max(0, int(_cfg("HeaderFocus")))) / 100,
            notes=notes,
        )
        img = await asyncio.to_thread(render, data)
        cached = fresh and not raw["errors"]
        if cached:
            cache.write_bytes(img)
            _clean_cache(today)
        logger.info(f"[每日日报] 已生成 {today}，{len(img) // 1024}KB，缓存={'是' if cached else '否'}")
        return img

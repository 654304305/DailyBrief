"""四个数据源。每个函数失败时返回空结果，不抛异常，日报照常出图。"""

from __future__ import annotations

import asyncio
import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import httpx

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
API_HOSTS = ["https://60s.viki.moe", "https://60s.b23.run"]
JUYA_RSS = "https://daily.juya.uk/rss.xml"
ITHOME_RSS = "https://www.ithome.com/rss/"
STEAM_SEARCH = "https://store.steampowered.com/search/results/"
STEAM_DETAIL = "https://store.steampowered.com/api/appdetails"
STEAM_HEADER = "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{aid}/header.jpg"


@dataclass
class News60s:
    date: str = ""
    news: List[str] = field(default_factory=list)
    tip: str = ""


@dataclass
class AIBrief:
    date: str = ""
    items: List[Tuple[str, str]] = field(default_factory=list)  # (分类, 标题)


@dataclass
class Game:
    name: str
    released: str
    cover: Optional[bytes] = None


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={"User-Agent": UA},
        timeout=httpx.Timeout(15.0),
        follow_redirects=True,
    )


async def _get(
    client: httpx.AsyncClient,
    url: str,
    params: Optional[Dict[str, Any]] = None,
    tries: int = 3,
    timeout: float = 15.0,
):
    last = ""
    for i in range(tries):
        try:
            r = await client.get(url, params=params, timeout=timeout)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__} {e}".strip()
        await asyncio.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{url.split('?')[0]} {last}")


async def _api_json(client: httpx.AsyncClient, path: str) -> Any:
    """60s API，主站限频（Cloudflare 1015）时换备用站。"""
    last: Optional[Exception] = None
    for host in API_HOSTS:
        try:
            r = await _get(client, host + path, tries=2)
            data = r.json()
            if isinstance(data, dict) and data.get("code") == 200:
                return data.get("data")
            last = RuntimeError(f"code={data.get('code') if isinstance(data, dict) else '?'}")
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError(f"60s API {path}: {last}")


_ZW = re.compile(r"[​-‏⁠﻿]")


def _clean(s: str) -> str:
    return _ZW.sub("", s).strip()


def _strip_tags(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    return _clean(html.unescape(s))


async def fetch_60s(client: httpx.AsyncClient) -> Tuple[News60s, str]:
    try:
        d = await _api_json(client, "/v2/60s")
        news = [_clean(re.sub(r"^\d+[、.．]\s*", "", str(n))) for n in d.get("news") or []]
        return News60s(date=str(d.get("date") or ""), news=[n for n in news if n], tip=str(d.get("tip") or "")), ""
    except Exception as e:  # noqa: BLE001
        return News60s(), f"60s：{e}"


def parse_juya(xml_text: str) -> AIBrief:
    root = ET.fromstring(xml_text)
    item = root.find("./channel/item")
    if item is None:
        return AIBrief()
    title = (item.findtext("title") or "").strip()
    body = item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or ""
    if "<" not in body and "&lt;" in body:
        body = html.unescape(body)
    # 只取“概览”一节：从概览的 h2 到下一个 h2
    m = re.search(r"<h2[^>]*>\s*概览\s*</h2>(.*?)(?=<h2|\Z)", body, re.S)
    seg = m.group(1) if m else body
    items: List[Tuple[str, str]] = []
    cat = ""
    for tag, inner in re.findall(r"<(h3|li)[^>]*>(.*?)</\1>", seg, re.S):
        if tag == "h3":
            cat = _strip_tags(inner)
            continue
        inner = re.sub(r"<code>.*?</code>", "", inner, flags=re.S)
        text = _strip_tags(inner).replace("↗", "").strip()
        if text:
            items.append((cat, text))
    if not items:  # 版式变了就退回 description 的分号列表
        desc = _strip_tags(item.findtext("description") or "").rstrip("…")
        items = [("", t.strip()) for t in desc.split("；") if t.strip()]
    return AIBrief(date=title, items=items)


async def fetch_ai(client: httpx.AsyncClient) -> Tuple[AIBrief, str]:
    try:
        r = await _get(client, JUYA_RSS)
        return parse_juya(r.text), ""
    except Exception as e:  # noqa: BLE001
        return AIBrief(), f"AI：{e}"


_DEAL = re.compile(r"→|\d+\s*元[：:]|券后|到手价|国补|新低|补货|秒杀|大促")


async def fetch_it(client: httpx.AsyncClient, skip_deals: bool = True) -> Tuple[List[str], str]:
    titles: List[str] = []
    err = ""
    try:
        data = await _api_json(client, "/v2/it-news/rank")
        titles = [_clean(str(x.get("title") or "")) for x in data or [] if isinstance(x, dict)]
    except Exception as e:  # noqa: BLE001
        err = f"IT 热榜：{e}"
    if not titles:
        try:
            r = await _get(client, ITHOME_RSS)
            root = ET.fromstring(r.text)
            titles = [(it.findtext("title") or "").strip() for it in root.findall("./channel/item")]
            err = ""
        except Exception as e:  # noqa: BLE001
            err = (err + "；" if err else "") + f"IT 之家 RSS：{e}"
    titles = [t for t in titles if t]
    if skip_deals:
        kept = [t for t in titles if not _DEAL.search(t)]
        titles = kept or titles
    return titles, err


async def fetch_games(client: httpx.AsyncClient, n: int = 6) -> Tuple[List[Game], str]:
    try:
        r = await _get(
            client,
            STEAM_SEARCH,
            {"filter": "popularcomingsoon", "json": 1, "count": n + 6, "cc": "cn", "l": "schinese"},
            tries=4,
            timeout=8.0,
        )
        items = r.json().get("items") or []
    except Exception as e:  # noqa: BLE001
        return [], f"Steam：{e}"

    ids: List[Tuple[str, str]] = []
    for it in items:
        m = re.search(r"/apps/(\d+)/", str((it or {}).get("logo") or ""))
        if m:
            ids.append((m.group(1), str(it.get("name") or "")))
    sem = asyncio.Semaphore(4)

    async def one(aid: str, fallback: str) -> Optional[Tuple[Tuple[int, str], Game]]:
        async with sem:
            try:
                try:
                    d = (
                        await _get(client, STEAM_DETAIL, {"appids": aid, "cc": "cn", "l": "schinese"}, 3, 8.0)
                    ).json()
                    info = ((d or {}).get(aid) or {}).get("data") or {}
                except Exception:  # noqa: BLE001
                    info = {}
                if not info:  # 详情接口常卡：用搜索结果的名字和固定封面地址凑一款
                    info = {"name": fallback, "header_image": STEAM_HEADER.format(aid=aid)}
                txt = str((info.get("release_date") or {}).get("date") or "").strip()
                m = re.search(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", txt)
                released = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else (txt or "即将推出")
                cover = None
                if info.get("header_image"):
                    try:
                        cover = (await _get(client, info["header_image"], tries=2, timeout=10.0)).content
                    except Exception:  # noqa: BLE001
                        cover = None
                game = Game(name=str(info.get("name") or fallback), released=released, cover=cover)
                return ((0, released) if m else (1, released)), game
            except Exception:  # noqa: BLE001
                return None

    got = await asyncio.gather(*(one(a, nm) for a, nm in ids))
    games = [g for g in got if g][:n]
    games.sort(key=lambda x: x[0])
    return [g for _, g in games], ("" if games else "Steam：没有取到游戏详情")


async def fetch_all(cfg: Dict[str, Any]) -> Dict[str, Any]:
    async with _client() as client:
        # 60s 两个接口错开，避免主站限频
        (n60, e1) = await fetch_60s(client)
        (ai, e2), (games, e4) = await asyncio.gather(fetch_ai(client), fetch_games(client, cfg["GameCount"]))
        (it, e3) = await fetch_it(client, cfg["SkipDeals"])
    return {
        "60s": n60,
        "ai": ai,
        "it": it,
        "games": games,
        "errors": [e for e in (e1, e2, e3, e4) if e],
    }

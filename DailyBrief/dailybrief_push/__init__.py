import asyncio
import random

from gsuid_core.aps import scheduler
from gsuid_core.bot import Bot
from gsuid_core.logger import logger
from gsuid_core.models import Event
from gsuid_core.subscribe import gs_subscribe
from gsuid_core.sv import SV

from ..dailybrief_config import DailyBriefConfig
from ..utils.brief import build_brief

TASK_NAME = "订阅每日日报"

sv_brief = SV("每日日报")
sv_brief_sub = SV("每日日报订阅", pm=3, area="GROUP")
sv_brief_admin = SV("每日日报管理", pm=0)


@sv_brief.on_fullmatch(("今日日报", "娅娅日报", "每日日报"), block=True)
async def send_today_brief(bot: Bot, ev: Event):
    try:
        img = await build_brief()
    except Exception as e:  # noqa: BLE001
        logger.exception("[每日日报] 生成失败")
        return await bot.send(f"日报生成失败：{e}")
    await bot.send(img)


async def _group_subscribed(ev: Event) -> bool:
    subs = await gs_subscribe.get_subscribe(TASK_NAME) or []
    return any(s.user_type == "group" and s.group_id == ev.group_id for s in subs)


@sv_brief_sub.on_fullmatch(("订阅每日日报", "开启每日日报"), block=True)
async def subscribe_brief(bot: Bot, ev: Event):
    hour = int(DailyBriefConfig.get_config("PushHour").data)
    minute = int(DailyBriefConfig.get_config("PushMinute").data)
    if await _group_subscribed(ev):
        return await bot.send(f"本群已经订阅了，每天 {hour:02d}:{minute:02d} 推送。")
    await gs_subscribe.add_subscribe("session", TASK_NAME, ev)
    logger.info(f"[每日日报] 群 {ev.group_id} 由 {ev.user_id} 订阅")
    await bot.send(f"订阅成功，每天 {hour:02d}:{minute:02d} 推送日报。")


@sv_brief_sub.on_fullmatch(("取消订阅每日日报", "关闭每日日报"), block=True)
async def unsubscribe_brief(bot: Bot, ev: Event):
    if not await _group_subscribed(ev):
        return await bot.send("本群还没有订阅每日日报。")
    await gs_subscribe.delete_subscribe("session", TASK_NAME, ev)
    logger.info(f"[每日日报] 群 {ev.group_id} 由 {ev.user_id} 取消订阅")
    await bot.send("已取消订阅每日日报。")


@sv_brief_admin.on_fullmatch(("刷新日报", "刷新每日日报"), block=True)
async def refresh_brief(bot: Bot, ev: Event):
    await bot.send("正在重新抓取并生成……")
    try:
        img = await build_brief(force=True)
    except Exception as e:  # noqa: BLE001
        logger.exception("[每日日报] 刷新失败")
        return await bot.send(f"日报生成失败：{e}")
    await bot.send(img)


@sv_brief_admin.on_fullmatch(("推送日报", "推送每日日报"), block=True)
async def push_now(bot: Bot, ev: Event):
    n = await push_brief()
    await bot.send(f"已推送到 {n} 个订阅。")


async def push_brief() -> int:
    subs = await gs_subscribe.get_subscribe(TASK_NAME) or []
    if not subs:
        logger.info("[每日日报] 没有订阅，跳过推送")
        return 0
    try:
        img = await build_brief()
    except Exception:  # noqa: BLE001
        logger.exception("[每日日报] 定时生成失败")
        return 0
    sent = 0
    for sub in subs:
        try:
            await sub.send(img)
            sent += 1
        except Exception:  # noqa: BLE001
            logger.exception(f"[每日日报] 推送到 {sub.group_id or sub.user_id} 失败")
        await asyncio.sleep(random.uniform(2, 5))
    logger.info(f"[每日日报] 推送完成 {sent}/{len(subs)}")
    return sent


def _register_job() -> None:
    hour = int(DailyBriefConfig.get_config("PushHour").data) % 24
    minute = int(DailyBriefConfig.get_config("PushMinute").data) % 60
    scheduler.add_job(
        push_brief,
        "cron",
        hour=hour,
        minute=minute,
        id="dailybrief_push",
        replace_existing=True,
    )
    logger.info(f"[每日日报] 定时推送 {hour:02d}:{minute:02d}")


_register_job()

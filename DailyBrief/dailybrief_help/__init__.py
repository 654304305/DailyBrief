from gsuid_core.bot import Bot
from gsuid_core.models import Event
from gsuid_core.sv import SV

from ..dailybrief_config import DailyBriefConfig
from ..version import DailyBrief_version

sv_brief_help = SV("每日日报帮助")


@sv_brief_help.on_fullmatch(("日报帮助", "娅娅日报帮助", "每日日报帮助"), block=True)
async def send_help(bot: Bot, ev: Event):
    hour = int(DailyBriefConfig.get_config("PushHour").data)
    minute = int(DailyBriefConfig.get_config("PushMinute").data)
    await bot.send(
        "\n".join(
            [
                f"{DailyBriefConfig.get_config('Title').data} v{DailyBrief_version}",
                f"每天 {hour:02d}:{minute:02d} 把 60 秒看世界、AI 资讯、IT 资讯、新游戏汇成一张图推送到订阅的群。",
                "",
                "今日日报 / 娅娅日报：查看今天的日报",
                "订阅每日日报 / 取消订阅每日日报：群管理及以上",
                "刷新日报：重新抓取生成（主人）",
                "推送日报：立刻推送给所有订阅（主人）",
            ]
        )
    )

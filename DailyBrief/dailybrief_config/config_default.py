from typing import Dict

from gsuid_core.utils.plugins_config.models import (
    GSC,
    GsBoolConfig,
    GsIntConfig,
    GsStrConfig,
)

CONFIG_DEFAULT: Dict[str, GSC] = {
    "Title": GsStrConfig("日报标题", "图片顶部的大标题", "娅娅日报"),
    "Subtitle": GsStrConfig("副标题", "标题上方的一行英文小字，留空不显示", "DENIA DAILY"),
    "PushHour": GsIntConfig("推送时（0-23）", "每天几点推送，改后重启 gscore 生效", 10, 23),
    "PushMinute": GsIntConfig("推送分（0-59）", "每天几分推送，改后重启 gscore 生效", 0, 59),
    "HeaderImage": GsStrConfig(
        "头图路径",
        "留空时依次找数据目录 DailyBrief/header.(png|jpg|webp) 和插件 assets/header.*，都没有则画渐变底",
        "",
    ),
    "HeaderFocus": GsIntConfig("头图取景高度（%）", "竖图裁进左上角槽位时取哪一段：0 取最上，100 取最下", 35, 100),
    "NewsCount": GsIntConfig("60秒新闻条数", "60s 看世界最多显示几条", 15, 30),
    "AICount": GsIntConfig("AI资讯条数", "AI 资讯最多显示几条", 12, 30),
    "ITCount": GsIntConfig("IT资讯条数", "IT 资讯最多显示几条", 10, 30),
    "GameCount": GsIntConfig("新游戏数量", "新游戏封面最多几款（两列排）", 6, 12),
    "SkipDeals": GsBoolConfig("IT资讯过滤促销", "过滤 IT 之家热榜里的降价促销条目", True),
}

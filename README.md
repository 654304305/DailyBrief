<div align="center">

<img src="ICON.png" width="96" alt="DailyBrief">

# DailyBrief · 娅娅日报

**每天一张图，看完今天的世界。**

[gsuid_core](https://github.com/Genshin-bots/gsuid_core) 插件：每天定时把 60 秒看世界、AI 资讯、IT 资讯和新游戏，连同日历、摸鱼倒计时，汇成一张粉蓝紫色调的长图，推送到订阅的群。

<img src="docs/preview.jpg" width="420" alt="娅娅日报预览">

</div>

## 图里有什么

| 区块 | 内容 | 数据来源 |
|---|---|---|
| 头部 | 左上角头图，右侧是标题、日期和每日一句 | 头图可换；一句话来自 60s API |
| 日历卡 | 公历、农历、生肖、周数、当月小月历、节气、法定假日与调休 | [lunar_python](https://github.com/6tail/lunar-python) 离线计算 |
| 摸鱼日历 | 本周、本月、今年的进度条；距周末，以及距元旦、春节、清明、劳动节、端午、中秋、国庆的天数 | 离线计算 |
| 60 秒看世界 | 当天 15 条要闻 | [60s API](https://github.com/vikiboss/60s) |
| AI 资讯 | 按分类列出当天的 AI 早报概览 | [橘鸦 AI 早报](https://daily.juya.uk/) RSS |
| IT 资讯 | IT 之家热榜，默认滤掉降价促销条目 | 60s API，备用 IT 之家 RSS |
| 新游戏资讯 | Steam 国区「热门即将推出」，带封面和发售日 | Steam 商店 |

日历卡和摸鱼日历左右并排。背景的渐变、柔光、泡泡和星点都由代码绘制，每天以日期为种子换一种排布。

## 特点

- **一天一张**：只在定时推送时发一张汇总图，不刷屏。
- **取数稳健**：每个来源都会重试；60s 主站限流时自动换备用站；Steam 详情接口卡住时，用搜索结果补上名字和封面。某个来源实在取不到，就只跳过那一栏，并在图底写明原因。
- **按天缓存**：60 秒新闻更新到当天、四个来源都取到之后，才把图存成当天的缓存，当天再看就直接发缓存。新闻还没更新时，图上会注明显示的是哪天的内容，下次请求再重新抓取。
- **独立**：不依赖其他插件，只用到 gsuid_core 自带的定时器、订阅表和 MiSans 字体。

## 安装

```bash
cd gsuid_core/gsuid_core/plugins
git clone https://github.com/654304305/DailyBrief.git
```

重启 gsuid_core。依赖写在 `pyproject.toml`，启动时会自动安装（`lunar_python`）。然后在群里发 `订阅每日日报`，每天 10:00 就会推送。

> 目录名必须是 `DailyBrief`，和内层包名一致，gsuid_core 才能按嵌套方式加载。

## 指令

| 指令 | 权限 | 说明 |
|---|---|---|
| `今日日报` / `娅娅日报` / `每日日报` | 所有人 | 查看今天的日报 |
| `订阅每日日报` / `开启每日日报` | 群管理及以上 | 本群开启定时推送 |
| `取消订阅每日日报` / `关闭每日日报` | 群管理及以上 | 本群关闭定时推送 |
| `刷新日报` | 主人 | 忽略缓存，重新抓取并生成 |
| `推送日报` | 主人 | 立刻推送给所有订阅 |
| `日报帮助` | 所有人 | 指令说明 |

权限可在 gsuid_core 网页控制台的「插件管理」里，按服务（`每日日报`、`每日日报订阅`、`每日日报管理`）调整。

## 配置

网页控制台 → 插件配置 → DailyBrief：

| 配置 | 默认 | 说明 |
|---|---|---|
| 日报标题 | 娅娅日报 | 头部大标题，也用在图底署名 |
| 副标题 | DENIA DAILY | 标题上方的英文小字，留空不显示 |
| 推送时 / 推送分 | 10 / 0 | 每日推送时间，改后重启生效 |
| 头图路径 | 空 | 见下 |
| 头图取景高度 | 35 | 竖图裁进槽位时取哪一段，0 取最上，100 取最下 |
| 60 秒新闻条数 | 15 | |
| AI 资讯条数 | 12 | |
| IT 资讯条数 | 10 | |
| 新游戏数量 | 6 | 两列排 |
| IT 资讯过滤促销 | 开 | 过滤含「→」「券后」「国补」等字样的条目 |

### 换头图

头图放在左上角 400×480 的竖框里，按比例自动裁切。查找顺序：

1. 配置里的「头图路径」（相对路径从 `data/DailyBrief/` 算起）
2. `data/DailyBrief/header.(png|jpg|jpeg|webp)`。推荐放这里，插件更新不会覆盖。
3. 插件自带的 `assets/header.jpg`
4. 都没有时，画一张泡泡渐变占位图

竖图里人物偏上或偏下时，调「头图取景高度」即可。

## 本地预览

不装 gsuid_core 也能出图，方便改版式：

```bash
# 1. 在能联网的环境里抓一份当天数据
python tests/try_fetch.py DailyBrief/utils/fetch.py brief_data.json

# 2. 出图（需要 lunar_python、Pillow；字体用 MiSans 可变字体）
DAILYBRIEF_FONT=/path/to/MiSansVF.ttf python tests/preview.py brief_data.json out.jpg assets/header.jpg 35
```

## 目录

```text
DailyBrief/
├── __init__.py / __nest__.py   # gsuid_core 嵌套加载入口
├── pyproject.toml              # 依赖 lunar_python
├── assets/header.jpg           # 自带头图
├── DailyBrief/
│   ├── dailybrief_config/      # 配置项
│   ├── dailybrief_push/        # 指令、订阅、定时推送
│   ├── dailybrief_help/        # 日报帮助
│   └── utils/
│       ├── fetch.py            # 四个数据源
│       ├── calendar_info.py    # 农历、节气、倒计时
│       ├── render.py           # 画图
│       └── brief.py            # 生成与缓存
└── tests/                      # 抓数据、本地出图
```

## 致谢

- 新闻、资讯与游戏数据来自 60s API、橘鸦 AI 早报、IT 之家、Steam，版权归各自所有。
- 农历计算：[6tail/lunar-python](https://github.com/6tail/lunar-python)。
- 字体：gsuid_core 自带的 MiSans。
- 代码与版式设计：由 [Claude](https://claude.com/claude-code)（Anthropic）协助编写。

## 许可

代码以 [MIT](LICENSE) 许可发布。`assets/header.jpg` 是头图素材，不在 MIT 许可范围内；转载或另作他用前请先联系作者。

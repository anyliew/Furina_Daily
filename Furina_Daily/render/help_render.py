"""帮助菜单出图。

沿用 ios-rank 的东方画卷视觉语言：青玉宣纸底 + 白卡画卷 + 织金压边条 +
右侧立绘 mask 消融 + 朱砂 / 翠玉 / 琥珀 / 鸢尾四色点缀。
立绘与图标全部内置在 resource/ 下，渲染期不联网。
"""

import html
import base64
import asyncio
from typing import TypedDict
from pathlib import Path
from datetime import datetime

from playwright.async_api import async_playwright

from gsuid_core.logger import logger

from ..version import Furina_Daily_version
from ..utils.path import SVG_PATH, FONT_PATH, CACHE_PATH, IMAGES_PATH

CANVAS_WIDTH = 880
ART_WIDTH = 336
RENDER_SCALE = 1.5

# 帮助图专用资源（随插件分发）：resource/images/help/、resource/svg/help/
HELP_IMAGE_PATH = IMAGES_PATH / "help"
HELP_ICON_PATH = SVG_PATH / "help"
HERO_IMAGE = "furina-hero.jpg"

_MIME_BY_SUFFIX = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}


class CommandRow(TypedDict, total=False):
    """一条指令行：命令 / 说明 / 是否仅主人 / 可选参数 / 附加提示。"""

    cmd: str
    desc: str
    owner: bool
    chips: tuple[str, ...]
    note: str


class ModuleGroup(TypedDict):
    """一个指令分组。"""

    name: str
    desc: str
    icon: str
    tone: str
    scope: str
    rows: list[CommandRow]


MODULE_DATA: list[ModuleGroup] = [
    {
        "name": "基础指令",
        "desc": "获取日报 · 强制刷新数据源",
        "icon": "group-basic",
        "tone": "jade",
        "scope": "日常",
        "rows": [
            {
                "cmd": "日报 · 芙芙日报 · 今日日报 · 今日头条",
                "desc": "获取今日日报，命中缓存秒回，重复请求不会重复抓取",
            },
            {
                "cmd": "刷新日报",
                "desc": "跳过缓存强制重抓全部数据源并重新渲染",
                "owner": True,
            },
        ],
    },
    {
        "name": "订阅管理",
        "desc": "控制每日自动推送（朝十晚十）",
        "icon": "group-subscribe",
        "tone": "rouge",
        "scope": "仅主人",
        "rows": [
            {
                "cmd": "开启日报推送",
                "desc": "本群写入推送列表并立即订阅，同时校准本群订阅通道",
                "owner": True,
            },
            {
                "cmd": "关闭日报推送",
                "desc": "本群移出推送列表并退订，历史订阅行一并清理",
                "owner": True,
            },
            {
                "cmd": "日报自检",
                "desc": "核对配置群 / 订阅表 / 活跃连接三层并自动修复",
                "owner": True,
                "note": "不带 # 也能用",
            },
        ],
    },
    {
        "name": "主题与板块",
        "desc": "切换日报配色、海报热搜与侧栏话题",
        "icon": "group-theme",
        "tone": "amber",
        "scope": "仅主人",
        "rows": [
            {
                "cmd": "日报主题切换 <主题>",
                "desc": "切换日报整体配色，五套主题任选其一",
                "owner": True,
                "chips": ("素白简讯", "芙芙蓝色", "真寻粉色", "霜笺白鹭", "绿野青穗"),
            },
            {
                "cmd": "海报切换 <热搜源>",
                "desc": "切换日报顶部海报区内容",
                "owner": True,
                "chips": ("抖音热搜", "今日新番", "头条热搜"),
            },
            {
                "cmd": "侧栏切换 <话题源>",
                "desc": "切换右栏话题榜来源",
                "owner": True,
                "chips": ("知乎话题榜", "B站热搜"),
            },
        ],
    },
    {
        "name": "图片与数据",
        "desc": "画质压缩 · 渲染预览 · 数据源",
        "icon": "group-data",
        "tone": "iris",
        "scope": "仅主人",
        "rows": [
            {
                "cmd": "日报压缩 开/关",
                "desc": "开启或关闭日报图片压缩，不带参数则直接切换当前状态",
                "owner": True,
            },
            {
                "cmd": "日报模拟",
                "desc": "用本地示例数据按五套主题各出一份，预览渲染效果（不联网、不落盘）",
                "owner": True,
            },
            {
                "cmd": "日报数据源",
                "desc": "查看各模块当前实际使用的 API 地址",
                "owner": True,
            },
        ],
    },
    {
        "name": "高级指令",
        "desc": "帮助菜单与配置重置",
        "icon": "group-adv",
        "tone": "ink",
        "scope": "进阶",
        "rows": [
            {
                "cmd": "日报帮助",
                "desc": "实时生成本帮助图，随版本自动更新",
            },
            {
                "cmd": "日报清空配置",
                "desc": "备份当前配置并恢复默认设置；不会退订推送",
                "owner": True,
            },
        ],
    },
]

_LATTICE_SVG = (
    '<svg class="hero-lattice" viewBox="0 0 200 200" fill="none" stroke="currentColor" '
    'stroke-width="4" aria-hidden="true">'
    '<circle cx="100" cy="100" r="92"/><circle cx="100" cy="100" r="78"/>'
    '<line x1="22" y1="70" x2="178" y2="70"/><line x1="22" y1="130" x2="178" y2="130"/>'
    '<line x1="70" y1="22" x2="70" y2="178"/><line x1="130" y1="22" x2="130" y2="178"/>'
    '<rect x="70" y="70" width="60" height="60" rx="6"/></svg>'
)

_CSS = """
*{margin:0;padding:0;box-sizing:border-box;}
__FONT_FACE__
body{width:__CANVAS_W__px;background:#eaf3ef;color:#162825;
font-family:"FurinaContent","PingFang SC","Noto Sans CJK SC","Microsoft YaHei",-apple-system,sans-serif;
-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;}
.acg-canvas{position:relative;width:__CANVAS_W__px;padding:24px;background-color:#ecf3ef;
background-image:
radial-gradient(circle at 6% 2%,rgba(46,107,98,.16) 0%,transparent 34%),
radial-gradient(circle at 96% 3%,rgba(200,70,76,.14) 0%,transparent 32%),
radial-gradient(circle at 50% 99%,rgba(212,145,26,.12) 0%,transparent 36%),
repeating-linear-gradient(45deg,rgba(255,255,255,.36) 0px,rgba(255,255,255,.36) 2px,transparent 2px,transparent 18px),
linear-gradient(180deg,#e2efe9 0%,#f5f3ec 50%,#f9ecec 100%);}
.kusuriya-scroll{position:relative;background:#fff;border-radius:24px;border:2px solid #fff;
box-shadow:0 18px 44px rgba(20,42,39,.12),0 0 0 1.5px rgba(154,198,189,.72);overflow:hidden;}
.brocade-bar{height:8px;width:100%;
background:linear-gradient(90deg,#25524b 0%,#3b8277 32%,#e5b84b 54%,#d95b60 78%,#c8464c 100%);}
.hero-stage{position:relative;height:336px;overflow:hidden;border-bottom:2px solid #e2eee9;
background:
radial-gradient(circle at 12% 18%,rgba(227,243,239,.8) 0%,transparent 44%),
radial-gradient(circle at 34% 90%,rgba(254,244,214,.6) 0%,transparent 42%),
linear-gradient(90deg,#f6faf8 0%,#fbfaf7 46%,#ffffff 64%,#ffffff 100%);}
.hero-lattice{position:absolute;left:-30px;top:-34px;width:260px;height:260px;opacity:.06;
color:#c8464c;pointer-events:none;z-index:1;}
.hero-art-wrap{position:absolute;top:0;right:0;width:__ART_W__px;height:100%;z-index:2;pointer-events:none;
-webkit-mask-image:linear-gradient(90deg,transparent 0%,rgba(0,0,0,.35) 5%,rgba(0,0,0,.85) 13%,#000 22%,
#000 96%,rgba(0,0,0,.45) 99%,transparent 100%);
mask-image:linear-gradient(90deg,transparent 0%,rgba(0,0,0,.35) 5%,rgba(0,0,0,.85) 13%,#000 22%,
#000 96%,rgba(0,0,0,.45) 99%,transparent 100%);}
.hero-art{width:100%;height:100%;object-fit:cover;object-position:center 12%;display:block;}
.hero-content{position:relative;z-index:3;height:100%;display:flex;flex-direction:column;
justify-content:center;padding:26px 30px 26px;padding-right:__ART_PAD__px;}
.hero-head{display:flex;flex-direction:column;gap:11px;}
.eyebrow-row{display:flex;align-items:center;gap:10px;}
.jade-plaque{display:inline-flex;align-items:center;gap:7px;padding:6px 14px;border-radius:999px;
background:linear-gradient(135deg,#25524b 0%,#35756b 100%);color:#fff;font-size:12.5px;font-weight:800;
letter-spacing:1px;box-shadow:0 4px 12px rgba(37,82,75,.22);}
.plaque-icon{width:14px;height:14px;display:block;}
.cinnabar-seal{display:inline-flex;align-items:center;justify-content:center;padding:4px 10px;
border-radius:6px;background:#c8464c;color:#fffdf9;border:1.5px solid #a93238;
box-shadow:inset 0 0 0 1px rgba(255,255,255,.35);font-size:12px;font-weight:900;letter-spacing:1.4px;}
.hero-title{font-family:"FurinaContent","PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif;
font-size:36px;font-weight:900;line-height:1.16;letter-spacing:1px;color:#142a27;text-shadow:0 2px 0 #fff;}
.floral-rule{display:flex;align-items:center;gap:8px;}
.floral-line-jade{width:70px;height:4px;border-radius:2px;background:linear-gradient(90deg,#25524b,#4ba395);}
.floral-diamond{width:8px;height:8px;background:#c8464c;transform:rotate(45deg);}
.floral-line-gold{width:30px;height:4px;border-radius:2px;background:linear-gradient(90deg,#e5b84b,#f4d35e);}
.hero-subtitle{font-size:14px;font-weight:700;color:#3c5753;letter-spacing:.3px;}
.meta-sachets{display:flex;align-items:center;flex-wrap:wrap;gap:10px;margin-top:2px;}
.sachet-pill{display:inline-flex;align-items:center;gap:7px;padding:6px 15px;border-radius:999px;
font-size:13px;font-weight:800;background:#fff;box-shadow:0 3px 10px rgba(20,42,39,.06);}
.sachet-pill img{width:14px;height:14px;display:block;}
.sachet-pill.jade{border:1.5px solid #7fc0b5;color:#1f524a;background:#f4fbf9;}
.sachet-pill.rouge{border:1.5px solid #efa3a7;color:#a93238;background:#fff7f7;font-variant-numeric:tabular-nums;}
.lattice-divider{display:flex;align-items:center;justify-content:space-between;padding:9px 26px;
background:linear-gradient(90deg,#ebf5f2 0%,#f8f5ee 50%,#fdedee 100%);border-bottom:1.5px solid #d8eae5;
font-size:12.5px;font-weight:800;color:#25524b;letter-spacing:1px;}
.petal-dots{display:inline-flex;align-items:center;gap:8px;}
.divider-lead{display:inline-flex;align-items:center;gap:8px;}
.divider-dia{display:inline-block;width:7px;height:7px;background:#c8464c;transform:rotate(45deg);}
.petal-dots i{display:inline-block;width:8px;height:8px;transform:rotate(45deg);border-radius:1.5px;background:#3b8277;}
.petal-dots i:nth-child(2){background:#e5b84b;}
.petal-dots i:nth-child(3){background:#d95b60;}
.petal-dots i:nth-child(4){background:#6b68a8;}
.modules{display:flex;flex-direction:column;gap:13px;padding:18px 20px 22px;
background:linear-gradient(180deg,#f9fcfa 0%,#fcfaf6 55%,#fdf8f8 100%);}
.module-card{position:relative;background:#fff;border-radius:18px;border:1.5px solid #d5e8e3;
box-shadow:0 4px 16px rgba(20,42,39,.05);padding:13px 16px 14px 20px;overflow:hidden;}
.module-card::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--tone-bar);}
.module-head{display:flex;align-items:center;gap:11px;padding-bottom:10px;border-bottom:1.5px solid #eef5f2;}
.icon-tile{width:42px;height:42px;border-radius:13px;background:var(--tone-soft);
border:1.5px solid var(--tone-line);display:flex;align-items:center;justify-content:center;flex-shrink:0;}
.icon-tile img{width:23px;height:23px;display:block;}
.module-text{min-width:0;flex:1;display:flex;flex-direction:column;gap:2px;}
.module-name{font-size:16.5px;font-weight:900;letter-spacing:.6px;color:#142a27;}
.module-desc{font-size:12px;font-weight:600;color:#5c7873;}
.scope-badge{font-size:11px;font-weight:900;letter-spacing:.6px;color:var(--tone);
background:var(--tone-soft);border:1px solid var(--tone-line);padding:3px 10px;border-radius:999px;white-space:nowrap;}
.cmd-list{display:flex;flex-direction:column;gap:8px;padding-top:10px;}
.cmd-item{display:flex;flex-direction:column;gap:5px;}
.cmd-row{display:flex;align-items:baseline;gap:9px;flex-wrap:wrap;}
.cmd{font-family:"DejaVu Sans Mono","Consolas","Courier New",monospace;font-size:13px;font-weight:800;
color:#1f524a;background:linear-gradient(180deg,#ffffff,#f4fbf9);border:1.5px solid #bfe0d8;
padding:3px 11px;border-radius:999px;white-space:nowrap;}
.cmd-desc{flex:1;font-size:12.5px;color:#4b6661;line-height:1.55;min-width:0;}
.tag-owner{font-size:10.5px;font-weight:900;color:#a93238;background:#fff7f7;border:1px solid #efa3a7;
padding:1px 7px;border-radius:5px;white-space:nowrap;letter-spacing:.4px;}
.tag-note{font-size:10.5px;font-weight:800;color:#43417e;background:#f5f4fc;border:1px solid #ddd9f0;
padding:1px 7px;border-radius:5px;white-space:nowrap;}
.chip-line{display:flex;align-items:center;flex-wrap:wrap;gap:6px;padding-left:2px;}
.chip-label{font-size:10.5px;font-weight:800;color:#7c948f;letter-spacing:1px;}
.chip{font-size:11.5px;font-weight:700;color:var(--tone);background:var(--tone-soft);
border:1px solid var(--tone-line);padding:2px 9px;border-radius:7px;}
.footer{display:flex;align-items:center;justify-content:space-between;padding:14px 26px;
background:linear-gradient(90deg,#eaf4f0 0%,#f7f4ec 50%,#fdedee 100%);border-top:1.5px solid #d5e8e3;
font-size:13px;font-weight:800;color:#142a27;}
.footer-brand{display:inline-flex;align-items:center;gap:9px;color:#25524b;letter-spacing:.8px;}
.footer-seal{display:inline-block;padding:1px 7px;border-radius:4px;background:#c8464c;color:#fff;
font-size:11.5px;font-weight:900;}
.footer-meta{font-variant-numeric:tabular-nums;color:#3c5753;}
.tone-jade{--tone:#2f6f66;--tone-soft:#f2faf7;--tone-line:#cfe8e1;
--tone-bar:linear-gradient(180deg,#25524b,#3b8277);}
.tone-rouge{--tone:#b53c42;--tone-soft:#fdf3f3;--tone-line:#f3cfd1;
--tone-bar:linear-gradient(180deg,#a93238,#dd5c62);}
.tone-amber{--tone:#a76b0d;--tone-soft:#fef8e6;--tone-line:#f0dfae;
--tone-bar:linear-gradient(180deg,#d4911a,#f2c14e);}
.tone-iris{--tone:#43417e;--tone-soft:#f5f4fc;--tone-line:#ddd9f0;
--tone-bar:linear-gradient(180deg,#43417e,#6b68a8);}
.tone-ink{--tone:#25524b;--tone-soft:#f1f7f5;--tone-line:#d3e6e0;
--tone-bar:linear-gradient(180deg,#142a27,#25524b);}
"""


def _data_uri(path: Path) -> str:
    """把本地资源编成 data URI；文件缺失返回空串，由调用方降级。"""
    if not path.is_file():
        return ""
    mime = _MIME_BY_SUFFIX.get(path.suffix.lower())
    if mime is None:
        return ""
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _img(src: str, cls: str) -> str:
    """有图才输出 img 标签，避免空 src 触发浏览器请求当前页。"""
    return f'<img class="{cls}" src="{src}" alt="">' if src else ""


def _font_face() -> str:
    """复用日报的内置字体，保证服务器与本地渲染一致。"""
    path = FONT_PATH / "Content.ttf"
    if not path.is_file():
        return ""
    return (
        f"@font-face{{font-family:'FurinaContent';src:url('{path.resolve().as_uri()}') "
        "format('truetype');font-display:block;}"
    )


def _row_html(row: CommandRow) -> str:
    tags: list[str] = []
    if row.get("owner"):
        tags.append('<span class="tag-owner">主人</span>')
    note = row.get("note")
    if note:
        tags.append(f'<span class="tag-note">{html.escape(note)}</span>')

    chips = row.get("chips") or ()
    chips_html = ""
    if chips:
        chip_items = "".join(f'<span class="chip">{html.escape(chip)}</span>' for chip in chips)
        chips_html = f'<div class="chip-line"><span class="chip-label">可选</span>{chip_items}</div>'

    return (
        '<div class="cmd-item"><div class="cmd-row">'
        f'<code class="cmd">{html.escape(row.get("cmd", ""))}</code>'
        f'<span class="cmd-desc">{html.escape(row.get("desc", ""))}</span>'
        f"{''.join(tags)}</div>{chips_html}</div>"
    )


def _module_html(group: ModuleGroup) -> str:
    icon = _img(_data_uri(HELP_ICON_PATH / f"{group['icon']}.svg"), "tile-icon")
    rows = "".join(_row_html(row) for row in group["rows"])
    return (
        f'<div class="module-card tone-{group["tone"]}">'
        '<div class="module-head">'
        f'<div class="icon-tile">{icon}</div>'
        f'<div class="module-text"><span class="module-name">{html.escape(group["name"])}</span>'
        f'<span class="module-desc">{html.escape(group["desc"])}</span></div>'
        f'<span class="scope-badge">{html.escape(group["scope"])}</span>'
        "</div>"
        f'<div class="cmd-list">{rows}</div></div>'
    )


def _hero_html(now: datetime) -> str:
    art = _data_uri(HELP_IMAGE_PATH / HERO_IMAGE)
    art_wrap = f'<div class="hero-art-wrap">{_img(art, "hero-art")}</div>' if art else ""
    spark = _img(_data_uri(HELP_ICON_PATH / "chip-spark.svg"), "plaque-icon")
    calendar = _img(_data_uri(HELP_ICON_PATH / "chip-calendar.svg"), "pill-icon")
    bolt = _img(_data_uri(HELP_ICON_PATH / "chip-bolt.svg"), "pill-icon")
    return (
        '<div class="hero-stage">'
        f"{_LATTICE_SVG}{art_wrap}"
        '<div class="hero-content"><div class="hero-head">'
        '<div class="eyebrow-row">'
        f'<div class="jade-plaque">{spark}<span>提瓦特讯息 · 芙宁娜日报</span></div>'
        '<span class="cinnabar-seal">必读</span>'
        "</div>"
        '<div class="hero-title">芙芙日报 · 指令总览</div>'
        '<div class="floral-rule"><span class="floral-line-jade"></span>'
        '<span class="floral-diamond"></span><span class="floral-line-gold"></span></div>'
        '<div class="hero-subtitle">每日 10:00 / 22:00 自动推送 · 五类 13 组指令 · 一图看懂</div>'
        '<div class="meta-sachets">'
        f'<div class="sachet-pill jade">{calendar}<span>朝十晚十 · 自动播报</span></div>'
        f'<div class="sachet-pill rouge">{bolt}<span>v{Furina_Daily_version}</span></div>'
        "</div></div></div></div>"
    )


def _build_help_html() -> str:
    now = datetime.now()
    css = _CSS.replace("__FONT_FACE__", _font_face()).replace("__CANVAS_W__", str(CANVAS_WIDTH))
    css = css.replace("__ART_W__", str(ART_WIDTH)).replace("__ART_PAD__", str(ART_WIDTH + 12))
    modules = "".join(_module_html(group) for group in MODULE_DATA)
    return (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">'
        f"<style>{css}</style></head><body><div class=\"acg-canvas\"><div class=\"kusuriya-scroll\">"
        '<div class="brocade-bar"></div>'
        f"{_hero_html(now)}"
        '<div class="lattice-divider"><span class="divider-lead"><i class="divider-dia"></i>'
        "五类指令分卷 · 带 # 或不带 # 均可触发</span>"
        '<span class="petal-dots"><i></i><i></i><i></i><i></i></span></div>'
        f'<div class="modules">{modules}</div>'
        '<div class="footer"><span class="footer-brand"><span class="footer-seal">芙</span>'
        "芙芙日报 · Furina_Daily</span>"
        f'<span class="footer-meta">生成于 {now.strftime("%Y/%m/%d %H:%M")}</span></div>'
        "</div></div></body></html>"
    )


async def _render(html_text: str) -> bytes:
    temp = CACHE_PATH / "_help.html"
    # 帮助图是纯静态页，写到缓存目录后按 file:// 打开，字体与图片才能正常加载
    await asyncio.to_thread(temp.write_text, html_text, "utf-8")
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                page = await browser.new_page(
                    viewport={"width": CANVAS_WIDTH, "height": 900},
                    device_scale_factor=RENDER_SCALE,
                )
                await page.goto(temp.resolve().as_uri(), wait_until="load", timeout=30000)
                await page.wait_for_timeout(400)
                return await page.screenshot(type="png", full_page=True)
            finally:
                await browser.close()
    finally:
        temp.unlink(missing_ok=True)


async def get_help_image() -> bytes | str:
    """实时生成并返回帮助图（不缓存）。"""
    try:
        return await _render(_build_help_html())
    except Exception as exc:  # noqa: BLE001 - 帮助图失败降级为文本提示
        logger.error(f"[芙芙日报] 生成帮助图失败: {exc}")
        return (
            "芙芙日报 · 命令一览\n"
            "日报 / 芙芙日报 / 今日日报 / 今日头条：获取日报；刷新日报：强制刷新（主人）\n"
            "开启/关闭日报推送、日报自检（三层核对+修复，不带#也能用）：订阅管理（主人）\n"
            "日报主题切换 <主题>：素白简讯/芙芙蓝色/真寻粉色/霜笺白鹭/绿野青穗（主人）\n"
            "海报切换抖音热搜/今日新番/头条热搜：切换海报热搜（主人）\n"
            "侧栏切换知乎话题榜/B站热搜：切换侧栏（主人）\n"
            "日报压缩 开/关、日报模拟、日报数据源（主人）、日报帮助（实时生成）、日报清空配置"
        )

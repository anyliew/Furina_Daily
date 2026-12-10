"""Furina_Daily 帮助：注册到全局帮助一览 + 实时生成帮助图指令。

同时把插件指标注册进「core信息」的 Extra Data 区（`register_status`）。
指标函数必须是 async、只读本地状态，不能联网：core信息 会串行调用它们。
"""

from PIL import Image

from gsuid_core.sv import SV
from gsuid_core.bot import Bot
from gsuid_core.gss import gss
from gsuid_core.models import Event
from gsuid_core.subscribe import gs_subscribe
from gsuid_core.help.utils import register_help
from gsuid_core.status.plugin_status import register_status

from ..config import get_config
from ..utils.path import ICON_PATH
from ..push.scheduler import TASK_NAME
from ..render.help_render import get_help_image

sv_help = SV("芙芙日报帮助", pm=6, area="ALL")


@sv_help.on_fullmatch("日报帮助", block=True)
async def send_help(bot: Bot, ev: Event) -> None:
    await bot.send(await get_help_image())


def _icon() -> Image.Image:
    """copy() 会先把像素读进内存，随后关掉文件句柄：
    直接把 Image.open() 的懒加载对象交出去，Windows 上会长期占用 ICON.png 无法替换。
    """
    with Image.open(ICON_PATH) as image:
        return image.copy()


# ── core信息 · Extra Data 三格指标 ──
# 顺序即卡片上的显示顺序，只放三个，框架也只取前三个。
# 两个数字对比着看就是一份体检：推送群 > 订阅行 = 缺订阅；订阅行 > 有效通道 = 通道失效。
# 与「日报自检」同一套判据，只是这里只报数、不动数据。


async def _push_groups() -> int:
    """配置里的推送群数量（reportGroup 是唯一数据源）。"""
    return len(list(get_config()["reportGroup"]))


async def _subscribe_rows() -> int:
    """订阅表里属于本任务的会话行数。"""
    return len(await gs_subscribe.get_subscribe(TASK_NAME) or [])


async def _live_channels() -> int:
    """订阅行里通道标识仍在活跃连接上的行数（`Subscribe.send` 靠它命中 active_bot）。"""
    rows = await gs_subscribe.get_subscribe(TASK_NAME) or []
    live = set(gss.active_bot)
    return sum(1 for row in rows if str(row.WS_BOT_ID or "") in live)


register_help(
    "Furina_Daily",
    "日报帮助",
    _icon(),
)

register_status(
    _icon(),
    "Furina_Daily",
    {
        "推送群": _push_groups,
        "订阅行": _subscribe_rows,
        "有效通道": _live_channels,
    },
)

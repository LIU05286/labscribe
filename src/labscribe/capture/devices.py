"""UVC 相机节点发现：把"哪台相机"和"/dev/videoN"解耦。

重插相机或重载 uvcvideo 之后 `/dev/videoN` 会变号（实测 435i 的彩色节点
在 video4 / video10 之间来回跳）。配置里写死 index 会导致"昨天能跑今天报错"，
所以支持按 USB 路径片段匹配，例如 match = "4-2" 表示 xhci 总线 4、端口 2。

约定：
  * 只有能手输出彩色格式（YUYV/MJPG/NV12…）的节点才算"相机节点"，
    深度/红外节点（Z16/GREY）跳过；
  * 匹配不到时返回 None，由调用方决定回退到配置里的 index 并给出警告。
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

# RealSense 的 IR 节点也会暴露 UYVY，而且带 GREY/Y8I/Y12I 之类的红外格式；
# 只用 YUYV/MJPG/NV12/YU12 判定"彩色节点"，并把带红外格式的节点排除掉。
COLOR_FOURCC = {"YUYV", "MJPG", "NV12", "YU12"}
IR_FOURCC = {"GREY", "Y8I", "Y12I", "Z16", "Y16", "Y8 "}
SYSFS_ROOT = Path("/sys/class/video4linux")


@dataclass(frozen=True)
class VideoNode:
    index: int
    dev: str
    usb_path: str
    formats: tuple[str, ...]

    @property
    def is_color(self) -> bool:
        formats = set(self.formats)
        return bool(COLOR_FOURCC & formats) and not (IR_FOURCC & formats)


def _formats_of(dev: str) -> tuple[str, ...]:
    try:
        result = subprocess.run(
            ["v4l2-ctl", "-d", dev, "--list-formats"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ()
    formats = []
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and "'" in stripped:
            formats.append(stripped.split("'")[1])
    return tuple(formats)


def _usb_path_of(node_dir: Path) -> str:
    """把 /sys/class/video4linux/videoN/device 解析成 '4-2' 这种 USB 路径。"""
    try:
        resolved = (node_dir / "device").resolve()
    except OSError:
        return ""
    parts = resolved.parts
    for part in reversed(parts):
        if part and part[0].isdigit() and "-" in part and ":" in part:
            return part.split(":")[0]
    for part in reversed(parts):
        if part and part[0].isdigit() and "-" in part:
            return part
    return ""


def list_video_nodes(sysfs_root: Path = SYSFS_ROOT) -> tuple[VideoNode, ...]:
    if not sysfs_root.is_dir():
        return ()
    nodes = []
    for entry in sysfs_root.glob("video*"):
        try:
            index = int(entry.name[5:])
        except ValueError:
            continue
        dev = f"/dev/{entry.name}"
        nodes.append(
            VideoNode(
                index=index,
                dev=dev,
                usb_path=_usb_path_of(entry),
                formats=_formats_of(dev),
            )
        )
    return tuple(sorted(nodes, key=lambda node: node.index))


def color_nodes(sysfs_root: Path = SYSFS_ROOT) -> tuple[VideoNode, ...]:
    return tuple(node for node in list_video_nodes(sysfs_root) if node.is_color)


def pick_index(nodes: tuple[VideoNode, ...], match: str) -> int | None:
    """在相机节点里找 USB 路径匹配 match 的那台。"""
    if not match:
        return None
    wanted = match.strip()
    for node in nodes:
        if not node.is_color:
            continue
        path = node.usb_path
        if path == wanted or path.endswith("/" + wanted) or wanted in path.split("/"):
            return node.index
    # 再宽松一层：match 是子串（例如 "1-2" 命中 "1-2:1.3"）
    for node in nodes:
        if node.is_color and wanted in node.usb_path:
            return node.index
    return None


def resolve_index(match: str, sysfs_root: Path = SYSFS_ROOT) -> int | None:
    return pick_index(color_nodes(sysfs_root), match)

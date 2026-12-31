"""Install a verified resource directory on the same volume, switching the index last."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from compat import steamfiles

CAT = "catalog.json"
BACKUP = "RedFlower.original.json"
MANIFEST = "RedFlower.files.json"
EXTRA = "PCExtra"
PATCHED = "RedFlower.patched.json"

AA = Path("Benihana_Data/StreamingAssets/aa")


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def installed(game):
    """Read the installed manifest independently of the selected source archives."""
    if not game:
        return "未选择游戏目录", None
    root = Path(game)
    aa = root / AA
    folder = aa / EXTRA
    if not (root / "Benihana.exe").is_file() or not (aa / CAT).is_file():
        return "游戏目录无效", None
    if not folder.exists():
        return "未安装", None
    try:
        state = json.loads((folder / MANIFEST).read_text("utf8"))
        names = list(state["files"])
        editions = []
        for prefix, name in (
            ("pc22_voice", "初代日版" if state.get("jp_only") else "初代汉化版"),
            ("pc22_ann5_voice", "五周年版"),
        ):
            if any(f.startswith(prefix) for f in names):
                editions.append(name)
        current = sha(aa / CAT)
        if not editions or current not in (state["catalog"], steamfiles[CAT]):
            return "补丁状态异常", None
        active = current == state["catalog"]
        return " + ".join(editions) + ("  ·  已启用" if active else "  ·  已暂停"), active
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "无法识别已安装补丁", None


def inventory(folder):
    files = {}
    for p in folder.iterdir():
        if p.name in (MANIFEST, PATCHED):
            continue
        require(
            p.is_file() and not p.is_symlink() and p.suffix == ".bundle",
            "资源目录中存在未知文件，已停止。",
        )
        files[p.name] = sha(p)
    require(files, "补丁资源为空。")
    return files


def original(aa):
    current, backup, extra = aa / CAT, aa / BACKUP, aa / EXTRA
    require(aa.resolve() == aa and current.is_file(), "请指定正确的 Steam 游戏目录。")
    for p in (current, backup, extra):
        require(p.resolve() == p, "不支持链接路径：" + str(p))
    expected = steamfiles[CAT]
    if backup.exists():
        require(sha(backup) == expected, "原始索引备份校验失败。")
    if not extra.exists():
        require(sha(current) == expected, "索引不匹配，请检查游戏版本或其他补丁。")
        return current
    manifest = extra / MANIFEST
    require(backup.exists() and manifest.is_file(), "已有其他补丁，未改动现有文件。")
    state = json.loads(manifest.read_text("utf8"))
    cached = extra / PATCHED
    active = sha(current)
    if cached.exists():
        require(
            cached.resolve() == cached and sha(cached) == state["catalog"], "补丁索引缓存不匹配。"
        )
    require(
        (active == state["catalog"] or (active == expected and cached.is_file()))
        and inventory(extra) == state["files"],
        "游戏或补丁文件已变动，未覆盖。",
    )
    return backup


def idle():
    import ctypes as ct
    from ctypes import wintypes as w

    class Process(ct.Structure):
        _fields_ = [
            ("size", w.DWORD),
            ("usage", w.DWORD),
            ("pid", w.DWORD),
            ("heap", ct.c_size_t),
            ("info", w.DWORD * 5),
            ("name", w.WCHAR * 260),
        ]

    api = ct.WinDLL("kernel32", use_last_error=True)
    api.CreateToolhelp32Snapshot.restype = w.HANDLE
    snap = w.HANDLE(api.CreateToolhelp32Snapshot(2, 0))
    if snap.value == w.HANDLE(-1).value:
        raise ct.WinError(ct.get_last_error())
    try:
        p = Process()
        p.size = ct.sizeof(p)
        more = api.Process32FirstW(snap, ct.byref(p))
        while more:
            require(p.name.lower() != "benihana.exe", "请先退出游戏。")
            more = api.Process32NextW(snap, ct.byref(p))
        if ct.get_last_error() != 18:
            raise ct.WinError(ct.get_last_error())
    finally:
        api.CloseHandle(snap)


def switch(aa, staged=None, *, jp_only=False):
    idle()
    clean = original(aa)
    current, backup, extra = aa / CAT, aa / BACKUP, aa / EXTRA
    if staged is None:
        require(extra.exists(), "当前没有已安装的补丁。")
    else:
        folder = staged / EXTRA
        state = dict(catalog=sha(staged / CAT), files=inventory(folder), jp_only=jp_only)
        shutil.copyfile(staged / CAT, folder / PATCHED)
        require(sha(folder / PATCHED) == state["catalog"], "补丁索引备份失败。")
        (folder / MANIFEST).write_text(json.dumps(state), "utf8")
    with tempfile.TemporaryDirectory(dir=aa, prefix="rf_switch_") as tmp:
        work = Path(tmp)
        if not backup.exists():
            shutil.copyfile(clean, work / BACKUP)
            require(sha(work / BACKUP) == steamfiles[CAT], "备份校验失败。")
            (work / BACKUP).rename(backup)
        source = staged / CAT if staged else backup
        shutil.copyfile(source, work / CAT)
        require(
            sha(work / CAT) == (state["catalog"] if staged else steamfiles[CAT]),
            "索引校验失败。",
        )
        idle()
        previous = aa / "RedFlower.previous"
        require(not previous.exists(), "发现上次中断的补丁，请保留 RedFlower.previous 以便恢复。")
        if extra.exists():
            extra.rename(previous)
        try:
            if staged:
                folder.rename(extra)
            os.replace(work / CAT, current)
        except BaseException:
            if staged and not folder.exists() and extra.exists():
                extra.rename(folder)
            if previous.exists():
                previous.rename(extra)
            raise
        if previous.exists():
            previous.rename(work / EXTRA)

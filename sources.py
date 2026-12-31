"""Identify the script first. Both initial releases use the same media."""

from pathlib import Path

from compat import packs
from installer import require, sha

EDITIONS = {"pc": "初代汉化版", "jp": "初代日版", "ann": "五周年版"}
SCRIPT = "ysbin.ypf"
BACKUP = "ysbin.ypf.org"
SCRIPTS = {tag: packs[tag, SCRIPT] for tag in ("pc", "ann")}
SCRIPTS["jp"] = packs["pc", BACKUP]


def archives(tag, script):
    yield script, SCRIPTS[tag]
    if tag == "pc":
        yield script.parent / BACKUP, SCRIPTS["jp"]
    for name in ("voice.ypf", "cg.ypf"):
        yield script.parent / name, packs["ann" if tag == "ann" else "pc", name]


def identify(value):
    path = Path(value.strip().strip('"')).resolve()
    require(path.exists(), f"找不到文件：{path.name}")
    if path.is_dir():
        path = (path / "pac" if (path / "pac" / SCRIPT).is_file() else path) / SCRIPT
    require(
        path.name.lower() in (SCRIPT, BACKUP, "voice.ypf", "cg.ypf"), "请选择剧本、语音或 CG 封包。"
    )
    script = path if path.name.lower() in (SCRIPT, BACKUP) else path.parent / SCRIPT
    if not script.exists() and (script.parent / BACKUP).is_file():
        script = script.parent / BACKUP
    require(script.is_file(), "同目录中找不到 ysbin.ypf。")
    size = script.stat().st_size
    candidates = [tag for tag, (n, _) in SCRIPTS.items() if n == size]
    require(candidates, "不支持这个剧本版本。")
    fingerprint = sha(script)
    tag = next((k for k in candidates if SCRIPTS[k][1] == fingerprint), None)
    require(tag and (script.name.lower() != BACKUP or tag == "jp"), "剧本内容与已知版本不符。")
    for file, (length, digest) in archives(tag, script):
        require(file.is_file(), f"识别为{EDITIONS[tag]}，缺少 {file.name}")
        require(file.stat().st_size == length, f"{file.name} 与{EDITIONS[tag]}不匹配。")
        if file != script and (file == path or file.name.lower() == BACKUP):
            require(sha(file) == digest, f"{file.name} 内容与已知版本不符。")
    return tag, str(script)


def sources(cfg):
    result = dict(pc="", ann="", pc_script="", jp_only=False)
    for field in ("pc", "ann"):
        value = cfg.get(field, "")
        if not value.strip():
            continue
        tag, name = identify(value)
        slot = "ann" if tag == "ann" else "pc"
        require(not result[slot], "同一代只能选择一套封包。")
        result[slot] = str(Path(name).parent)
        if slot == "pc":
            result.update(pc_script=Path(name).name, jp_only=tag == "jp")
    require(result["pc"] or result["ann"], "请先选择封包。")
    return result


def verify_sources(selected):
    for slot in ("pc", "ann"):
        if not selected[slot]:
            continue
        tag = "jp" if slot == "pc" and selected["jp_only"] else slot
        script = Path(selected[slot]) / (SCRIPT if slot == "ann" else selected["pc_script"])
        for path, (size, digest) in archives(tag, script):
            print("校验", EDITIONS[tag], path.name, flush=True)
            require(
                path.is_file() and path.stat().st_size == size and sha(path) == digest,
                "缺失或封包版本不符：" + str(path),
            )

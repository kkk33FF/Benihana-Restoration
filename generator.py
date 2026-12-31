from pathlib import Path
import os, sys, shutil, hashlib, json, tempfile
from compat import steamfiles, script_digest
from sources import sources, verify_sources

HERE = Path(__file__).resolve().parent
PRIVATE = Path(os.environ["LOCALAPPDATA"]) / "RedFlowerBuilder"


from installer import AA, original, switch, idle, sha, require


def check(cfg):
    steam = Path(cfg["steam"]).resolve()
    aa = steam / "Benihana_Data/StreamingAssets/aa"
    require((steam / "Benihana.exe").is_file(), "请选择含 Benihana.exe 的 Steam 目录。")
    cooked = aa / "StandaloneWindows64"
    if cfg.get("gallery", True):
        from event_grid import DIGEST

        scenes = list(cooked.glob("scenes-event_scenes_all_*.bundle"))
        require(
            len(scenes) == 1 and sha(scenes[0]) == DIGEST,
            "回想界面版本不匹配，请关闭回想扩展或选择原版目录。",
        )
    clean = original(aa)
    for name, digest in steamfiles.items():
        p = clean if name == "catalog.json" else cooked / name
        require(
            p.is_file() and sha(p) == digest,
            "Steam 文件缺失、版本不同或已打补丁，请选未修改的副本。" + name,
        )
    d = hashlib.sha256()
    for f in sorted(cooked.glob("advscripts*#*_assets*")):
        d.update(f.name.encode())
        d.update(bytes.fromhex(sha(f)))
    require(d.hexdigest() == script_digest, "Steam 剧本版本不匹配，已停止。")

    verify_sources(cfg)


def run(cfg, mode):
    require(cfg.get("steam"), "请先选择 Steam 游戏目录。")
    aa = Path(cfg["steam"]).resolve() / AA
    if mode == "restore":
        switch(aa)
        print("已恢复 Steam 原始索引，补丁资源已移除。", flush=True)
        return
    require(mode in ("build", "check"), "未知操作。")
    cfg.update(sources(cfg))
    check(cfg)
    print("输入校验通过", flush=True)
    if mode == "check":
        return
    idle()
    # Known source sets produce 1.50 / 0.72 GB of media. Allow headroom for tables and staging.
    reserve = 0.5 + (1.5 if cfg["pc"] else 0) + (1 if cfg["ann"] else 0)
    require(
        shutil.disk_usage(aa).free >= reserve * 1024**3,
        f"游戏所在盘剩余空间不足，需 {reserve:g} GiB。",
    )
    private = dict(
        gallery=cfg.get("gallery", True),
        pc=cfg["pc"],
        pc_script=cfg["pc_script"],
        jp_only=cfg["jp_only"],
        ann=cfg["ann"],
        steam=str(Path(cfg["steam"]).resolve()),
    )
    with tempfile.TemporaryDirectory(dir=aa, prefix="rf_build_") as tmp:
        cwd = Path(tmp)
        (cwd / "settings.json").write_text(json.dumps(private), "utf8")
        steps = {
            "extract": "读取剧本",
            "assets": "处理语音与画面",
            "build": "编排剧情与回想",
            "verify": "核对分支与返回路径",
            "stage": "校验资源索引",
        }
        for index, (script, title) in enumerate(steps.items(), 1):
            print(f"[{index}/6] {title}…", flush=True)
            import runpy

            old = Path.cwd()
            try:
                os.chdir(cwd)
                sys.argv[0] = script + ".py"
                if script == "stage":
                    sys.modules.pop("dual_catalog", None)
                runpy.run_module(script, run_name="__main__")
            finally:
                os.chdir(old)
        require(
            sha(cwd / "Game/Benihana_Data/StreamingAssets/aa/catalog.json")
            == sha(cwd / "catalog.ann5.json"),
            "输出校验失败",
        )
        print("[6/6] 备份索引并安装补丁…", flush=True)
        switch(aa, cwd / "Game" / AA, jp_only=cfg["jp_only"])
    print("补丁已安装。", flush=True)

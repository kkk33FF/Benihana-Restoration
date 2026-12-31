from formats import *
from compat import routes
import subprocess, shutil

base = Path.cwd()
cfg = json.loads(Path("settings.json").read_text("utf8"))
helper = Path(__file__).resolve().parent / "runtime" / "Reader.exe"
selected = {f"yst{i:05}.ybn" for ids, _ in routes for i in ids}
for tag, archive in [("pc", "ysbin.ypf"), ("org", "ysbin.ypf.org"), ("anniversary", "ysbin.ypf")]:
    if cfg.get("jp_only"):
        if tag == "pc":
            continue
        if tag == "org":
            archive = cfg["pc_script"]
    extra = tag == "anniversary"
    if not cfg["ann" if extra else "pc"]:
        continue
    names = (
        {f"yst{i:05}.ybn" for i in [134, 136, 137, *range(138, 145), 174, 175, 204]}
        if extra
        else selected
    )
    path = Path(cfg["ann" if extra else "pc"]) / archive
    folder = Path(tag)
    folder.mkdir(exist_ok=True)
    with path.open("rb") as f:
        for name, flag, a, b, c in directory(path):
            k = name.decode("ascii", "replace")
            if k not in names and k != "ysc.ybn":
                continue
            f.seek(c)
            v = f.read(b)
            v = zlib.decompress(v) if flag else v
            assert len(v) == a
            (folder / k).write_bytes(v)
    dst = Path(("cn" if tag == "pc" else tag) + "_json")
    dst.mkdir(exist_ok=True)
    with open(tag + ".params", "wb") as f:
        subprocess.run(
            [str(helper), tag], stdout=f, check=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
    for name in names:
        rows = []
        speaker = ""
        for line in Path(name[:-4] + ".rows").read_text("utf8").splitlines():
            kind, value = line.split(" ", 1)
            text = base64.b64decode(value).decode("utf8")
            if kind == "CharacterName":
                speaker = text
            elif kind == "Message":
                rows.append(dict(name=speaker, message=text))
                speaker = ""
        (dst / (name[:-4] + ".json")).write_text(json.dumps(rows), "utf8")
    print(tag, len(names))

import os, sys, traceback, json, subprocess, re
from installer import installed
from sources import identify, EDITIONS
from generator import Path, PRIVATE, HERE, run

if len(sys.argv) == 4 and sys.argv[1] == "--worker":
    cfg = json.loads(Path(sys.argv[2]).read_text("utf-8-sig"))
    with open(Path(sys.argv[2]).with_suffix(".log"), "w", encoding="utf8", buffering=1) as stream:
        sys.stdout = sys.stderr = stream
        try:
            run(cfg, sys.argv[3])
        except Exception as e:
            traceback.print_exc()
            print("未完成。", str(e))
            sys.exit(1)
    sys.exit(0)
import tkinter as tk
from tkinter import ttk, filedialog
from concurrent.futures import ThreadPoolExecutor


def detect():
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            home = Path(winreg.QueryValueEx(key, "SteamPath")[0])
        vdf = (home / "steamapps/libraryfolders.vdf").read_text("utf8")
        for lib in [home] + [
            Path(x.replace("\\\\", "\\")) for x in re.findall(r'"path"\s+"([^"]+)"', vdf)
        ]:
            mf = lib / "steamapps/appmanifest_2168530.acf"
            if mf.is_file():
                d = re.search(r'"installdir"\s+"([^"]+)"', mf.read_text("utf8"))[1]
                return str(lib / "steamapps/common" / d)
    except Exception:
        pass
    return ""


win = tk.Tk()
win.withdraw()
win.title("Benihana Restorer  2.6")
win.iconbitmap(str(HERE / "flower.ico"))
style = ttk.Style()
if "vista" in style.theme_names():
    style.theme_use("vista")
font = ("Microsoft YaHei UI", 10)
style.configure(".", font=font)
style.configure("Path.TButton", anchor="w", padding=(10, 7))

style.configure("TButton", padding=(10, 5))
style.configure("Hint.TLabel", foreground="#575757")
style.configure("Error.TLabel", foreground="#a32926")
PRIVATE.mkdir(parents=True, exist_ok=True)
prefs = PRIVATE / "desktop.json"
try:
    previous = json.loads(prefs.read_text("utf8"))
except (OSError, ValueError):
    previous = {}

root = ttk.Frame(win, padding=(18, 14))
root.pack(fill="both", expand=True)
root.columnconfigure(0, weight=1)

fields = {"steam": tk.StringVar(value=previous.get("steam", ""))}
for key in ("pc", "ann"):
    fields[key] = tk.StringVar()
pc_tag = "pc"
if not fields["steam"].get() or not (Path(fields["steam"].get()) / "Benihana.exe").is_file():
    fields["steam"].set(detect())
gallery = tk.BooleanVar(value=previous.get("gallery", True))
status = tk.StringVar()
adult = tk.BooleanVar(value=False)
active = None

pool = ThreadPoolExecutor(1)
busy = False
controls = []
record = None


def button(parent, title, action, **kwargs):
    b = ttk.Button(parent, text=title, command=action, **kwargs)
    controls.append(b)
    return b


def show(text="", error=False):
    status.set(text)
    feedback.configure(style="Error.TLabel" if error else "Hint.TLabel")


def working(on):
    global busy
    busy = on
    for widget in controls:
        widget.state(["disabled" if on else "!disabled"])
    if on:
        progress.grid()
        progress.start(15)
    else:
        progress.stop()
        progress.grid_remove()
        read_install()


def choose_game():
    folder = filedialog.askdirectory(parent=win, title="选择含 Benihana.exe 的目录", mustexist=True)
    if folder:
        fields["steam"].set(folder)
        read_install()
        show()


def add():
    value = filedialog.askopenfilename(
        parent=win, title="选择游戏封包", filetypes=[("YPF", "*.ypf *.ypf.org")]
    )
    if not value:
        return
    working(True)
    show("正在识别 " + Path(value).name)
    future = pool.submit(identify, value)

    def finish():
        global pc_tag
        if not future.done():
            win.after(80, finish)
            return
        try:
            tag, script = future.result()
            if tag != "ann":
                pc_tag = tag
            fields["ann" if tag == "ann" else "pc"].set(script)
            show("已识别" + EDITIONS[tag])
        except Exception as e:
            show(str(e), True)
        finally:
            working(False)

    finish()


def remove(key):
    fields[key].set("")
    refresh()
    show()


def start(mode):
    global record
    if busy:
        return
    config = {k: v.get() for k, v in fields.items()}
    if mode == "build" and not adult.get():
        show("请先确认已年满 18 周岁。", True)
        return
    config["gallery"] = gallery.get()
    try:
        prefs.write_text(json.dumps({"steam": config["steam"], "gallery": gallery.get()}), "utf8")
        task = PRIVATE / f"job-{os.getpid()}.json"
        task.write_text(json.dumps(config), "utf8")
        record = task.with_suffix(".log")
        record.write_text("", "utf8")
        cmd = [sys.executable, *([] if getattr(sys, "frozen", False) else [__file__])]
        job = subprocess.Popen(
            cmd + ["--worker", str(task), mode], creationflags=subprocess.CREATE_NO_WINDOW
        )
    except OSError as e:
        show(str(e), True)
        return
    working(True)
    show("正在处理…")

    def poll():
        code = job.poll()
        try:
            last = record.read_text("utf8", errors="replace").strip().splitlines()[-1]
        except (OSError, IndexError):
            last = ""
        if code is None:
            if last:
                show(last)
            win.after(350, poll)
        else:
            working(False)
            show(last or "任务未返回结果，请查看日志。", bool(code))

    poll()


def path_text(value, empty):
    if not value:
        return empty
    return value if len(value) <= 44 else value[:3] + "…" + value[-39:]


def auto_game():
    value = detect()
    if not value:
        show("没找到游戏，请点击左侧手动选择。", True)
        return
    fields["steam"].set(value)
    read_install()
    show()


def read_install():
    global active
    try:
        text, active = installed(fields["steam"].get())
    except OSError:
        text, active = "无法读取游戏目录", None
    current.configure(text=text)
    refresh()


def refresh():
    game.configure(text=path_text(fields["steam"].get(), "选择游戏安装目录…"))
    paths = [k for k in ("pc", "ann") if fields[k].get()]
    for i, (row, version, clear) in enumerate(rows):
        if i < len(paths):
            tag = paths[i]
            row.configure(text=path_text(fields[tag].get(), ""))
            version.configure(text=EDITIONS[pc_tag if tag == "pc" else tag])
            clear.configure(command=lambda k=tag: remove(k))
            clear.state(["!disabled"])
        else:
            row.configure(text="选择正版游戏封包…" if i == 0 else "添加另一套封包（可选）…")
            version.configure(text="")
            clear.state(["disabled"])
    selected = bool(paths and fields["steam"].get())
    install.state(["!disabled" if selected and adult.get() else "disabled"])
    uninstall_btn.state(["!disabled" if active is not None else "disabled"])


def licenses():
    if win.children.get("licenses"):
        win.children["licenses"].lift()
        return
    d = tk.Toplevel(win, name="licenses")
    d.title("许可声明")
    t = tk.Text(d, wrap="word")
    t.pack(fill="both", expand=True)
    for f in (HERE / "LICENSE", HERE / "THIRD_PARTY_NOTICES.txt"):
        t.insert("end", f.read_text("utf8") + "\n\n")
    t.configure(state="disabled")


menu = tk.Menu(win)
menu.add_command(label="许可声明", command=licenses)
menu.add_command(
    label="查看日志",
    command=lambda: os.startfile(record) if record and record.exists() else show("暂无日志"),
)
win.configure(menu=menu)


def uninstall():
    if uninstall_btn.cget("text") == "确认卸载":
        uninstall_btn.configure(text="卸载补丁")
        start("restore")
    else:
        uninstall_btn.configure(text="确认卸载")
        show("将删除生成的补丁并恢复原版。再次点击确认。")
        win.after(5000, cancel_uninstall)


def cancel_uninstall():
    if uninstall_btn.cget("text") == "确认卸载":
        uninstall_btn.configure(text="卸载补丁")
        if not busy:
            show()


header = ttk.Frame(root)
header.grid(row=0, column=0, sticky="ew", pady=(0, 15))
game = button(header, "", choose_game, style="Path.TButton", width=48)
game.pack(side="left", expand=True, fill="x")
button(header, "自动查找", auto_game, width=10).pack(side="left", padx=(8, 0))

files = ttk.LabelFrame(root, text="游戏封包", padding=(12, 10))
files.grid(row=1, column=0, sticky="ew")
files.columnconfigure(0, weight=1)
rows = []
for i in range(2):
    path = button(files, "", add, style="Path.TButton", width=47)
    path.grid(row=i, column=0, sticky="ew", pady=3)
    version = ttk.Label(files, width=11, anchor="center", cursor="hand2")
    version.grid(row=i, column=1, sticky="nsew", padx=5)
    version.bind("<Button-1>", lambda e: None if busy else add())
    clear = button(files, "移除", lambda: None, width=4)
    clear.grid(row=i, column=2, pady=3)
    rows.append((path, version, clear))
ttk.Label(files, text="当前安装", style="Hint.TLabel").grid(
    row=2, column=0, sticky="w", pady=(10, 3)
)
current = ttk.Label(files, width=42)
current.grid(row=2, column=0, columnspan=3, sticky="w", padx=(85, 0), pady=(10, 3))

options = ttk.Checkbutton(root, text="在回想中添加补全片段", variable=gallery)
options.grid(row=3, column=0, sticky="ew", pady=4)
confirm = ttk.Checkbutton(
    root, text="我已年满 18 周岁，同意安装成人内容", variable=adult, command=refresh
)
confirm.grid(row=4, column=0, sticky="ew", pady=4)
controls.extend([options, confirm])
ttk.Separator(root).grid(row=5, column=0, sticky="ew", pady=(12, 9))
actions = ttk.Frame(root)
actions.grid(row=6, column=0, sticky="ew")
uninstall_btn = button(actions, "卸载补丁", uninstall, width=10)
uninstall_btn.pack(side="left")
install = button(actions, "安装补丁", lambda: start("build"), width=10)
install.pack(side="right")
progress = ttk.Progressbar(root, mode="indeterminate")
progress.grid(row=7, column=0, sticky="ew")
root.rowconfigure(7, minsize=progress.winfo_reqheight())
progress.grid_remove()
feedback = ttk.Label(root, textvariable=status, width=1, anchor="w")
feedback.grid(row=8, column=0, sticky="ew")
read_install()
win.protocol("WM_DELETE_WINDOW", lambda: show("请等待当前操作完成。") if busy else win.destroy())
win.update_idletasks()
win.minsize(win.winfo_reqwidth(), win.winfo_reqheight())
win.deiconify()
win.mainloop()

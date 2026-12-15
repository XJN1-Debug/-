"""Tkinter desktop front end; all rendering occurs in a background thread."""
import copy
import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, simpledialog
from editor import DEFAULT, IMAGES, render

root = tk.Tk()
root.title("本地 FFmpeg 视频剪辑工具 v1.0")
root.geometry("990x760")
root.minsize(790, 600)
config = copy.deepcopy(DEFAULT)
base = Path.cwd()
events = queue.Queue()
busy = False

top = ttk.Frame(root, padding=12)
top.pack(fill="both", expand=True)
ttk.Label(top, text="FFmpeg 视频剪辑工作台", font=("Microsoft YaHei UI", 18, "bold")).pack(anchor="w")
ttk.Label(top, text="先添加素材，按顺序编辑片段；再设置导出参数。所有素材保留在本地。").pack(anchor="w", pady=(2, 10))
buttons = ttk.Frame(top)
buttons.pack(fill="x")
clips = tk.Listbox(top, height=8, exportselection=False, selectmode="browse")
clips.pack(fill="x", pady=5)
settings = ttk.LabelFrame(top, text="项目配置（JSON，可修改高级参数）", padding=6)
settings.pack(fill="both", expand=True, pady=5)
ttk.Label(settings, text="resolution: 1080p / 4k ｜ transition: fade / none / wipeleft / slideleft ｜ subtitles: auto / manual / none").pack(anchor="w")
ttk.Label(settings, text="tts: windows（离线）/ edge（联网发送文案）｜ output: 输出路径 ｜ overwrite: 是否覆盖").pack(anchor="w")
body = tk.Text(settings, height=14, wrap="none", undo=True)
body.pack(fill="both", expand=True)
bottom = ttk.Frame(top)
bottom.pack(fill="x", pady=4)
status = tk.StringVar(value="就绪")
ttk.Label(top, textvariable=status, wraplength=940).pack(anchor="w")
logbox = tk.Text(top, height=5, state="disabled", wrap="word")
logbox.pack(fill="x")


def refresh():
    clips.delete(0, "end")
    for i, c in enumerate(config["clips"]):
        name = Path(c["path"]).name
        d = c.get("duration")
        voice = " | 口播/配音" if c.get("narration") or c.get("voice_file") else ""
        clips.insert("end", f"{i+1:02d}  {name} | 起点 {c.get('start', 0)}s | 时长 {d if d is not None else '剩余全部'}{voice}")
    body.delete("1.0", "end")
    body.insert("1.0", json.dumps({k:v for k,v in config.items() if k != "clips"},
                                  ensure_ascii=False, indent=2))


def collect():
    params = json.loads(body.get("1.0", "end"))
    if not isinstance(params, dict) or "clips" in params:
        raise ValueError("高级配置必须是 JSON 对象，片段请使用上方列表编辑。")
    return {**DEFAULT, **params, "clips": config["clips"]}


def sync():
    config.update(collect())


def selected():
    sel = clips.curselection()
    return sel[0] if sel else None


def action(fn):
    def wrapper():
        if busy:
            return
        try:
            fn()
        except Exception as e:
            messagebox.showerror("操作失败", str(e))
    return wrapper


@action
def add():
    sync()
    paths = filedialog.askopenfilenames(title="添加视频或图片", filetypes=[
        ("视频和图片", "*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.jpg *.jpeg *.png *.bmp"),
        ("所有文件", "*.*")])
    for p in paths:
        config["clips"].append({"path": p, "start": 0,
                                "duration": 3 if Path(p).suffix.lower() in IMAGES else None,
                                "narration": "", "voice_file": ""})
    refresh()


@action
def edit():
    sync()
    i = selected()
    if i is None:
        return
    c = config["clips"][i]
    dlg = tk.Toplevel(root)
    dlg.title("编辑片段")
    dlg.transient(root)
    dlg.grab_set()
    f = ttk.Frame(dlg, padding=12)
    f.pack(fill="both", expand=True)
    ttk.Label(f, text=c["path"], wraplength=520).pack(anchor="w")
    entries = {}
    for key, label in [("start", "起始秒数（图片填0）"), ("duration", "持续秒数（留空=视频剩余全部/图片3秒）"), ("voice_file", "录音文件路径（可空；优先于文案）")]:
        ttk.Label(f, text=label).pack(anchor="w")
        v = tk.StringVar(value="" if c.get(key) is None else str(c.get(key, "")))
        ttk.Entry(f, textvariable=v, width=65).pack(fill="x", pady=3)
        entries[key] = v
    ttk.Button(f, text="选择录音", command=lambda: (
        (lambda p: entries["voice_file"].set(p) if p else None)(filedialog.askopenfilename(parent=dlg)))).pack(anchor="w")
    ttk.Label(f, text="口播文案（图片会自动延长以容纳配音）").pack(anchor="w")
    t = tk.Text(f, height=6, width=65)
    t.pack(fill="both", expand=True)
    t.insert("1.0", c.get("narration", ""))
    def save():
        try:
            st = float(entries["start"].get() or 0)
            dur = float(entries["duration"].get()) if entries["duration"].get().strip() else None
            if st < 0 or (dur is not None and dur <= 0):
                raise ValueError("时间必须为正数或0起点")
            c.update(start=st, duration=dur, voice_file=entries["voice_file"].get(),
                     narration=t.get("1.0", "end").strip())
            dlg.destroy()
            refresh()
            clips.selection_set(i)
        except Exception as e:
            messagebox.showerror("参数错误", str(e), parent=dlg)
    ttk.Button(f, text="保存片段", command=save).pack(pady=6)


def move(delta):
    sync()
    i = selected()
    if i is None or not 0 <= i+delta < len(config["clips"]):
        return
    a = config["clips"]
    a[i], a[i+delta] = a[i+delta], a[i]
    refresh()
    clips.selection_set(i+delta)


@action
def remove():
    sync()
    i = selected()
    if i is not None:
        config["clips"].pop(i)
        refresh()


def choose_setting(key, save=False):
    sync()
    p = filedialog.asksaveasfilename(defaultextension=".mp4", filetypes=[("MP4", "*.mp4")]) if save else filedialog.askopenfilename()
    if p:
        config[key] = p
    refresh()


@action
def open_project():
    global config, base
    p = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
    if not p:
        return
    loaded = json.loads(Path(p).read_text(encoding="utf-8-sig"))
    config = {**copy.deepcopy(DEFAULT), **loaded}
    base = Path(p).resolve().parent
    refresh()


@action
def save_project():
    p = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
    if not p:
        return
    cfg = copy.deepcopy(collect())
    # Resolve paths to preserve their meaning even when saving in another folder.
    for c in cfg["clips"]:
        for k in ("path", "voice_file"):
            if c.get(k):
                c[k] = str((base / c[k]).resolve())
    for k in ("output", "music", "subtitle_file"):
        if cfg.get(k):
            cfg[k] = str((base / cfg[k]).resolve())
    Path(p).write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    status.set("已保存 " + p)


@action
def start():
    global busy
    cfg = copy.deepcopy(collect())
    if cfg["tts"] == "edge" and any(c.get("narration") and not c.get("voice_file") for c in cfg["clips"]):
        if not messagebox.askyesno("联网配音", "Edge 配音会将口播文案发送至在线服务，是否继续？"):
            return
    busy = True
    export_button.configure(state="disabled")
    status.set("正在渲染……")
    def worker():
        try:
            out = render(cfg, base, lambda s: events.put(("log", s)))
            events.put(("done", str(out)))
        except Exception as e:
            events.put(("error", str(e)))
    threading.Thread(target=worker, daemon=True).start()


def poll():
    global busy
    while True:
        try:
            kind, msg = events.get_nowait()
        except queue.Empty:
            break
        status.set(msg)
        logbox.configure(state="normal")
        logbox.insert("end", msg + "\n")
        logbox.see("end")
        logbox.configure(state="disabled")
        if kind != "log":
            busy = False
            export_button.configure(state="normal")
            if kind == "error":
                messagebox.showerror("渲染失败", msg)
            else:
                messagebox.showinfo("导出完成", msg)
    root.after(150, poll)


for label, fn in [("添加素材", add), ("编辑片段", edit), ("上移", action(lambda: move(-1))),
                  ("下移", action(lambda: move(1))), ("删除", remove),
                  ("打开项目", open_project), ("保存项目", save_project)]:
    ttk.Button(buttons, text=label, command=fn).pack(side="left", padx=3)
clips.bind("<Double-Button-1>", lambda e: edit())
for label, key, save in [("选择背景音乐", "music", False), ("选择字幕文件", "subtitle_file", False),
                         ("选择输出文件", "output", True)]:
    ttk.Button(bottom, text=label, command=action(lambda k=key, s=save: choose_setting(k, s))).pack(side="left", padx=4)
export_button = ttk.Button(bottom, text="开始剪辑 / 导出", command=start)
export_button.pack(side="right", padx=4)
refresh()
poll()
root.mainloop()

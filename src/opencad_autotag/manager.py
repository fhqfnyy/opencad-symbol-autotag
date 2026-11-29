"""Small local Chinese GUI. Changes only configuration, never the drawing."""
from pathlib import Path
import re
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from .config import load_config, save_config


def manage(config_path):
    config_path = Path(config_path).resolve()
    data = load_config(config_path)
    rows = data["items"]
    flag = config_path.parent / "paused.flag"
    app = tk.Tk()
    app.title("OpenCAD 符号自动编号")
    app.geometry("820x570")
    status, query, prefix = tk.StringVar(), tk.StringVar(), tk.StringVar()

    def refresh():
        status.set("已暂停" if flag.exists() else "已启用：放置命令结束后自动编号")

    def enable():
        flag.unlink(missing_ok=True)
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        subprocess.Popen([sys.executable, "-m", "opencad_autotag", "--config", str(config_path), "run"], **options)
        refresh()

    def pause():
        flag.write_text("paused\n", encoding="utf-8")
        refresh()

    bar = ttk.Frame(app, padding=10)
    bar.pack(fill="x")
    ttk.Label(bar, textvariable=status).pack(side="left")
    ttk.Button(bar, text="启用", command=enable).pack(side="right")
    ttk.Button(bar, text="暂停", command=pause).pack(side="right")
    ttk.Label(app, text="搜索中文、英文名称或前缀。修改前缀仅影响之后插入的元件。").pack(anchor="w", padx=10)
    ttk.Entry(app, textvariable=query).pack(fill="x", padx=10, pady=8)
    tree = ttk.Treeview(app, columns=("name", "block", "prefix"), show="headings", selectmode="extended")
    for column, label, width in [("name", "元件名称", 280), ("block", "图块名称", 360), ("prefix", "前缀", 100)]:
        tree.heading(column, text=label)
        tree.column(column, width=width)
    scroll = ttk.Scrollbar(app, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tree.pack(expand=True, fill="both", padx=10)

    def render(*_):
        tree.delete(*tree.get_children())
        needle = query.get().casefold()
        for index, row in enumerate(rows):
            name = row.get("name", row["block"])
            if needle in (name + " " + row["block"] + " " + row["prefix"]).casefold():
                tree.insert("", tk.END, iid=str(index), values=(name, row["block"], row["prefix"]))

    def select(*_):
        chosen = tree.selection()
        if chosen:
            prefix.set(rows[int(chosen[0])]["prefix"])

    def save():
        value = prefix.get().strip().upper()
        chosen = tree.selection()
        if not chosen:
            return
        if not re.fullmatch("[A-Z]{1,12}", value):
            messagebox.showerror("前缀格式", "请输入1至12个英文字母，例如 M、KM、P。")
            return
        try:
            fresh = load_config(config_path)
            mapping = {row["block"].casefold(): row for row in fresh["items"]}
            for index in chosen:
                row = rows[int(index)]
                mapping[row["block"].casefold()]["prefix"] = value
            save_config(config_path, fresh)
            for index in chosen:
                rows[int(index)]["prefix"] = value
            render()
        except (OSError, ValueError, KeyError) as error:
            messagebox.showerror("保存失败", str(error))

    bottom = ttk.Frame(app, padding=10)
    bottom.pack(fill="x")
    ttk.Label(bottom, text="新前缀").pack(side="left")
    ttk.Entry(bottom, textvariable=prefix, width=14).pack(side="left", padx=8)
    ttk.Button(bottom, text="保存选中元件的前缀", command=save).pack(side="left")
    tree.bind("<<TreeviewSelect>>", select)
    query.trace_add("write", render)
    refresh()
    render()
    app.mainloop()

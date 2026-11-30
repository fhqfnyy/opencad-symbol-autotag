"""Offline Windows installer. No drawings are opened or modified."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import zipfile

VERSION = "0.2.5"


def digest(path):
    with Path(path).open("rb") as stream:
        result = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""): result.update(chunk)
        return result.hexdigest()


def safe_target(root, member):
    root = Path(root).resolve()
    # ZIP names are slash-separated; reject Windows drive and UNC paths too.
    if "\\" in member or ":" in member or member.startswith("/"):
        raise ValueError("Unsafe archive path: " + member)
    target = (root / member).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Unsafe archive path: " + member)
    return target


def verify_payload(root):
    manifest = json.loads((root / "payload.json").read_text(encoding="utf-8"))
    for name, expected in manifest["sha256"].items():
        if digest(safe_target(root, name)) != expected:
            raise ValueError("安装文件校验失败：" + name)
    for library in manifest["libraries"]:
        with zipfile.ZipFile(root / library["archive"]) as archive:
            if archive.testzip():
                raise ValueError("图库压缩包损坏")
            for name in archive.namelist():
                safe_target(root, name)
    return manifest


def running_opencad():
    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                    ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                    ("parent", wintypes.DWORD), ("priority", wintypes.LONG),
                    ("flags", wintypes.DWORD), ("exe", wintypes.WCHAR * 260)]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = kernel.CreateToolhelp32Snapshot(2, 0)
    if snap == ctypes.c_void_p(-1).value:
        raise OSError("无法检查运行中的 OpenCAD")
    found = []
    try:
        entry = Entry(); entry.dwSize = ctypes.sizeof(entry)
        more = kernel.Process32FirstW(snap, ctypes.byref(entry))
        while more:
            if entry.exe.casefold() == "opencadstudio.exe": found.append(entry.pid)
            more = kernel.Process32NextW(snap, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snap)
    return found


def existing_rows(settings, library_root):
    config = settings / "plugins/fhqfnyy.symbol_library/library.json"
    if not config.is_file(): return None
    try:
        rows = json.loads(config.read_text(encoding="utf-8"))["symbols"]
        if len(rows) != 9324: return None
        for row in rows:
            if not Path(row["file"]).resolve().is_relative_to(library_root.resolve()): return None
            if not Path(row["file"]).is_file() or not Path(row["preview"]).is_file(): return None
        return rows
    except (OSError, ValueError, KeyError, TypeError):
        return None


def create_shortcut(shortcut, pythonw, command_args, working_dir):
    # Literal single-quoted PowerShell strings; never interpolate shell code
    # from paths. Inline execution needs no downloaded-script policy changes.
    def literal(value): return "'" + str(value).replace("'", "''") + "'"
    script = ("$s=New-Object -ComObject WScript.Shell; $l=$s.CreateShortcut(" + literal(shortcut) + ");"
              "$l.TargetPath=" + literal(pythonw) + ";$l.Arguments=" + literal(command_args) + ";"
              "$l.WorkingDirectory=" + literal(working_dir) + ";$l.WindowStyle=7;"
              "$l.Description='OpenCAD Chinese symbol automatic identifiers';$l.Save()")
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", script], check=True, creationflags=0x08000000)


def copy_runtime(source, destination):
    # A previous observer can still be using identical Python DLLs. Reuse
    # those files rather than trying to overwrite loaded Windows modules.
    for file in source.rglob("*"):
        if not file.is_file(): continue
        target = destination / file.relative_to(source)
        if target.is_file() and digest(target) == digest(file): continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, target)


def unpack_libraries(root, manifest, library_root, data_root):
    manifests = []
    # Preflight every destination before changing any existing library file.
    for library in manifest["libraries"]:
        with zipfile.ZipFile(root / library["archive"]) as archive:
            for entry in archive.infolist():
                if entry.is_dir() or not entry.filename.startswith("图形库/"): continue
                target = safe_target(library_root, entry.filename[len("图形库/"):])
                if target.exists() and digest(target) != hashlib.sha256(archive.read(entry)).hexdigest():
                    raise ValueError("保留现有不同版本的图块，请选择空的图库目录：" + str(target))
    for library in manifest["libraries"]:
        catalog = data_root / "catalogs" / library["kind"]
        with zipfile.ZipFile(root / library["archive"]) as archive:
            for entry in archive.infolist():
                if entry.is_dir(): continue
                name = entry.filename
                target = (safe_target(library_root, name[len("图形库/"):]) if name.startswith("图形库/")
                          else safe_target(catalog, name))
                if name.startswith("图形库/") and target.exists(): continue
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(entry))
        metadata = json.loads((catalog / "manifest.json").read_text(encoding="utf-8"))
        for row in metadata["symbols"]:
            row["file"] = str(safe_target(library_root, row["file"][len("图形库/"):]))
            row["preview"] = str(safe_target(catalog, row["preview"]))
        local_manifest = catalog / "installed-manifest.json"
        local_manifest.write_text(json.dumps(metadata, ensure_ascii=False), encoding="utf-8")
        manifests.append(local_manifest)
    return manifests


def install(args):
    if os.name != "nt": raise RuntimeError("此包仅适用于 Windows x64。")
    root = Path(__file__).resolve().parent
    manifest = verify_payload(root)
    host = args.host_dir.resolve()
    executable = host / "OpenCADStudio.exe"
    if not executable.is_file(): raise ValueError("未找到 OpenCAD，请使用 --host-dir 指定安装目录。")
    version = subprocess.run([str(executable), "--version"], capture_output=True, text=True,
                             encoding="utf-8", creationflags=0x08000000, timeout=30)
    if not re.search(r"OpenCADStudio 2026\.47(?:\s|$)", version.stdout):
        raise ValueError("本兼容包适用于 OpenCAD 2026.47；保留当前其他版本，未执行替换。")
    print("已校验安装包；符号总数：9324", flush=True)
    print("OpenCAD：", host, "\n图库：", args.library_dir, flush=True)
    if args.dry_run:
        print("检查通过，未修改任何安装文件。", flush=True)
        return
    if running_opencad(): raise RuntimeError("请先保存图纸并关闭所有 OpenCAD 窗口，再运行一键安装。")
    # Detect a protected Program Files directory before updating user configuration.
    probe = host / (".opencad-install-probe-" + str(os.getpid()))
    with probe.open("xb") as stream: stream.write(b"write check")
    probe.unlink()
    settings, data_root = args.settings_dir.resolve(), args.data_dir.resolve()
    destination = settings / "plugins/fhqfnyy.symbol_library"
    backup = data_root / "backups" / time.strftime("%Y%m%d_%H%M%S")
    backup.mkdir(parents=True, exist_ok=False)
    if destination.exists(): shutil.copytree(destination, backup / "plugin")
    (backup / "host").mkdir()
    for item in (root / "host").iterdir():
        previous = host / item.name
        if previous.is_file(): shutil.copy2(previous, backup / "host" / item.name)
    rows = existing_rows(settings, args.library_dir)
    # Install the private interpreter permanently; paths never point into the download folder.
    interpreter = data_root / "runtime/python"
    copy_runtime(root / "python", interpreter)
    destination.mkdir(parents=True, exist_ok=True)
    if rows is None:
        manifests = unpack_libraries(root, manifest, args.library_dir, data_root)
        spec = importlib.util.spec_from_file_location("native_installer", root / "native/install.py")
        native = importlib.util.module_from_spec(spec); spec.loader.exec_module(native)
        rows = native.collect(manifests, destination)
    else:
        print("复用现有图库和文字符号规则。", flush=True)
    for name in ["plugin.toml", "bridge.py", "opencad_symbol_library.dll"]:
        shutil.copy2(root / "native" / name, destination / name)
    shutil.copytree(root / "native/python", destination / "python", dirs_exist_ok=True)
    pth = interpreter / "python312._pth"
    original_pth = (root / "python/python312._pth").read_text(encoding="utf-8")
    pth.write_text(original_pth.rstrip() + "\n" + str(destination / "python") + "\n", encoding="utf-8")
    config = {"symbols": rows, "python": str(interpreter / "python.exe"), "bridge": str(destination / "bridge.py")}
    temporary = destination / "library.installing.json"
    temporary.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, destination / "library.json")
    for item in (root / "host").iterdir(): shutil.copy2(item, host / item.name)
    rules = data_root / "observer/rules.json"; rules.parent.mkdir(parents=True, exist_ok=True)
    rules.write_text(json.dumps({"version":1,"items":[{k:r[k] for k in ("block","prefix","tag")} for r in rows],
                                 "poll_interval":.6,"excluded_roots":[str(args.library_dir.resolve())]}, ensure_ascii=False), encoding="utf-8")
    startup = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup"
    legacy = startup / "OpenCAD符号自动编号.lnk"
    shortcut = startup / "OpenCAD Symbol AutoTag.lnk"
    if not args.no_startup and not legacy.exists():
        startup.mkdir(parents=True, exist_ok=True)
        if shortcut.exists(): shutil.copy2(shortcut, backup / "observer-startup.lnk")
        command_args = subprocess.list2cmdline(["-m", "opencad_autotag", "--config", str(rules), "run"])
        create_shortcut(shortcut, interpreter / "pythonw.exe", command_args, destination)
        subprocess.Popen([str(interpreter / "pythonw.exe"), "-m", "opencad_autotag", "--config", str(rules), "run"],
                         creationflags=0x08000000)
    receipt = {"version":VERSION,"host":str(host),"plugin":str(destination),"library":str(args.library_dir),
               "backup":str(backup),"count":len(rows),"observer":"existing legacy service retained" if legacy.exists() else str(rules)}
    (data_root / "installation.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding="utf-8")
    print("安装完成。打开 OpenCAD，点击“中文专业符号图库 → 树形图库”。\n备份：" + str(backup), flush=True)


def main():
    parser = argparse.ArgumentParser(description="OpenCAD 中文图库完整安装包 0.2.5")
    default_host = Path(r"D:\Program Files\Open CAD Studio")
    if not (default_host / "OpenCADStudio.exe").is_file(): default_host = Path(os.environ.get("ProgramFiles",r"C:\Program Files")) / "Open CAD Studio"
    default_data = Path(os.environ.get("LOCALAPPDATA",str(Path.home()))) / "OpenCADSymbolLibrary"
    preferred = Path(r"H:\常用软件\CAD\OPENCAD\图形库")
    parser.add_argument("--host-dir",type=Path,default=default_host)
    parser.add_argument("--library-dir",type=Path,default=preferred if preferred.parent.exists() else default_data / "图形库")
    parser.add_argument("--settings-dir",type=Path,default=Path(os.environ.get("APPDATA",str(Path.home()))) / "OpenCADStudio")
    parser.add_argument("--data-dir",type=Path,default=default_data)
    parser.add_argument("--dry-run",action="store_true",help="仅校验安装包和主程序版本，不写入")
    parser.add_argument("--no-startup",action="store_true",help="不新增或启动登录自动编号服务")
    args = parser.parse_args()
    try: install(args)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as error:
        parser.exit(1,"安装未完成："+str(error)+"\n如无写入权限，请以管理员身份运行；原图纸不会被修改。\n")


if __name__ == "__main__": main()

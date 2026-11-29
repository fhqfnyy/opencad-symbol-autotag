"""Windowless insert bridge launched only by the native OpenCAD plugin runner."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import sys


def parent_pid(pid):
    from ctypes import wintypes
    class BasicInfo(ctypes.Structure):
        _fields_ = [("reserved1", ctypes.c_void_p), ("peb", ctypes.c_void_p),
                    ("reserved2", ctypes.c_void_p * 2), ("pid", ctypes.c_size_t), ("parent", ctypes.c_size_t)]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    process = kernel.OpenProcess(0x1000, False, pid)
    if not process:
        raise RuntimeError("无法确认 OpenCAD 插件所属进程。")
    try:
        info = BasicInfo()
        query = ctypes.WinDLL("ntdll").NtQueryInformationProcess
        query.argtypes = [wintypes.HANDLE, wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG, ctypes.c_void_p]
        if query(process, 0, ctypes.byref(info), ctypes.sizeof(info), None) != 0:
            raise RuntimeError("无法确认 OpenCAD 主进程。")
        return info.parent
    finally:
        kernel.CloseHandle(process)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--block", required=True)
    parser.add_argument("--document-id", type=int, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).parent / "python"))
    from opencad_autotag.insertion import connect_host, begin_insert
    config = json.loads(args.config.read_text(encoding="utf-8"))
    row = next(s for s in config["symbols"] if s["block"] == args.block)
    host, state = connect_host(parent_pid(os.getppid()))
    target = args.document_id
    if state.get("document_id") != target:
        raise RuntimeError("当前图纸已切换，请在目标图纸中重新点击插入。")
    if state.get("command") or state.get("modal") or state.get("block_editor") or state.get("read_only"):
        raise RuntimeError("请先结束当前命令或对话框，并使用可编辑图纸。")
    begin_insert(host, target, row)
    print("已选中 " + row["name"] + "，在绘图区点击放置，Esc取消。")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(str(error))
        sys.exit(1)

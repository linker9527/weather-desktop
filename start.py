# -*- coding: utf-8 -*-
"""weather-desktop 启动器：以无控制台方式拉起 weather_bar.py。

双击本文件即可启动；右键菜单「开机自启动」也会创建指向本文件的快捷方式。
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "weather_bar.py")


def find_pythonw():
    candidates = []
    exe = sys.executable
    if exe:
        candidates.append(os.path.join(os.path.dirname(exe), "pythonw.exe"))
        if exe.lower().endswith("pythonw.exe"):
            candidates.insert(0, exe)
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        for ver in ("Python314", "Python313", "Python312", "Python311", "Python310"):
            candidates.append(os.path.join(local, "Programs", "Python", ver, "pythonw.exe"))
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return "pythonw.exe"


if __name__ == "__main__":
    subprocess.Popen(
        [find_pythonw(), TARGET],
        cwd=HERE,
        creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        close_fds=True,
    )

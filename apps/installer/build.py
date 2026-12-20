# -*- coding: utf-8 -*-
"""
Windows에서 실행: 프로그램마다 PyInstaller로 폴더형 exe를 만들고, Inno Setup으로 설치 파일을 만든다.
  python installer/build.py            (apps 폴더에서)
결과: ../out/<앱>_Setup.exe, ../out/notes.md
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APPS_DIR = os.path.dirname(HERE)
ROOT = os.path.dirname(APPS_DIR)
DIST = os.path.join(ROOT, "dist")
WORK = os.path.join(ROOT, "build")
OUT = os.path.join(ROOT, "out")


def version_of(script):
    src = open(os.path.join(APPS_DIR, script), encoding="utf-8").read()
    m = re.search(r'^VERSION\s*=\s*"([\d.]+)"', src, re.M)
    if not m:
        sys.exit(f"{script}에 VERSION이 없어요")
    return m.group(1)


def version_file(app, ver):
    nums = (ver.split(".") + ["0"] * 4)[:4]
    t = ", ".join(nums)
    path = os.path.join(WORK, f"{app['name']}_version.txt")
    os.makedirs(WORK, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({t}), prodvers=({t}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('041204B0', [
    StringStruct('CompanyName', 'Caretbio Inc.'),
    StringStruct('FileDescription', '{app['name']} - {app['desc']}'),
    StringStruct('FileVersion', '{ver}'),
    StringStruct('InternalName', '{app['name']}'),
    StringStruct('LegalCopyright', '(c) 2026 caretsoft (Caretbio Inc.)'),
    StringStruct('OriginalFilename', '{app['name']}.exe'),
    StringStruct('ProductName', '{app['name']}'),
    StringStruct('ProductVersion', '{ver}')])]),
    VarFileInfo([VarStruct('Translation', [0x0412, 1200])])])
""")
    return path


# 탐색기 오른쪽 클릭 메뉴 (압축 프로그램용): 압축파일엔 '풀기', 모든 파일·폴더엔 '압축하기'
ARCHIVE_EXTS = [".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".cab", ".iso", ".zipx", ".001"]


def context_menu(app):
    exe = "{app}\\" + app["name"] + ".exe"
    n = app["name"]
    lines = []

    def verb(base, key, text, args):
        sub = f"Software\\Classes\\{base}\\shell\\{n}.{key}"
        flags = "Tasks: contextmenu; Flags: uninsdeletekey"
        lines.append(f'Root: HKCU; Subkey: "{sub}"; ValueType: string; ValueName: "MUIVerb"; ValueData: "{text}"; {flags}')
        lines.append(f'Root: HKCU; Subkey: "{sub}"; ValueType: string; ValueName: "Icon"; ValueData: "{exe}"; {flags}')
        lines.append(f'Root: HKCU; Subkey: "{sub}\\command"; ValueType: string; ValueName: ""; '
                     f'ValueData: """{exe}"" {args} ""%1"""; {flags}')
    for ext in ARCHIVE_EXTS:
        base = f"SystemFileAssociations\\{ext}"
        verb(base, "smart", f"{n}로 풀기 (알아서)", "--extract-smart")
        verb(base, "here", f"{n}: 여기에 풀기", "--extract-here")
        verb(base, "open", f"{n}로 열기", "--open")
    verb("*", "compress", f"{n}로 압축하기", "--compress")
    verb("Directory", "compress", f"{n}로 압축하기", "--compress")
    path = os.path.join(WORK, f"{n}_context.iss")
    os.makedirs(WORK, exist_ok=True)
    open(path, "w", encoding="utf-8-sig").write("\n".join(lines) + "\n")
    return path


def iscc():
    for p in (os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Inno Setup 6", "ISCC.exe"),
              os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Inno Setup 6", "ISCC.exe"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe")):
        if os.path.exists(p):
            return p
    found = shutil.which("iscc")
    if found:
        return found
    sys.exit("Inno Setup(ISCC.exe)을 찾지 못했어요")


def run(cmd, cwd=None):
    print(">", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def main():
    cfg = json.load(open(os.path.join(HERE, "apps.json"), encoding="utf-8"))
    only = set(sys.argv[1:])
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    notes = ["## caretsoft 프로그램 설치 파일", "", "| 프로그램 | 버전 | 크기 | SHA-256 |", "|---|---|---|---|"]
    compiler = iscc()
    for app in cfg["apps"]:
        if only and app["name"] not in only:
            continue
        ver = version_of(app["script"])
        name = app["name"]
        print(f"\n===== {name} {ver} =====", flush=True)
        run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--noconsole",
             "--name", name, "--icon", os.path.join(APPS_DIR, app["icon"]),
             "--add-data", os.path.join(APPS_DIR, "banners") + os.pathsep + "banners",
             "--paths", APPS_DIR,
             "--version-file", version_file(app, ver),
             "--distpath", DIST, "--workpath", os.path.join(WORK, name), "--specpath", os.path.join(WORK, name),
             *[a.replace("{APPS}", APPS_DIR).replace("{SEP}", os.pathsep) for a in app.get("pyinstaller", [])],
             os.path.join(APPS_DIR, app["script"])], cwd=APPS_DIR)
        exe = os.path.join(DIST, name, f"{name}.exe")
        if not os.path.exists(exe):
            sys.exit(f"{exe}가 만들어지지 않았어요")
        run([compiler, "/Qp",
             f"/DAppName={name}", f"/DAppVer={ver}", f"/DAppGuid={app['guid']}", f"/DAppDesc={app['desc']}",
             f"/DIcon={os.path.join(APPS_DIR, app['icon'])}", f"/DSendTo={'1' if app['sendto'] else '0'}",
             f"/DAutoStart={'1' if app['autostart'] else '0'}", f"/DDistDir={os.path.join(DIST, name)}",
             f"/DOutDir={OUT}", *([f"/DCtxFile={context_menu(app)}"] if app.get("contextmenu") else []),
             os.path.join(HERE, "app.iss")])
        setup = os.path.join(OUT, f"{name}_Setup.exe")
        data = open(setup, "rb").read()
        mb = len(data) / 1024 / 1024
        notes.append(f"| {name} | {ver} | {mb:.1f}MB | `{hashlib.sha256(data).hexdigest()}` |")
        print(f"{name}_Setup.exe  {mb:.1f}MB", flush=True)
    notes += ["", "받는 곳: https://caretsoft.co.kr · 문의 cs@caretbio.com"]
    open(os.path.join(OUT, "notes.md"), "w", encoding="utf-8").write("\n".join(notes) + "\n")
    print("\n".join(notes))


if __name__ == "__main__":
    main()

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


# 탐색기 오른쪽 클릭 메뉴 · 연결 프로그램 등록. 프로그램별 설정은 apps.json의 "assoc".
#   exts: 연결할 확장자, verbs: 그 확장자 메뉴 [키, 글자, 인자], all_verbs: 모든 파일, dir_verbs: 폴더
#   progid: 파일 종류 이름, app_desc: 기본 앱 목록 설명, default_text: 설치 끝 '기본 앱 설정' 문구
ARCHIVE_EXTS = [".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".cab", ".iso", ".zipx", ".001"]


def context_menu(app):
    exe = "{app}\\" + app["name"] + ".exe"
    n = app["name"]
    ko = app.get("name_ko") or n
    asc = app.get("assoc") or {}
    exts = asc.get("exts") or ARCHIVE_EXTS
    lines = []

    def verb(base, key, text, args):
        sub = f"Software\\Classes\\{base}\\shell\\{n}.{key}"
        flags = "Tasks: contextmenu; Flags: uninsdeletekey"
        lines.append(f'Root: HKCU; Subkey: "{sub}"; ValueType: string; ValueName: "MUIVerb"; ValueData: "{text}"; {flags}')
        lines.append(f'Root: HKCU; Subkey: "{sub}"; ValueType: string; ValueName: "Icon"; ValueData: "{exe}"; {flags}')
        lines.append(f'Root: HKCU; Subkey: "{sub}\\command"; ValueType: string; ValueName: ""; '
                     f'ValueData: """{exe}"" {args} ""%1"""; {flags}')
    for ext in exts:
        for key, text, args in asc.get("verbs", []):
            verb(f"SystemFileAssociations\\{ext}", key, text, args)
    for key, text, args in asc.get("all_verbs", []):
        verb("*", key, text, args)
    for key, text, args in asc.get("dir_verbs", []):
        verb("Directory", key, text, args)

    # '연결 프로그램'과 Windows '기본 앱' 목록에 나오게 등록한다.
    # Windows 10·11은 프로그램이 몰래 기본 앱을 바꾸지 못하게 막아 두었으므로(UserChoice 보호),
    # 등록만 하고 설치 끝에 '기본 앱' 설정 화면을 열어 사용자가 고르게 한다.
    # 단, 아무 프로그램도 연결되지 않은 확장자는 바로 이 프로그램으로 연다(NoHandler 검사).
    pid = f"{n}.{asc.get('progid_key', 'Archive')}"
    cap = f"Software\\caretsoft\\{n}\\Capabilities"
    a = "Flags: uninsdeletekey"
    lines.append(f'Root: HKCU; Subkey: "Software\\Classes\\{pid}"; ValueType: string; ValueName: ""; ValueData: "{asc.get("progid", "압축 파일")} ({ko})"; {a}')
    lines.append(f'Root: HKCU; Subkey: "Software\\Classes\\{pid}\\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{exe},0"; {a}')
    lines.append(f'Root: HKCU; Subkey: "Software\\Classes\\{pid}\\shell\\open\\command"; ValueType: string; ValueName: ""; ValueData: """{exe}"" ""%1"""; {a}')
    app_key = f"Software\\Classes\\Applications\\{n}.exe"
    lines.append(f'Root: HKCU; Subkey: "{app_key}"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{ko}"; {a}')
    lines.append(f'Root: HKCU; Subkey: "{app_key}\\shell\\open\\command"; ValueType: string; ValueName: ""; ValueData: """{exe}"" ""%1"""; {a}')
    lines.append(f'Root: HKCU; Subkey: "{cap}"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{ko} ({n})"; {a}')
    lines.append(f'Root: HKCU; Subkey: "{cap}"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "{asc.get("app_desc", "무료 압축 프로그램 (한글 깨짐 자동 해결)")}"; {a}')
    lines.append(f'Root: HKCU; Subkey: "Software\\caretsoft\\{n}"; Flags: uninsdeletekeyifempty')
    lines.append(f'Root: HKCU; Subkey: "Software\\RegisteredApplications"; ValueType: string; ValueName: "{n}"; ValueData: "{cap}"; Flags: uninsdeletevalue')
    for ext in exts:
        lines.append(f'Root: HKCU; Subkey: "Software\\Classes\\{ext}\\OpenWithProgids"; ValueType: string; ValueName: "{pid}"; ValueData: ""; Flags: uninsdeletevalue')
        lines.append(f'Root: HKCU; Subkey: "{app_key}\\SupportedTypes"; ValueType: string; ValueName: "{ext}"; ValueData: ""; {a}')
        lines.append(f'Root: HKCU; Subkey: "{cap}\\FileAssociations"; ValueType: string; ValueName: "{ext}"; ValueData: "{pid}"; {a}')
        lines.append(f'Root: HKCU; Subkey: "Software\\Classes\\{ext}"; ValueType: string; ValueName: ""; ValueData: "{pid}"; Check: NoHandler(\'{ext}\'); Flags: uninsdeletevalue')
    lines.append("")
    lines.append("[Code]")
    lines.append("function NoHandler(Ext: String): Boolean;")
    lines.append("var V: String;")
    lines.append("begin")
    lines.append("  Result := not (RegQueryStringValue(HKCR, Ext, '', V) and (V <> ''));")
    lines.append("  if Result then Result := not RegKeyExists(HKCU, 'Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\FileExts\\' + Ext + '\\UserChoice');")
    lines.append("end;")
    lines.append("")
    lines.append("[Registry]")
    dtext = asc.get("default_text", f"{ko}을 기본 압축 프로그램으로 설정하기")
    run_lines = [f'Filename: "ms-settings:defaultapps?registeredAppUser={n}"; Description: "{dtext} (Windows 설정이 열려요)"; Flags: shellexec postinstall nowait skipifsilent']
    rpath = os.path.join(WORK, f"{n}_run.iss")
    os.makedirs(WORK, exist_ok=True)
    open(rpath, "w", encoding="utf-8-sig").write("\n".join(run_lines) + "\n")
    path = os.path.join(WORK, f"{n}_context.iss")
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
             f"/DOutDir={OUT}", *([f"/DCtxFile={context_menu(app)}", f"/DRunFile={os.path.join(WORK, name + '_run.iss')}",
                f"/DCtxDesc={(app.get('assoc') or {}).get('ctx_desc', '파일 오른쪽 클릭 메뉴에 풀기·압축하기 넣기')}"] if app.get("contextmenu") else []),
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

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
# 설치 마법사·오른쪽 클릭 메뉴 문구 번역 (한국어 원문 → English, 日本語). apps/i18n_strings.py를 함께 쓴다.
sys.path.insert(0, APPS_DIR)
try:
    from i18n_strings import S as _TR
except Exception:  # noqa: BLE001
    _TR = {}
_INST_TR = {
    "화면 캡처·편집·글자 복사": ("Screen capture, editing and text copy", "画面キャプチャ・編集・文字コピー"),
    "PC 보안 점검·최적화": ("PC security check and tune-up", "PCセキュリティ点検・最適化"),
    "엑셀 합치기·나누기": ("Merge and split Excel files", "Excelの結合・分割"),
    "칼렛압축으로 풀기 (알아서)": ("Extract with CaretZip (smart)", "CaretZip で解凍（おまかせ）"),
    "칼렛압축: 여기에 풀기": ("CaretZip: Extract here", "CaretZip: ここに解凍"),
    "칼렛압축으로 열기": ("Open with CaretZip", "CaretZip で開く"),
    "칼렛압축으로 압축하기": ("Compress with CaretZip", "CaretZip で圧縮"),
    "파일 오른쪽 클릭 메뉴에 '풀기·압축하기' 넣기": ("Add 'Extract · Compress' to the right-click menu", "右クリックメニューに「解凍・圧縮」を追加"),
    "파일 오른쪽 클릭 메뉴에 풀기·압축하기 넣기": ("Add 'Extract · Compress' to the right-click menu", "右クリックメニューに「解凍・圧縮」を追加"),
    "압축 파일": ("Archive", "圧縮ファイル"),
    "무료 압축 프로그램 (한글 깨짐 자동 해결)": ("Free archive tool (fixes garbled file names)", "無料の圧縮ソフト（文字化けを自動で修正）"),
    "칼렛뷰로 보기": ("View with CaretView", "CaretView で表示"),
    "칼렛PDF로 보기": ("View with CaretPDF", "CaretPDF で表示"),
    "칼렛PDF로 편집 (합치기·나누기)": ("Edit with CaretPDF (merge, split)", "CaretPDF で編集（結合・分割）"),
    "PDF 문서": ("PDF document", "PDF 文書"),
    "무료 PDF 뷰어 (보기·글자 찾기·인쇄, 합치기·나누기·줄이기)": ("Free PDF viewer (view, search, print; merge, split, compress)", "無料PDFビューア（表示・検索・印刷、結合・分割・圧縮）"),
    "PDF 오른쪽 클릭 메뉴에 '칼렛PDF로 보기·편집' 넣기": ("Add 'View · Edit with CaretPDF' to the PDF right-click menu", "PDFの右クリックメニューに「CaretPDFで表示・編集」を追加"),
    "칼렛PDF를 기본 PDF 앱으로 설정하기": ("Set CaretPDF as the default PDF app", "CaretPDF を既定のPDFアプリにする"),
    "칼렛뷰로 고치기": ("Edit with CaretView", "CaretView で編集"),
    "칼렛뷰로 인쇄": ("Print with CaretView", "CaretView で印刷"),
    "칼렛뷰로 사진 보기": ("View photos with CaretView", "CaretView で写真を表示"),
    "사진 오른쪽 클릭 메뉴에 '칼렛뷰로 보기·고치기·인쇄' 넣기": ("Add 'View · Edit · Print with CaretView' to the photo right-click menu", "写真の右クリックメニューに「CaretView で表示・編集・印刷」を追加"),
    "사진 파일": ("Image file", "画像ファイル"),
    "광고 없이 빠른 무료 사진 뷰어 (보기·간단 편집·인쇄)": ("Fast free photo viewer (view, quick edit, print)", "速い無料の写真ビューアー（表示・簡単編集・印刷）"),
    "칼렛뷰를 기본 사진 앱으로 설정하기": ("Set CaretView as the default photo app", "CaretView を既定の写真アプリに設定"),
    "칼렛압축을 기본 압축 프로그램으로 설정하기": ("Set CaretZip as the default archive app", "CaretZip を既定の圧縮ソフトに設定"),
    "칼렛압축": ("CaretZip", "CaretZip"), "칼렛뷰": ("CaretView", "CaretView"), "칼렛녹화": ("CaretRecord", "CaretRecord"),
}


def tr3(text):
    """(한국어, English, 日本語). 번역이 없으면 영어·일본어도 한국어 그대로."""
    t = _INST_TR.get(text) or _TR.get(text)
    return (text, t[0], t[1]) if t else (text, text, text)


class CM:
    """Inno Setup [CustomMessages]로 언어별 문구를 만들고 {cm:키}를 돌려준다."""
    def __init__(self, prefix):
        self.prefix, self.items = prefix, []

    def __call__(self, text):
        key = f"{self.prefix}{len(self.items)}"
        self.items.append((key, tr3(text)))
        return "{cm:" + key + "}"

    def section(self):
        out = ["[CustomMessages]"]
        for key, (ko, en, ja) in self.items:
            for lang, t in (("ko", ko), ("en", en), ("ja", ja)):
                out.append(f"{lang}.{key}={t}")
        return out


ARCHIVE_EXTS = [".zip", ".7z", ".rar", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".cab", ".iso", ".zipx", ".001"]


def context_menu(app):
    exe = "{app}\\" + app["name"] + ".exe"
    n = app["name"]
    ko = app.get("name_ko") or n
    asc = app.get("assoc") or {}
    exts = asc.get("exts") or ARCHIVE_EXTS
    lines = []
    cm = CM(n + "Ctx")
    ko = cm(ko)

    def verb(base, key, text, args):
        sub = f"Software\\Classes\\{base}\\shell\\{n}.{key}"
        flags = "Tasks: contextmenu; Flags: uninsdeletekey"
        lines.append(f'Root: HKCU; Subkey: "{sub}"; ValueType: string; ValueName: "MUIVerb"; ValueData: "{cm(text)}"; {flags}')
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
    oa = (asc["open_args"] + " ") if asc.get("open_args") else ""  # 더블클릭으로 열 때 붙일 인자 (CaretPDF: --view)
    cap = f"Software\\caretsoft\\{n}\\Capabilities"
    a = "Flags: uninsdeletekey"
    lines.append(f'Root: HKCU; Subkey: "Software\\Classes\\{pid}"; ValueType: string; ValueName: ""; ValueData: "{cm(asc.get("progid", "압축 파일"))} ({ko})"; {a}')
    lines.append(f'Root: HKCU; Subkey: "Software\\Classes\\{pid}\\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{exe},0"; {a}')
    lines.append(f'Root: HKCU; Subkey: "Software\\Classes\\{pid}\\shell\\open\\command"; ValueType: string; ValueName: ""; ValueData: """{exe}"" {oa}""%1"""; {a}')
    app_key = f"Software\\Classes\\Applications\\{n}.exe"
    lines.append(f'Root: HKCU; Subkey: "{app_key}"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{ko}"; {a}')
    lines.append(f'Root: HKCU; Subkey: "{app_key}\\shell\\open\\command"; ValueType: string; ValueName: ""; ValueData: """{exe}"" {oa}""%1"""; {a}')
    lines.append(f'Root: HKCU; Subkey: "{cap}"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{ko} ({n})"; {a}')
    lines.append(f'Root: HKCU; Subkey: "{cap}"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "{cm(asc.get("app_desc", "무료 압축 프로그램 (한글 깨짐 자동 해결)"))}"; {a}')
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
    dtext = cm(asc.get("default_text", f"{app.get('name_ko') or n}을 기본 압축 프로그램으로 설정하기"))
    run_lines = cm.section() + ["ko.WinSettingsOpens=(Windows 설정이 열려요)", "en.WinSettingsOpens=(opens Windows Settings)",
                                "ja.WinSettingsOpens=（Windows の設定が開きます）", "", "[Run]",
                                f'Filename: "ms-settings:defaultapps?registeredAppUser={n}"; Description: "{dtext} {{cm:WinSettingsOpens}}"; Flags: shellexec postinstall nowait skipifsilent']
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
             f"/DAppName={name}", f"/DAppVer={ver}", f"/DAppGuid={app['guid']}", f"/DAppDesc={app['desc']}", f"/DAppDescEn={tr3(app['desc'])[1]}", f"/DAppDescJa={tr3(app['desc'])[2]}",
             f"/DIcon={os.path.join(APPS_DIR, app['icon'])}", f"/DSendTo={'1' if app['sendto'] else '0'}",
             f"/DAutoStart={'1' if app['autostart'] else '0'}", f"/DDistDir={os.path.join(DIST, name)}",
             f"/DOutDir={OUT}", *([f"/DCtxFile={context_menu(app)}", f"/DRunFile={os.path.join(WORK, name + '_run.iss')}",
                *[f"/DCtxDesc{sfx}={t}" for sfx, t in zip(("", "En", "Ja"), tr3((app.get('assoc') or {}).get('ctx_desc', '파일 오른쪽 클릭 메뉴에 풀기·압축하기 넣기')))]]
              if app.get("contextmenu") else []),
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

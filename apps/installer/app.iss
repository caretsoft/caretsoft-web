; caretsoft 공용 설치 마법사 (Inno Setup 6)
; package.py가 /D 값으로 프로그램마다 넣어 준다:
;   AppName, AppVer, AppGuid, AppDesc, Icon, SendTo(1/0), AutoStart(1/0), DistDir, OutDir, (선택) CtxFile

#ifndef AppName
  #error "AppName이 없어요. package.py로 실행하세요."
#endif

[Setup]
AppId={{{#AppGuid}}
AppName={#AppName}
AppVersion={#AppVer}
AppVerName={#AppName} {#AppVer}
AppPublisher=caretsoft (㈜칼렛바이오)
AppPublisherURL=https://caretsoft.co.kr
AppSupportURL=https://caretsoft.co.kr
AppUpdatesURL=https://caretsoft.co.kr
AppComments={#AppDesc}
AppContact=cs@caretbio.com
VersionInfoVersion={#AppVer}
VersionInfoCompany=Caretbio Inc.
VersionInfoDescription={#AppName} 설치 (caretsoft)
VersionInfoProductName={#AppName}
DefaultDirName={localappdata}\caretsoft\{#AppName}
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir={#OutDir}
OutputBaseFilename={#AppName}_Setup
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\{#AppName}.exe
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=100
CloseApplications=force
RestartApplications=no
#ifdef CtxFile
ChangesAssociations=yes
#endif
ShowLanguageDialog=no

[Languages]
Name: "ko"; MessagesFile: "Korean.isl"

[Messages]
ko.WelcomeLabel2=[name/ver]을(를) 설치해요.%n%n{#AppDesc}. 개인·기업 모두 무료이고, 관리자 권한이 필요 없어요.%n%n설치하는 동안 {#AppName}가 실행 중이면 자동으로 닫혀요.

[Tasks]
Name: "desktopicon"; Description: "바탕화면에 바로가기 만들기"; GroupDescription: "바로가기:"
#if SendTo == "1"
Name: "sendto"; Description: "파일 오른쪽 클릭 → [보내기]에 {#AppName} 넣기"; GroupDescription: "바로가기:"
#endif
#ifdef CtxFile
Name: "contextmenu"; Description: "파일 오른쪽 클릭 메뉴에 '풀기·압축하기' 넣기"; GroupDescription: "바로가기:"
#endif
#if AutoStart == "1"
Name: "autostart"; Description: "Windows를 켤 때 자동으로 실행 (작업 표시줄 오른쪽에서 대기)"; GroupDescription: "실행:"; Flags: unchecked
#endif

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; 예전 한 파일(exe) 방식 설치에서 남은 실행 파일 정리
Type: files; Name: "{app}\{#AppName}.exe"

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Comment: "{#AppDesc}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Comment: "{#AppDesc}"; Tasks: desktopicon
#if SendTo == "1"
Name: "{usersendto}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: sendto
#endif

[Registry]
; 예전 자체 설치 방식이 만든 '앱 목록' 항목 정리 (중복 표시 방지)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Uninstall\caretsoft.{#AppName}"; Flags: deletekey
#if AutoStart == "1"
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#AppName}.exe"" --tray"; Tasks: autostart; Flags: uninsdeletevalue
#endif

#ifdef CtxFile
#include CtxFile
#endif

[Run]
#ifdef RunFile
#include RunFile
#endif
Filename: "{app}\{#AppName}.exe"; Description: "{#AppName} 바로 실행"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im {#AppName}.exe"; Flags: runhidden; RunOnceId: "Close{#AppName}"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

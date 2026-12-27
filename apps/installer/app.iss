; caretsoft 공용 설치 마법사 (Inno Setup 6)
; package.py가 /D 값으로 프로그램마다 넣어 준다:
;   AppName, AppVer, AppGuid, AppDesc, Icon, SendTo(1/0), AutoStart(1/0), DistDir, OutDir, (선택) CtxFile

#ifndef AppName
  #error "AppName이 없어요. package.py로 실행하세요."
#endif
#ifndef AppDescEn
  #define AppDescEn AppDesc
#endif
#ifndef AppDescJa
  #define AppDescJa AppDesc
#endif
#ifndef CtxDesc
  #define CtxDesc ""
#endif
#ifndef CtxDescEn
  #define CtxDescEn CtxDesc
#endif
#ifndef CtxDescJa
  #define CtxDescJa CtxDesc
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

; Windows 표시 언어로 고른다(언어 창은 띄우지 않음). 맞는 언어가 없으면 맨 위 English.
[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ko"; MessagesFile: "Korean.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"

[Messages]
ko.WelcomeLabel2=[name/ver]을(를) 설치해요.%n%n{#AppDesc}. 개인·기업 모두 무료이고, 관리자 권한이 필요 없어요.%n%n설치하는 동안 {#AppName}가 실행 중이면 자동으로 닫혀요.
en.WelcomeLabel2=This will install [name/ver].%n%n{#AppDescEn}. Free for personal and business use, and no administrator rights are needed.%n%nIf {#AppName} is running, it will be closed automatically during setup.
ja.WelcomeLabel2=[name/ver] をインストールします。%n%n{#AppDescJa}。個人・法人ともに無料で、管理者権限は不要です。%n%nインストール中に {#AppName} が実行中の場合は自動的に閉じます。

[CustomMessages]
ko.Desktop=바탕화면에 바로가기 만들기
en.Desktop=Create a desktop shortcut
ja.Desktop=デスクトップにショートカットを作成
ko.GrpShortcut=바로가기:
en.GrpShortcut=Shortcuts:
ja.GrpShortcut=ショートカット:
ko.SendTo=파일 오른쪽 클릭 → [보내기]에 %1 넣기
en.SendTo=Add %1 to the right-click [Send to] menu
ja.SendTo=右クリックの［送る］に %1 を追加
ko.AutoStart=Windows를 켤 때 자동으로 실행 (작업 표시줄 오른쪽에서 대기)
en.AutoStart=Start with Windows (waits in the tray)
ja.AutoStart=Windows 起動時に自動実行（タスクバー右側で待機）
ko.GrpRun=실행:
en.GrpRun=Startup:
ja.GrpRun=起動:
ko.RunNow=%1 바로 실행
en.RunNow=Launch %1 now
ja.RunNow=%1 をすぐに起動
ko.CtxDesc={#CtxDesc}
en.CtxDesc={#CtxDescEn}
ja.CtxDesc={#CtxDescJa}
ko.AppDesc={#AppDesc}
en.AppDesc={#AppDescEn}
ja.AppDesc={#AppDescJa}

[Tasks]
Name: "desktopicon"; Description: "{cm:Desktop}"; GroupDescription: "{cm:GrpShortcut}"
#if SendTo == "1"
Name: "sendto"; Description: "{cm:SendTo,{#AppName}}"; GroupDescription: "{cm:GrpShortcut}"
#endif
#ifdef CtxFile
Name: "contextmenu"; Description: "{cm:CtxDesc}"; GroupDescription: "{cm:GrpShortcut}"
#endif
#if AutoStart == "1"
Name: "autostart"; Description: "{cm:AutoStart}"; GroupDescription: "{cm:GrpRun}"; Flags: unchecked
#endif

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; 예전 한 파일(exe) 방식 설치에서 남은 실행 파일 정리
Type: files; Name: "{app}\{#AppName}.exe"

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Comment: "{cm:AppDesc}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Comment: "{cm:AppDesc}"; Tasks: desktopicon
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
Filename: "{app}\{#AppName}.exe"; Description: "{cm:RunNow,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im {#AppName}.exe"; Flags: runhidden; RunOnceId: "Close{#AppName}"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

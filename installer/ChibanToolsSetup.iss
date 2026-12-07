; 地番ツール インストーラー(Inno Setup)。ユーザー単位(管理者権限なし)でインストールする。
; 同梱するもの: Python(1組。2つのアプリで共用)、転記表作成アプリ(tenki)、地番変遷図作成アプリ(hensen)、共通(shared)。
; .chiban は2つのアプリで共有する拡張子。既定のアプリは決めず、「プログラムから開く」で選ぶ運用。
; 辞書や作業データは、インストール先の外(%LOCALAPPDATA%\ChibanTools\tenki-data)に置く。アンインストールしても消えない。
#define MyAppName "地番ツール"
#define TenkiName "転記表作成アプリ"
#define HensenName "地番変遷図作成アプリ"
#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\ChibanTools"
#endif

[Setup]
AppId={{86342836-C5E2-4020-80AB-5C33433B36A4}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\ChibanTools
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ChangesAssociations=yes
OutputDir=..\out
OutputBaseFilename=ChibanToolsSetup
SetupIconFile=..\tenki\assets\icon.ico
UninstallDisplayIcon={app}\tenki\assets\icon.ico
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"

[Tasks]
Name: "desktop_tenki"; Description: "デスクトップに「{#TenkiName}」のアイコンを作る"; GroupDescription: "追加のアイコン:"
Name: "desktop_hensen"; Description: "デスクトップに「{#HensenName}」のアイコンを作る"; GroupDescription: "追加のアイコン:"

[InstallDelete]
; 入れ直し・更新のとき、前の版のファイルを先に消す(使わなくなったライブラリを残さない)。データはここに無いので消えない
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\tenki"
Type: filesandordirs; Name: "{app}\hensen"
Type: filesandordirs; Name: "{app}\shared"
; 以前の別々のインストーラーが作った、共有アイコンの置き場の掃除
Type: filesandordirs; Name: "{userappdata}\ChibanCommon"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
; このファイルがあると、転記表作成アプリはデータをインストール先の外に保存する
Source: "installed.txt"; DestDir: "{app}\tenki"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#TenkiName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\tenki\tenkihyo_app.pyw"""; WorkingDir: "{app}\tenki"; IconFilename: "{app}\tenki\assets\icon.ico"
Name: "{autoprograms}\{#HensenName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\hensen\app\hensen_app.py"""; WorkingDir: "{app}\hensen"; IconFilename: "{app}\hensen\assets\hensen-app.ico"
Name: "{autodesktop}\{#TenkiName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\tenki\tenkihyo_app.pyw"""; WorkingDir: "{app}\tenki"; IconFilename: "{app}\tenki\assets\icon.ico"; Tasks: desktop_tenki
Name: "{autodesktop}\{#HensenName}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\hensen\app\hensen_app.py"""; WorkingDir: "{app}\hensen"; IconFilename: "{app}\hensen\assets\hensen-app.ico"; Tasks: desktop_hensen

[Registry]
; .chiban のアイコン(既定のアプリは設定しない。「プログラムから開く」で選ぶ)。アンインストールで消える
Root: HKCU; Subkey: "Software\Classes\.chiban"; ValueType: none; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "Software\Classes\.chiban\DefaultIcon"; ValueType: string; ValueData: "{app}\shared\assets\chiban-file.ico"; Flags: uninsdeletekey
; 「プログラムから開く」の候補に出す(2つのアプリ)
Root: HKCU; Subkey: "Software\Classes\.chiban\OpenWithProgids"; ValueType: string; ValueName: "Tenkihyo.File"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\.chiban\OpenWithProgids"; ValueType: string; ValueName: "ChibanHensen.File"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\Tenkihyo.File"; ValueType: string; ValueData: "地番データ(転記表作成アプリで開く)"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\Tenkihyo.File\DefaultIcon"; ValueType: string; ValueData: "{app}\shared\assets\chiban-file.ico"
Root: HKCU; Subkey: "Software\Classes\Tenkihyo.File\shell\open"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#TenkiName}"
Root: HKCU; Subkey: "Software\Classes\Tenkihyo.File\shell\open\command"; ValueType: string; ValueData: """{app}\python\pythonw.exe"" ""{app}\tenki\tenkihyo_app.pyw"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\ChibanHensen.File"; ValueType: string; ValueData: "地番データ(地番変遷図作成アプリで開く)"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\ChibanHensen.File\DefaultIcon"; ValueType: string; ValueData: "{app}\shared\assets\chiban-file.ico"
Root: HKCU; Subkey: "Software\Classes\ChibanHensen.File\shell\open"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#HensenName}"
Root: HKCU; Subkey: "Software\Classes\ChibanHensen.File\shell\open\command"; ValueType: string; ValueData: """{app}\python\pythonw.exe"" ""{app}\hensen\app\hensen_app.py"" ""%1"""

[Run]
; 以前の転記表作成アプリの辞書(文字・画像)があり、新しい場所に辞書がまだ無ければ、コピーして引き継ぐ(元は消さない)。設定ファイルは古い場所を指すので、引き継がない
Filename: "{cmd}"; Parameters: "/C robocopy ""{localappdata}\Programs\TenkihyoApp\data\dict"" ""{localappdata}\ChibanTools\tenki-data\dict"" /E /R:1 /W:1"; Flags: runhidden; Check: ShouldMigrateDict; StatusMsg: "以前の辞書を引き継いでいます..."
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\tenki\tenkihyo_app.pyw"""; WorkingDir: "{app}\tenki"; Description: "{#TenkiName}を起動する"; Flags: nowait postinstall skipifsilent unchecked
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\hensen\app\hensen_app.py"""; WorkingDir: "{app}\hensen"; Description: "{#HensenName}を起動する"; Flags: nowait postinstall skipifsilent unchecked

[Code]
function ShouldMigrateDict: Boolean;
begin
  Result := DirExists(ExpandConstant('{localappdata}\Programs\TenkihyoApp\data\dict')) and
            not DirExists(ExpandConstant('{localappdata}\ChibanTools\tenki-data\dict'));
end;

{ 地番変遷図作成アプリは、Microsoft Edge WebView2 ランタイムで画面を出す。無い PC では、入れる前に知らせる }
function WebView2Installed: Boolean;
var
  v: String;
begin
  Result := False;
  if RegQueryStringValue(HKLM32, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) then
    Result := (v <> '') and (v <> '0.0.0.0');
  if (not Result) and RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) then
    Result := (v <> '') and (v <> '0.0.0.0');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and (not WizardSilent) and (not WebView2Installed) then
    MsgBox('地番変遷図作成アプリの表示には、Microsoft Edge WebView2 ランタイムが必要です。このPCには見つかりませんでした。' + #13#10 +
           'Microsoft の配布ページから「WebView2 ランタイム」を入れると、地番変遷図作成アプリが開けます(転記表作成アプリには不要です)。',
           mbInformation, MB_OK);
end;

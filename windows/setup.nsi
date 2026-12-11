; SPDX-License-Identifier: CC0-1.0
Unicode true
SetCompressor zlib
Name "64U Manager"
OutFile "${OUTPUT}"
InstallDir "$PROGRAMFILES64\64U Manager"
Icon "${PAYLOAD}\windows\64u-manager.ico"
UninstallIcon "${PAYLOAD}\windows\64u-manager.ico"
RequestExecutionLevel admin
ShowInstDetails show
ShowUninstDetails show
!include "x64.nsh"

VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey "ProductName" "64U Manager"
VIAddVersionKey "FileDescription" "64U Manager Setup"
VIAddVersionKey "FileVersion" "${APP_VERSION}"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "LegalCopyright" "Project-owned code dedicated under CC0 1.0 Universal"

Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "64U Manager requires 64-bit Windows."
    Abort
  ${EndIf}
  SetRegView 64
  ReadRegStr $0 HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "InstallLocation"
  StrCmp $0 "" +2
  StrCpy $INSTDIR $0
FunctionEnd

Section "Install"
  InitPluginsDir
  SetOutPath "$PLUGINSDIR\payload"
  File /r "${PAYLOAD}\*"
  ${DisableX64FSRedirection}
  nsExec::ExecToStack '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -STA -ExecutionPolicy Bypass -File "$PLUGINSDIR\payload\windows\install-service.ps1" -Target "$INSTDIR"'
  Pop $0
  Pop $1
  ${EnableX64FSRedirection}
  ${If} $0 != 0
    SetErrorLevel 1
    Abort "64U Manager installation did not complete."
  ${EndIf}

  ClearErrors
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "DisplayName" "64U Manager"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "DisplayIcon" "$INSTDIR\64UManagerService.exe,0"
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "NoRepair" 1
  IfErrors registration_failed
  FileOpen $0 "$PLUGINSDIR\payload\windows\browser-url.txt" r
  IfErrors browser_failed
  FileRead $0 $1
  FileClose $0
  IfErrors browser_failed
  StrCmp $1 "" browser_failed
  DetailPrint "64U Manager is available at $1"
  Exec '"$WINDIR\explorer.exe" "$1"'

  IfErrors browser_failed
  SetAutoClose true
  Goto install_complete

registration_failed:
  SetErrorLevel 1
  Abort "The service started, but Setup could not finish registering 64U Manager or its uninstaller."

browser_failed:
  SetErrorLevel 1
  Abort "64U Manager is installed and running, but Setup could not open the browser. Open the service address shown above, or http://localhost:64000/ if you kept the default port."

install_complete:
SectionEnd

Section "Uninstall"
  SetRegView 64
  SetOutPath "$TEMP"
  ${DisableX64FSRedirection}
  nsExec::ExecToStack '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -STA -ExecutionPolicy Bypass -File "$INSTDIR\windows\install-service.ps1" -Target "$INSTDIR" -Uninstall'
  Pop $0
  Pop $1
  ${EnableX64FSRedirection}
  ${If} $0 != 0
    Abort "The 64U Manager service could not be stopped and removed."
  ${EndIf}
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager"
  RMDir /r "$INSTDIR"
  DetailPrint "Connection settings remain in ProgramData\64U-Manager."
SectionEnd

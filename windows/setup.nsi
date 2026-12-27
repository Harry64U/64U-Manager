; SPDX-License-Identifier: GPL-2.0-or-later
Unicode true
SetCompressor zlib
Name "64U Manager"
OutFile "${OUTPUT}"
InstallDir "$PROGRAMFILES64\64U Manager"
Icon "${PAYLOAD}\windows\64u-manager.ico"
UninstallIcon "${PAYLOAD}\windows\64u-manager.ico"
RequestExecutionLevel admin
SubCaption 1 ": Management Suite for the Commodore 64 Ultimate."
Var Outcome
SubCaption 4 " - $Outcome"
CompletedText "$Outcome"
ShowInstDetails show
ShowUninstDetails show
!include "x64.nsh"

VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey "ProductName" "64U Manager"
VIAddVersionKey "FileDescription" "64U Manager Setup"
VIAddVersionKey "Comments" "Management Suite for the Commodore 64 Ultimate."
VIAddVersionKey "FileVersion" "${APP_VERSION}"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "LegalCopyright" "64U Manager — GNU GPL version 2 or later, without warranty"

LicenseText "64U Manager is free software under GPL version 2 or later. You may run it without accepting the license." "Next >"
Page license
LicenseData "${PAYLOAD}\LICENSE"
Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Function .onUserAbort
  ; The user can also close an already failed installation.
  StrCmp $Outcome "" 0 done
  StrCpy $Outcome "Installation Cancelled"
  SetErrorLevel 1602
  SendMessage $HWNDPARENT 0x000C 0 "STR:$Outcome"
  MessageBox MB_OK "$Outcome"
  done:
FunctionEnd

Function .onInit
  ${IfNot} ${RunningX64}
    StrCpy $Outcome "Installation Failed"
    SendMessage $HWNDPARENT 0x000C 0 "STR:$Outcome"
    MessageBox MB_OK|MB_ICONSTOP "$Outcome. 64U Manager requires 64-bit Windows."
    Abort
  ${EndIf}
  SetRegView 64
  ReadRegStr $0 HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\64UManager" "InstallLocation"
  StrCmp $0 "" +2
  StrCpy $INSTDIR $0
FunctionEnd

Section "Install"
  StrCpy $Outcome "Installation Failed"
  InitPluginsDir
  SetOutPath "$PLUGINSDIR\payload"
  File /r "${PAYLOAD}\*"
  ${DisableX64FSRedirection}
  nsExec::ExecToStack '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -STA -ExecutionPolicy Bypass -File "$PLUGINSDIR\payload\windows\install-service.ps1" -Target "$INSTDIR"'
  Pop $0
  Pop $1
  ${EnableX64FSRedirection}
  ${If} $0 S== "1602"
    StrCpy $Outcome "Installation Cancelled"
    SetErrorLevel 1602
    Abort "$Outcome"
  ${ElseIf} $0 S!= "0"
    SetErrorLevel 1
    Abort "$Outcome"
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
  StrCpy $Outcome "Installation Complete"
  DetailPrint "$Outcome"
  SetAutoClose false
  Goto install_complete

registration_failed:
  SetErrorLevel 1
  Abort "$Outcome. The service started, but Setup could not finish registering 64U Manager or its uninstaller."

browser_failed:
  StrCpy $Outcome "Installation Complete"
  MessageBox MB_OK|MB_ICONINFORMATION "$Outcome. The service is running. Open the configured address in your browser (default http://localhost:64000/)."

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

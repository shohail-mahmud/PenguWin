; Per-user Windows installer. No Linux image is bundled.
; Build with makensis -DAPP_EXE=<path> -DOUTPUT_EXE=<path> penguwin-installer.nsi
Unicode true
!include MUI2.nsh
!include LogicLib.nsh
!ifndef APP_EXE
  !define APP_EXE "dist\PenguWin.exe"
!endif
!ifndef OUTPUT_EXE
  !define OUTPUT_EXE "PenguWin-Setup.exe"
!endif
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PenguWinShohailMahmud"
!define OWNER "PenguWin-Installer-Owner-v1"
Name "PenguWin"
OutFile "${OUTPUT_EXE}"
InstallDir "$LOCALAPPDATA\Programs\PenguWin"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUninstDetails show
VIProductVersion "0.2.8.0"
VIAddVersionKey "ProductName" "PenguWin"
VIAddVersionKey "ProductVersion" "0.2.8"
VIAddVersionKey "CompanyName" "Shohail Mahmud"
VIAddVersionKey "LegalCopyright" "Copyright (c) 2026 Shohail Mahmud"
VIAddVersionKey "FileDescription" "PenguWin Setup"
VIAddVersionKey "FileVersion" "0.2.8"
!define MUI_ICON "app.ico"
!define MUI_UNICON "app.ico"
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE"
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\PenguWin.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open PenguWin"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "English"

Function CheckClosed
  FindWindow $0 "" "PenguWin 0.1.0"
  StrCmp $0 0 check_new
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_new:
  FindWindow $0 "" "PenguWin 0.2.0"
  StrCmp $0 0 check_current
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_current:
  FindWindow $0 "" "PenguWin 0.2.1"
  StrCmp $0 0 check_latest
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_latest:
  FindWindow $0 "" "PenguWin 0.2.2"
  StrCmp $0 0 check_v023
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v023:
  FindWindow $0 "" "PenguWin 0.2.3"
  StrCmp $0 0 check_v024
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v024:
  FindWindow $0 "" "PenguWin 0.2.4"
  StrCmp $0 0 check_v025
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v025:
  FindWindow $0 "" "PenguWin 0.2.5"
  StrCmp $0 0 check_v026
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v026:
  FindWindow $0 "" "PenguWin 0.2.6"
  StrCmp $0 0 check_v027
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v027:
  FindWindow $0 "" "PenguWin 0.2.7"
  StrCmp $0 0 check_v028
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v028:
  FindWindow $0 "" "PenguWin 0.2.8"
  StrCmp $0 0 done
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before installing." /SD IDOK
  SetErrorLevel 1
  Abort
  done:
FunctionEnd
Function un.CheckClosed
  FindWindow $0 "" "PenguWin 0.1.0"
  StrCmp $0 0 check_new
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_new:
  FindWindow $0 "" "PenguWin 0.2.0"
  StrCmp $0 0 check_current
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_current:
  FindWindow $0 "" "PenguWin 0.2.1"
  StrCmp $0 0 check_latest
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_latest:
  FindWindow $0 "" "PenguWin 0.2.2"
  StrCmp $0 0 check_v023
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v023:
  FindWindow $0 "" "PenguWin 0.2.3"
  StrCmp $0 0 check_v024
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v024:
  FindWindow $0 "" "PenguWin 0.2.4"
  StrCmp $0 0 check_v025
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v025:
  FindWindow $0 "" "PenguWin 0.2.5"
  StrCmp $0 0 check_v026
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v026:
  FindWindow $0 "" "PenguWin 0.2.6"
  StrCmp $0 0 check_v027
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v027:
  FindWindow $0 "" "PenguWin 0.2.7"
  StrCmp $0 0 check_v028
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  check_v028:
  FindWindow $0 "" "PenguWin 0.2.8"
  StrCmp $0 0 done
  MessageBox MB_OK|MB_ICONEXCLAMATION "Please close PenguWin before uninstalling." /SD IDOK
  SetErrorLevel 1
  Abort
  done:
FunctionEnd

Function .onInit
  SetShellVarContext current
  SetRegView 64
  Call CheckClosed
  ; Refuse an install directory that is a junction or other reparse point.
  System::Call 'kernel32::GetFileAttributesW(w "$INSTDIR") i.r0'
  IntCmp $0 -1 safe_attr
  IntOp $1 $0 & 1024
  IntCmp $1 0 safe_attr
  MessageBox MB_OK|MB_ICONSTOP "The install directory is a link or junction. Nothing was changed." /SD IDOK
  SetErrorLevel 1
  Abort
  safe_attr:
  ReadRegStr $0 HKCU "${UNKEY}" "InstallLocation"
  StrCmp $0 "" registry_ok
  StrCmp $0 "$INSTDIR" registry_ok
  MessageBox MB_OK|MB_ICONSTOP "A different installation is registered under this name. Nothing was changed." /SD IDOK
  SetErrorLevel 1
  Abort
  registry_ok:
  IfFileExists "$INSTDIR\*.*" 0 folder_ok
  IfFileExists "$INSTDIR\.penguwin-installer" 0 folder_conflict
  FileOpen $1 "$INSTDIR\.penguwin-installer" r
  FileRead $1 $2
  FileClose $1
  StrCmp $2 "${OWNER}" 0 folder_conflict
  ReadRegStr $0 HKCU "${UNKEY}" "InstallLocation"
  StrCmp $0 "$INSTDIR" folder_ok
  folder_conflict:
  MessageBox MB_OK|MB_ICONSTOP "The install folder already contains files that cannot be verified as belonging to PenguWin. Nothing was overwritten." /SD IDOK
  SetErrorLevel 1
  Abort
  folder_ok:
FunctionEnd

Section "Install PenguWin"
  SetShellVarContext current
  SetRegView 64
  SetOutPath "$INSTDIR"
  ClearErrors
  File /oname=PenguWin.exe "${APP_EXE}"
  IfErrors write_failed write_ok
  write_failed:
  MessageBox MB_OK|MB_ICONSTOP "Could not write PenguWin.exe. Close the app and try again." /SD IDOK
  SetErrorLevel 1
  Abort
  write_ok:
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  FileOpen $0 "$INSTDIR\.penguwin-installer" w
  FileWrite $0 "${OWNER}"
  FileClose $0
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "PenguWin"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "0.2.8"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "Shohail Mahmud"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\PenguWin.exe"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
  ; Never overwrite another shortcut. Keep tracking existing own shortcuts on upgrade.
  IfFileExists "$SMPROGRAMS\PenguWin.lnk" menu_done
  ClearErrors
  CreateShortCut "$SMPROGRAMS\PenguWin.lnk" "$INSTDIR\PenguWin.exe"
  IfErrors menu_done
  ExecWait '"$INSTDIR\PenguWin.exe" --record-shortcut start' $0
  StrCmp $0 0 0 menu_done
  WriteRegDWORD HKCU "${UNKEY}" "StartShortcutCreated" 1
  menu_done:
  IfFileExists "$DESKTOP\PenguWin.lnk" desktop_done
  ClearErrors
  CreateShortCut "$DESKTOP\PenguWin.lnk" "$INSTDIR\PenguWin.exe"
  IfErrors desktop_done
  ExecWait '"$INSTDIR\PenguWin.exe" --record-shortcut desktop' $0
  StrCmp $0 0 0 desktop_done
  WriteRegDWORD HKCU "${UNKEY}" "DesktopShortcutCreated" 1
  desktop_done:
SectionEnd

Function un.onInit
  SetShellVarContext current
  SetRegView 64
  Call un.CheckClosed
  System::Call 'kernel32::GetFileAttributesW(w "$INSTDIR") i.r0'
  IntCmp $0 -1 unsafe
  IntOp $1 $0 & 1024
  IntCmp $1 0 safe_unattr
  Goto unsafe
  safe_unattr:
  ReadRegStr $0 HKCU "${UNKEY}" "InstallLocation"
  StrCmp $0 "$INSTDIR" 0 unsafe
  IfFileExists "$INSTDIR\.penguwin-installer" 0 unsafe
  FileOpen $1 "$INSTDIR\.penguwin-installer" r
  FileRead $1 $2
  FileClose $1
  StrCmp $2 "${OWNER}" safe
  unsafe:
  MessageBox MB_OK|MB_ICONSTOP "Installation ownership cannot be verified. Nothing was removed." /SD IDOK
  SetErrorLevel 1
  Abort
  safe:
FunctionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  MessageBox MB_YESNOCANCEL|MB_ICONQUESTION|MB_DEFBUTTON2 "Also permanently delete PenguWin's Debian instance, all Linux apps, and all files inside it? Back up anything you need first.$\r$\n$\r$\nYes: remove verified PenguWin Linux data.$\r$\nNo: keep Linux data and remove only the Windows app.$\r$\nCancel: stop uninstalling.$\r$\n$\r$\nShared WSL and other distributions are never removed." /SD IDNO IDYES delete_data IDNO delete_app
  Goto cancel
  delete_data:
  ExecWait '"$INSTDIR\PenguWin.exe" --remove-owned-data' $0
  StrCmp $0 0 delete_app
  MessageBox MB_OK|MB_ICONSTOP "Linux data could not be safely removed. Uninstall was stopped; see the error and keep the app installed." /SD IDOK
  SetErrorLevel 1
  Abort
  delete_app:
  ; Only delete unchanged shortcuts with a recorded SHA-256 digest.
  ReadRegDWORD $0 HKCU "${UNKEY}" "StartShortcutCreated"
  StrCmp $0 1 0 start_done
  ExecWait '"$INSTDIR\PenguWin.exe" --check-shortcut start' $0
  StrCmp $0 0 0 start_done
  Delete "$SMPROGRAMS\PenguWin.lnk"
  start_done:
  ReadRegDWORD $0 HKCU "${UNKEY}" "DesktopShortcutCreated"
  StrCmp $0 1 0 desktop_done
  ExecWait '"$INSTDIR\PenguWin.exe" --check-shortcut desktop' $0
  StrCmp $0 0 0 desktop_done
  Delete "$DESKTOP\PenguWin.lnk"
  desktop_done:
  ClearErrors
  Delete "$INSTDIR\PenguWin.exe"
  IfErrors remove_failed remove_ok
  remove_failed:
  MessageBox MB_OK|MB_ICONSTOP "The app file could not be removed. Close PenguWin and try again." /SD IDOK
  SetErrorLevel 1
  Abort
  remove_ok:
  Delete "$INSTDIR\.penguwin-installer"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UNKEY}"
  Goto done
  cancel:
  SetErrorLevel 1
  Abort
  done:
SectionEnd

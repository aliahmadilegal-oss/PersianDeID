Unicode true
Target amd64-unicode
RequestExecutionLevel user
CRCCheck force
ManifestDPIAware true
SetCompressor /SOLID zlib
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "WinVer.nsh"
!ifdef AI
!define EDITION "AI"
!else
!define EDITION "Standard"
!endif
!define TITLE "PersianDeID ${EDITION} Desktop RC5.1.2"
!define APP "PersianDeID Studio.exe"
!define DEST "$LOCALAPPDATA\Programs\${TITLE}"
!define REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersianDeID${EDITION}DesktopRC512"
Name "${TITLE}"
InstallDir "${DEST}"
OutFile "../../design/PersianDeID-${EDITION}-RC5.1.2-Desktop-x64.exe"
BrandingText "PersianDeID   /   ${EDITION}    •    x64"
!define PD_VERSION "0.11.0.8"
VIProductVersion "${PD_VERSION}"
VIAddVersionKey "ProductName" "PersianDeID"
VIAddVersionKey "ProductVersion" "${PD_VERSION}"
VIAddVersionKey "CompanyName" "Ali Ahmadi"
VIAddVersionKey "FileDescription" "PersianDeID Desktop Setup"
VIAddVersionKey "FileVersion" "${PD_VERSION}"
VIAddVersionKey "LegalCopyright" "Copyright 2026 Ali Ahmadi"
!define MUI_ICON "studio.ico"
!define MUI_UNICON "studio.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "PersianDeID Studio$\r$\n${EDITION}  /  Desktop"
!define MUI_WELCOMEPAGE_TEXT "Setup installs a separate desktop app for this Windows account. Close any running Studio window first.$\r$\n$\r$\nThe app uses Microsoft WebView2 Runtime and .NET Framework 4.7.2 or newer. No separate Python installation is needed.$\r$\n$\r$\nYour existing RC5 installation will stay in place."
!insertmacro MUI_PAGE_WELCOME
!ifdef AI
Var online
Var local
Var p
Var c
Page custom Choose LeaveChoice
!endif
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "PersianDeID Studio is ready"
!define MUI_FINISHPAGE_TEXT "${TITLE} was installed successfully.$\r$\n$\r$\nChoose what happens when you click Finish."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Create a desktop shortcut"
!define MUI_FINISHPAGE_RUN_FUNCTION Shortcut
!define MUI_FINISHPAGE_SHOWREADME
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Launch PersianDeID Studio"
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION RunStudio
!define MUI_FINISHPAGE_BUTTON "Finish"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Function Shortcut
 SetOutPath "$INSTDIR"
 CreateShortcut "$DESKTOP\${TITLE}.lnk" "$INSTDIR\${APP}"
FunctionEnd
Function RunStudio
 SetOutPath "$INSTDIR"
 Exec '"$INSTDIR\${APP}"'
FunctionEnd

Function .onInit
 StrCpy $INSTDIR "${DEST}"
 ${IfNot} ${AtLeastWin10}
  MessageBox MB_OK|MB_ICONSTOP "Windows 10 or later is required."
  Abort
 ${EndIf}
 System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\PersianDeID.DesktopSetup") p .r0 ?e'
 Pop $1
 ${If} $1 = 183
  MessageBox MB_OK|MB_ICONSTOP "Another desktop setup is running."
  Abort
 ${EndIf}
 IfFileExists "$INSTDIR\*.*" 0 +3
 MessageBox MB_OK|MB_ICONSTOP "This desktop edition already has a folder. Uninstall ${TITLE} in Windows Settings or check the folder before retrying."
 Abort
 ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full" "Release"
 ${If} $0 < 461808
  MessageBox MB_OK|MB_ICONSTOP "Microsoft .NET Framework 4.7.2 or later is required."
  Abort
 ${EndIf}
 InitPluginsDir
 SetOutPath "$PLUGINSDIR\desktop"
 File "shell\*.dll"
 File "shell\StudioWindow.exe"
 StrCpy $0 1
 ExecWait '"$PLUGINSDIR\desktop\StudioWindow.exe" --probe' $0
 ${If} $0 != 0
  MessageBox MB_OK|MB_ICONSTOP "Please install Microsoft Edge WebView2 Runtime (Evergreen x64) from Microsoft, then run setup again."
  Abort
 ${EndIf}
FunctionEnd
!ifdef AI
Function Choose
 !insertmacro MUI_HEADER_TEXT "Install the AI models" "Peyma and Combined   /   Persian named entity recognition"
 nsDialogs::Create 1018
 Pop $0
 ${NSD_CreateLabel} 0 3u 100% 20u "Download both AI models automatically?"
 Pop $0
 ${NSD_CreateRadioButton} 6u 26u 95% 14u "&Yes, download or resume from Hugging Face (recommended)"
 Pop $online
 ${NSD_CreateLabel} 18u 44u 90% 23u "Up to 1,305 MB. Resumes saved downloads automatically. Allow 4 GB of free space."
 Pop $0
 ${NSD_CreateRadioButton} 6u 76u 95% 14u "&No, use two model folders on this computer"
 Pop $local
 ${NSD_CreateLabel} 18u 94u 90% 24u "Select Peyma first, then Combined. Each folder must contain pytorch_model.bin and its configuration files."
 Pop $0
 ${NSD_CreateLabel} 0 128u 100% 20u "Both options verify the model files. Processing runs locally."
 Pop $0
 ${NSD_Check} $online
 ${NSD_SetFocus} $online
 nsDialogs::Show
FunctionEnd
Function LeaveChoice
 ${NSD_GetState} $online $0
 ${If} $0 == ${BST_CHECKED}
  StrCpy $p "DOWNLOAD"
  StrCpy $c "DOWNLOAD"
 ${Else}
  nsDialogs::SelectFolderDialog "1/2   Select the Peyma model folder" "$PROFILE"
  Pop $p
  ${If} $p == "error"
   Abort
  ${EndIf}
  nsDialogs::SelectFolderDialog "2/2   Select the Combined model folder" "$PROFILE"
  Pop $c
  ${If} $c == "error"
   Abort
  ${EndIf}
  IfFileExists "$p\pytorch_model.bin" 0 invalid
  IfFileExists "$c\pytorch_model.bin" valid invalid
  invalid:
  MessageBox MB_ICONEXCLAMATION|MB_OK "Select the folders containing pytorch_model.bin."
  Abort
  valid:
 ${EndIf}
FunctionEnd
!endif
Section
!ifdef AI
 SetOutPath "$PLUGINSDIR"
 File "install.py"
 File "check.py"
 File "spec.json"
 File "digest"
 File "worker.py"
 File "progress.dll"
 SetOutPath "$PLUGINSDIR\runtime"
 File /r "base\runtime\*.*"
 SetOutPath "$PLUGINSDIR"
 File "payload.zip"
 DetailPrint "Preparing the local AI runtime and verifying both models..."
 retry:
 FileOpen $1 "$TEMP\PersianDeID-Setup-5.1.2.log" w
 IfErrors +3
 FileWrite $1 "PersianDeID RC5.1.2 - launching embedded runtime$\r$\n"
 FileClose $1
 StrCpy $0 99
 ClearErrors
 ExecWait '"$PLUGINSDIR\runtime\pythonw.exe" -I -B -X utf8 -m worker "$INSTDIR" "$p" "$c"' $0
 IfErrors 0 +2
 StrCpy $0 99
 BringToFront
 FileOpen $1 "$TEMP\PersianDeID-Setup-5.1.2.log" a
 IfErrors +4
 FileSeek $1 0 END
 FileWrite $1 "Setup worker exit code=$0$\r$\n"
 FileClose $1
 ${If} $0 == 99
  MessageBox MB_OK|MB_ICONSTOP "Windows could not start the bundled Python runtime (99). Check Windows Security protection history and the setup log in %TEMP%."
  Abort
 ${ElseIf} $0 == 1
  MessageBox MB_OK|MB_ICONSTOP "The embedded runtime exited before the installation worker completed (1). See %TEMP%\PersianDeID-Setup-5.1.2.log."
  Abort
 ${ElseIf} $0 == 12
  MessageBox MB_OK|MB_ICONSTOP "The target already exists (12). No existing files were replaced."
  Abort
 ${ElseIf} $0 == 13
  MessageBox MB_OK|MB_ICONSTOP "Access to a required file or folder was denied (13). See %TEMP%\PersianDeID-Setup-5.1.2.log."
  Abort
 ${ElseIf} $0 == 14
  MessageBox MB_OK|MB_ICONSTOP "Not enough disk space (14). Allow at least 4 GB."
  Abort
 ${ElseIf} $0 == 16
  MessageBox MB_OK|MB_ICONSTOP "Windows could not create the model progress window (16)."
  Abort
 ${EndIf}

 ${If} $0 == 3
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Download interrupted. Partial files are saved. Choose Retry to resume or run setup again later." IDRETRY retry
  Abort
 ${ElseIf} $0 == 2
  Abort "Installation cancelled."
 ${ElseIf} $0 == 4
  MessageBox MB_OK|MB_ICONSTOP "A file was incomplete or did not match its verified revision. Check the model folders or download again."
  Abort
 ${ElseIf} $0 == 5
  MessageBox MB_OK|MB_ICONSTOP "The offline AI test failed (5). See %TEMP%\PersianDeID-Setup-5.1.2.log."
  Abort
 ${ElseIf} $0 == 6
  MessageBox MB_OK|MB_ICONSTOP "A required model or application file is missing."
  Abort
 ${ElseIf} $0 != 0
  MessageBox MB_OK|MB_ICONSTOP "Setup stopped (code $0). See %TEMP%\PersianDeID-Setup-5.1.2.log."
  Abort
 ${EndIf}
!else
 SetOutPath "$INSTDIR"
 File /r "base\*.*"
 StrCpy $0 1
 ExecWait '"$INSTDIR\${APP}" --self-test' $0
 ${If} $0 != 0
  SetOutPath "$TEMP"
  !include standard.nsh
  RMDir "$INSTDIR"
  MessageBox MB_OK|MB_ICONSTOP "Studio self-test failed. Setup stopped."
  Abort
 ${EndIf}
!endif
 SetOutPath "$INSTDIR"
 ClearErrors
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 WriteRegStr HKCU "${REG}" "DisplayName" "${TITLE}"
 WriteRegStr HKCU "${REG}" "DisplayVersion" "0.11.0rc5.1.2 Desktop"
 WriteRegStr HKCU "${REG}" "Publisher" "Ali Ahmadi"
 WriteRegStr HKCU "${REG}" "InstallLocation" "$INSTDIR"
 WriteRegStr HKCU "${REG}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegStr HKCU "${REG}" "DisplayIcon" "$INSTDIR\${APP}"
 CreateShortcut "$SMPROGRAMS\${TITLE}.lnk" "$INSTDIR\${APP}"
 IfErrors 0 done
 MessageBox MB_OK|MB_ICONSTOP "Setup could not register the application or its Start Menu shortcut."
 Abort
 done:
SectionEnd
Section "Uninstall"
 StrCmp $INSTDIR "${DEST}" +2
 Abort
 SetOutPath "$TEMP"
 IfFileExists "$INSTDIR\${APP}" 0 clean
 Delete "$INSTDIR\${APP}"
 IfFileExists "$INSTDIR\${APP}" 0 clean
 MessageBox MB_OK|MB_ICONSTOP "Close Studio before uninstalling."
 Abort
 clean:
 Delete "$DESKTOP\${TITLE}.lnk"
 Delete "$SMPROGRAMS\${TITLE}.lnk"
 DeleteRegKey HKCU "${REG}"
!ifdef AI
 !include ai.nsh
!else
 !include standard.nsh
!endif
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
SectionEnd

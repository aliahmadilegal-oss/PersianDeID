; Native 64-bit, per-user setup. The build supplies paths and an explicit file inventory.
Target amd64-unicode
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 32
SetDatablockOptimize on
CRCCheck force
ManifestDPIAware true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "WinVer.nsh"
!include "payload.nsh"

!define NAME "PersianDeID Studio"
!define APP "${NAME}.exe"
!define REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersianDeIDStudio"
!define DEST "$LOCALAPPDATA\Programs\${NAME}"
Name "${NAME} ${VERSION}"
OutFile "${OUTPUT}"
InstallDir "${DEST}"
BrandingText "PersianDeID   /   ${VERSION}   ·   x64"
VIProductVersion "${VERSION4}"
VIAddVersionKey "ProductName" "${NAME}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "CompanyName" "Ali Ahmadi"
VIAddVersionKey "FileDescription" "PersianDeID Studio Setup x64"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Copyright 2026 Ali Ahmadi"
!define MUI_ICON "studio.ico"
!define MUI_UNICON "studio.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "نصب PersianDeID Studio"
!define MUI_WELCOMEPAGE_TEXT "نسخهٔ ${VERSION} برای حساب فعلی ویندوز نصب می‌شود. نصب جداگانهٔ Python لازم نیست.$\r$\n$\r$\nبرای باز کردن پنجرهٔ برنامه به Edge یا Chrome نیاز دارید. پردازش پایه محلی است و مدل‌های هوش مصنوعی در این بسته نیستند.$\r$\n$\r$\nاگر برنامه باز است، سندها را ذخیره کنید و پنجرهٔ آن را ببندید."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "از میانبر دسکتاپ یا منوی شروع، برنامه را باز کنید. برای بار اول با متن ساختگی تمرین کنید.$\r$\n$\r$\nهر ۲۲ فیلد در شروع فعال است. می‌توانید پیش از پردازش تیک هر کدام را بردارید. نتیجه را پیش از انتشار با سند اصلی مقایسه کنید."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Farsi"

!macro Lock
  SetShellVarContext current
  SetRegView 64
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\PersianDeID.Studio.Maintenance") p.r0 ?e'
  Pop $1
  ${If} $0 = 0
  ${OrIf} $1 = 183
    MessageBox MB_OK|MB_ICONEXCLAMATION "پنجرهٔ برنامه یا نصب قبلی را ببندید و دوباره امتحان کنید." /SD IDOK
    SetErrorLevel 32
    Abort
  ${EndIf}
!macroend

Function .onInit
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "این نسخه برای ویندوز ۱۰ یا ۱۱ با معماری x64 ساخته شده است." /SD IDOK
    SetErrorLevel 10
    Abort
  ${EndIf}
  !insertmacro Lock
  StrCpy $INSTDIR "${DEST}"
FunctionEnd

Function un.onInit
  !insertmacro Lock
  StrCmp $INSTDIR "${DEST}\current" +3
  SetErrorLevel 2
  Abort
FunctionEnd

Section "Studio"
  ; Never reuse an unknown folder. A failed check leaves the previous install in place.
  IfFileExists "$INSTDIR\pending\*.*" conflict
  IfFileExists "$INSTDIR\previous\*.*" conflict
  IfFileExists "$INSTDIR\current\*.*" 0 stage
  IfFileExists "$INSTDIR\current\MANIFEST.sha256" 0 conflict
  ReadRegStr $0 HKCU "${REG}" "InstallLocation"
  StrCmp $0 "$INSTDIR\current" 0 conflict
  stage:
  ClearErrors
  SetOutPath "$INSTDIR\pending"
  IfErrors failed
  !insertmacro InstallFiles
  WriteUninstaller "$INSTDIR\pending\Uninstall.exe"
  IfErrors failed
  SetOutPath "$INSTDIR"
  DetailPrint "آزمون اجرای محلی و بازخوانی سند نمونه"
  ClearErrors
  ExecWait '"$INSTDIR\pending\${APP}" --self-test' $0
  IfErrors failed
  StrCmp $0 0 0 failed
  IfFileExists "$INSTDIR\current\*.*" 0 swap
  Rename "$INSTDIR\current" "$INSTDIR\previous"
  IfErrors failed
  swap:
  Rename "$INSTDIR\pending" "$INSTDIR\current"
  IfErrors rollback
  SetOutPath "$INSTDIR\current"
  CreateShortcut "$DESKTOP\${NAME}.lnk" "$INSTDIR\current\${APP}"
  CreateShortcut "$SMPROGRAMS\${NAME}.lnk" "$INSTDIR\current\${APP}"
  WriteRegStr HKCU "${REG}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${REG}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${REG}" "Publisher" "Ali Ahmadi"
  WriteRegStr HKCU "${REG}" "InstallLocation" "$INSTDIR\current"
  WriteRegStr HKCU "${REG}" "DisplayIcon" '"$INSTDIR\current\${APP}",0'
  WriteRegStr HKCU "${REG}" "UninstallString" '"$INSTDIR\current\Uninstall.exe"'
  WriteRegStr HKCU "${REG}" "QuietUninstallString" '"$INSTDIR\current\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${REG}" "EstimatedSize" ${SIZE_KB}
  WriteRegDWORD HKCU "${REG}" "NoModify" 1
  WriteRegDWORD HKCU "${REG}" "NoRepair" 1
  IfErrors registration
  IfFileExists "$INSTDIR\previous\MANIFEST.sha256" 0 done
  !insertmacro RemoveFiles "$INSTDIR\previous"
  Goto done
  registration:
  MessageBox MB_OK|MB_ICONEXCLAMATION "فایل‌ها نصب شدند اما ثبت برنامه یا ایجاد میانبر کامل نشد. نصب را بررسی کنید." /SD IDOK
  SetErrorLevel 4
  Abort
  rollback:
  IfFileExists "$INSTDIR\previous\MANIFEST.sha256" 0 failed
  Rename "$INSTDIR\previous" "$INSTDIR\current"
  failed:
  SetOutPath "$TEMP"
  !insertmacro RemoveFiles "$INSTDIR\pending"
  MessageBox MB_OK|MB_ICONSTOP "نصب یا آزمون بسته کامل نشد. فضای آزاد، دسترسی پوشه و سلامت فایل نصب را بررسی کنید." /SD IDOK
  SetErrorLevel 3
  Abort
  conflict:
  MessageBox MB_OK|MB_ICONSTOP "پوشهٔ نصب حاوی فایل‌های قبلی است. پیش از تلاش دوباره، پوشه‌های current و pending و previous را بررسی کنید." /SD IDOK
  SetErrorLevel 2
  Abort
  done:
SectionEnd

Section "Uninstall"
  SetOutPath "$TEMP"
  Delete "$DESKTOP\${NAME}.lnk"
  Delete "$SMPROGRAMS\${NAME}.lnk"
  !insertmacro RemoveFiles "$INSTDIR"
  DeleteRegKey HKCU "${REG}"
  RMDir "${DEST}"
SectionEnd

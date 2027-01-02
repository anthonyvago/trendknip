; NSIS hooks for the TrendKnip installer (SPECIFICATION.md, 4.2).
; Based on src-tauri/windows/installer-hooks.nsh from zhouxiaoka/autoclip (MIT),
; see THIRD_PARTY_NOTICES.md.
;
; An installation over an existing one only writes files; it never removes what
; the new version no longer has. Old Python modules would then stay importable
; next to newer ones. So: make sure the app is closed, end leftover background
; processes, and remove the old backend and its packages first.
;
; User data in %APPDATA%\TrendKnip is only deleted when the user ticks "Delete the
; application data" while uninstalling.

; Only programs inside the installation folder, never the user's own Python or
; FFmpeg. The folder goes through an environment variable, so PowerShell does not
; interpret special characters in it.
!macro TRENDKNIP_STOP_BUNDLED_PROCESSES
  System::Call 'Kernel32::SetEnvironmentVariable(t "TRENDKNIP_INSTDIR", t "$INSTDIR")i'
  nsExec::ExecToLog `powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$$root = [IO.Path]::GetFullPath($$env:TRENDKNIP_INSTDIR).TrimEnd([char]92) + [char]92; Get-CimInstance Win32_Process | Where-Object { $$_.ExecutablePath -and $$_.ExecutablePath.StartsWith($$root, [StringComparison]::OrdinalIgnoreCase) -and @('python.exe','ffmpeg.exe','ffprobe.exe','deno.exe') -contains $$_.Name.ToLower() } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force -ErrorAction SilentlyContinue }"`
  Pop $0
  Sleep 800
!macroend

!macro TRENDKNIP_REMOVE_OLD_FILES
  ${If} "$INSTDIR" != ""
    RMDir /r "$INSTDIR\resources\backend"
    RMDir /r "$INSTDIR\resources\python"
  ${EndIf}
!macroend

; The template only deletes the data of the window. The names of the keys come from
; SECRET_NAMES and OLD_SECRET_NAMES in backend/trendknip/config.py; keyring stores the newest one as
; "TrendKnip" and the others as "name@TrendKnip". 1 is CRED_TYPE_GENERIC.
!macro TRENDKNIP_DELETE_KEY TARGET
  System::Call 'advapi32::CredDeleteW(w "${TARGET}", i 1, i 0)'
!macroend

!macro TRENDKNIP_DELETE_USER_DATA
  SetShellVarContext current
  RMDir /r "$APPDATA\TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "anthropic@TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "openai@TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "gemini@TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "youtube_api_key@TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "pexels_api_key@TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "pixabay_api_key@TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "elevenlabs_api_key@TrendKnip"
  !insertmacro TRENDKNIP_DELETE_KEY "postiz_api_key@TrendKnip"
!macroend

!macro NSIS_HOOK_PREINSTALL
  !insertmacro CheckIfAppIsRunning "$INSTDIR\${MAINBINARYNAME}.exe" "${PRODUCTNAME}"
  !insertmacro TRENDKNIP_STOP_BUNDLED_PROCESSES
  !insertmacro TRENDKNIP_REMOVE_OLD_FILES
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  !insertmacro CheckIfAppIsRunning "$INSTDIR\${MAINBINARYNAME}.exe" "${PRODUCTNAME}"
  !insertmacro TRENDKNIP_STOP_BUNDLED_PROCESSES
!macroend

; Files the app created next to the program are not on the uninstaller's list.
; During an update ($UpdateMode) everything stays: the installer follows at once.
!macro NSIS_HOOK_POSTUNINSTALL
  ${If} $UpdateMode <> 1
  ${AndIf} "$INSTDIR" != ""
  ${AndIfNot} ${FileExists} "$INSTDIR\${MAINBINARYNAME}.exe"
    RMDir /r "$INSTDIR\resources"
    RMDir "$INSTDIR"
  ${EndIf}
  ${If} $DeleteAppDataCheckboxState = 1
  ${AndIf} $UpdateMode <> 1
    !insertmacro TRENDKNIP_DELETE_USER_DATA
  ${EndIf}
!macroend

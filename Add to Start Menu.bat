@echo off
set "APP=%~dp0MouseRecorder.exe"
if not exist "%APP%" goto missing
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Programs')+'\Mouse Recorder.lnk'); $s.TargetPath=$env:APP; $s.WorkingDirectory=Split-Path $env:APP; $s.Save()"
if errorlevel 1 goto failed
echo Done. Search "Mouse Recorder" in the Start menu.
pause
exit /b 0
:missing
echo MouseRecorder.exe was not found. Unzip the whole folder first, then run this again.
pause
exit /b 1
:failed
echo Could not create the shortcut.
pause
exit /b 1

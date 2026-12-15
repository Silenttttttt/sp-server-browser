@echo off
rem Windows launcher: opens the server browser without leaving a console window behind.
where pyw >nul 2>nul && (start "" pyw -3 -I "%~dp0launch.py" & exit /b)
where pythonw >nul 2>nul && (start "" pythonw -I "%~dp0launch.py" & exit /b)
python -I "%~dp0launch.py"

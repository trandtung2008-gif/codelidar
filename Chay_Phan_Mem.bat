@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "%~dp0PhanMem_QuanTrac_HamLo.py" %*
) else (
    where py.exe >nul 2>nul
    if errorlevel 1 (
        python "%~dp0PhanMem_QuanTrac_HamLo.py" %*
    ) else (
        py -3.12 "%~dp0PhanMem_QuanTrac_HamLo.py" %*
    )
)
set "hamlo_exit=%errorlevel%"
popd
exit /b %hamlo_exit%

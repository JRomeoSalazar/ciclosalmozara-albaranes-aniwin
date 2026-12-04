@echo off
rem Copia diaria de la base de datos de Aniwin (ver docs\04-copias-seguridad.md).
rem No hace falta activar ningun entorno virtual: este archivo elige el Python el solo.
rem   1. Si existe .venv en la carpeta del proyecto, usa su Python.
rem   2. Si no, usa el lanzador "py" de Windows y, si tampoco esta, "python".
rem PYTHONPATH apunta a src para que funcione aunque el proyecto no este instalado con pip.
rem Para --verificar hace falta pyodbc en ese Python: pip install pyodbc

cd /d "%~dp0.."
set "PYTHONPATH=%CD%\src"

if exist ".venv\Scripts\python.exe" (
    set "PYTHON=.venv\Scripts\python.exe"
) else (
    where py >nul 2>nul && (set "PYTHON=py -3") || (set "PYTHON=python")
)

%PYTHON% -m albaranes.backup --verificar
exit /b %ERRORLEVEL%

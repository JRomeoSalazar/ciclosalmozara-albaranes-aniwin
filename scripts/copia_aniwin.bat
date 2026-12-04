@echo off
rem Copia diaria de la base de datos de Aniwin (ver docs\04-copias-seguridad.md).
rem Se ejecuta desde la carpeta del proyecto con el Python del entorno virtual .venv.
cd /d "%~dp0.."
".venv\Scripts\python.exe" -m albaranes.backup --verificar
exit /b %ERRORLEVEL%

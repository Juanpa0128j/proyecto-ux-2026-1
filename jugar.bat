@echo off
REM --- Script para compilar y ejecutar juegos de BrickScript ---
setlocal EnableExtensions EnableDelayedExpansion

REM Limpia la pantalla para una ejecucion limpia
cls

REM Usa siempre la carpeta donde vive este .bat, aunque se lance desde otra ruta.
set "GAME_DIR=%~dp0"
if "%GAME_DIR:~-1%"=="\" set "GAME_DIR=%GAME_DIR:~0,-1%"
set "MODO_MENU=0"
set "GAME_NAME=%~1"

REM Verifica si se proporciono un nombre de juego.
if "%GAME_NAME%"=="" (
    echo.
    echo  Juegos disponibles:
    for %%G in ("%GAME_DIR%\games\*.brick") do echo    %%~nG
    echo.
    set "MODO_MENU=1"
    set /p "GAME_NAME=Escribe el nombre del juego y pulsa Enter: "
    if "!GAME_NAME!"=="" exit /b 0
)

REM Busca Python 2.7. El proyecto original fue escrito para Python 2.
set "PYTHON_EXE="

if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('py -2.7 -c "import sys; print sys.executable" 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)

if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE (
            "%%P" -c "import sys; sys.exit(0 if sys.version_info[0] == 2 else 1)" >nul 2>nul
            if not errorlevel 1 set "PYTHON_EXE=%%P"
        )
    )
)

if not defined PYTHON_EXE (
    if exist "C:\Python27\python.exe" set "PYTHON_EXE=C:\Python27\python.exe"
)

if not defined PYTHON_EXE (
    echo.
    echo !!! No se encontro Python 2.7. !!!
    echo Instala Python 2.7 o revisa que este disponible con py -2.7 o python.
    if "%MODO_MENU%"=="1" pause
    exit /b 1
)

if not exist "%GAME_DIR%\games\%GAME_NAME%.brick" (
    echo.
    echo !!! No existe el juego "%GAME_NAME%". !!!
    echo Juegos disponibles:
    for %%G in ("%GAME_DIR%\games\*.brick") do echo   %%~nG
    echo.
    if "%MODO_MENU%"=="1" pause
    exit /b 1
)

REM --- FASE 1: COMPILACION ---
echo Compilando el juego: %GAME_NAME%...
echo ----------------------------------

REM Ejecuta el compilador de Python.
"%PYTHON_EXE%" "%GAME_DIR%\compiler.py" "%GAME_DIR%\games\%GAME_NAME%.brick"

REM Verifica si el comando anterior (la compilacion) fallo.
if errorlevel 1 (
    echo.
    echo !!! Ocurrio un error durante la compilacion. !!!
    echo Revisa los mensajes de error de arriba.
    if "%MODO_MENU%"=="1" pause
    exit /b 1
)

echo.
echo Compilacion exitosa. Iniciando el juego...
echo ----------------------------------

REM --- FASE 2: EJECUCION ---
REM Ejecuta el motor del juego.
"%PYTHON_EXE%" "%GAME_DIR%\runtime.py" "%GAME_DIR%\games\%GAME_NAME%.json"
set "GAME_EXIT=%ERRORLEVEL%"

REM Fin del script.
echo.
echo El juego se ha cerrado.
if "%MODO_MENU%"=="1" pause
exit /b %GAME_EXIT%

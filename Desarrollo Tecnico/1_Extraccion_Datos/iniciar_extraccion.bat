@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Extraccion de datos - Trabajo de Grado

rem --- 0. Verificar requisitos (Python real, Node.js y Google Chrome) ---
rem "python" puede ser solo el acceso directo de la Microsoft Store: se prueba ejecutandolo.
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY (python -c "import sys" >nul 2>nul && set "PY=python")
if not defined PY (
  echo.
  echo  [X] No se encontro Python instalado.
  echo      Instalalo desde https://www.python.org/downloads/
  echo      IMPORTANTE: en el instalador marca "Add python.exe to PATH".
  echo      Luego vuelve a hacer doble clic en este archivo.
  echo.
  pause
  exit /b 1
)
node --version >nul 2>nul
if errorlevel 1 (
  echo.
  echo  [X] No se encontro Node.js ^(lo necesitan Lighthouse, Pa11y e IBM^).
  echo      Instala la version LTS desde https://nodejs.org
  echo      Luego vuelve a hacer doble clic en este archivo.
  echo.
  pause
  exit /b 1
)
if not exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" if not exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" if not exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" (
  echo.
  echo  [X] No se encontro Google Chrome. Instalalo desde https://www.google.com/chrome
  echo.
  pause
  exit /b 1
)
echo [OK] Python, Node.js y Chrome encontrados.

echo [1/2] Instalando librerias de Python (pandas, numpy, requests, scipy)...
%PY% -m pip install --disable-pip-version-check -q pandas numpy requests scipy
if errorlevel 1 (
  echo.
  echo  [X] Fallo la instalacion de librerias. Copia el error de arriba y envialo.
  pause
  exit /b 1
)

rem Las rondas se repiten: al terminar cada una, la ventana espera (sin dejar que el computador se suspenda)
rem a que aparezca sitios_a_evaluar\relanzar.txt (hay reservas nuevas: otra ronda) o sitios_a_evaluar\terminar.txt (fin).
if exist "sitios_a_evaluar\relanzar.txt" del "sitios_a_evaluar\relanzar.txt"
if exist "sitios_a_evaluar\terminar.txt" del "sitios_a_evaluar\terminar.txt"

:ronda
echo [2/2] Iniciando la extraccion de los 1.000 sitios.
echo      No cierres esta ventana. El computador no se suspende mientras corre.
echo      Si se interrumpe, vuelve a hacer doble clic: retoma donde quedo.
rem Ejecuta las celdas de codigo del notebook, en orden (el notebook es el unico codigo de la etapa)
%PY% -X utf8 -u -c "import json; nb=json.load(open('1_Extraccion_Datos.ipynb', encoding='utf-8')); exec(compile(chr(10).join(''.join(c['source']) for c in nb['cells'] if c['cell_type']=='code'), '1_Extraccion_Datos.ipynb', 'exec'))"
if errorlevel 1 (
  echo.
  echo  [X] La ronda se detuvo con un error. Revisa resultados\log_extraccion.txt
)

echo.
echo Ronda terminada (%date% %time%). Revisa en resultados\log_extraccion.txt la tabla "Verificacion de las tres herramientas".
echo Esperando revision: se agregan reservas y aparece sitios_a_evaluar\relanzar.txt, o sitios_a_evaluar\terminar.txt si ya esta completa.
echo Puedes cerrar esta ventana si quieres detener la extraccion.
rem Espera sin dejar que Windows suspenda el computador; si Python no pudiera esperar, espera el propio .bat
%PY% -c "import ctypes, os, time; ctypes.windll.kernel32.SetThreadExecutionState(0x80000001); [time.sleep(60) for _ in iter(lambda: os.path.exists('sitios_a_evaluar/relanzar.txt') or os.path.exists('sitios_a_evaluar/terminar.txt'), True)]"
:esperar
if exist "sitios_a_evaluar\terminar.txt" goto terminar
if exist "sitios_a_evaluar\relanzar.txt" goto relanzar
timeout /t 60 /nobreak >nul
goto esperar

:relanzar
del "sitios_a_evaluar\relanzar.txt"
echo.
echo Se agregaron reservas: empieza otra ronda.
goto ronda

:terminar
del "sitios_a_evaluar\terminar.txt"
:fin
echo.
echo Proceso terminado. Revisa resultados\resumen.csv y resultados\estructura.csv
pause

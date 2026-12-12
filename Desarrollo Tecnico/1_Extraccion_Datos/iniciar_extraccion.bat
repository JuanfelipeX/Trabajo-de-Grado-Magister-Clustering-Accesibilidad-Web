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

echo [2/2] Iniciando la extraccion de los 1.000 sitios.
echo      No cierres esta ventana ni suspendas el computador.
echo      Si se interrumpe, vuelve a hacer doble clic: retoma donde quedo.
rem Ejecuta las celdas de codigo del notebook, en orden (el notebook es el unico codigo de la etapa)
%PY% -X utf8 -u -c "import json; nb=json.load(open('1_Extraccion_Datos.ipynb', encoding='utf-8')); exec(compile(chr(10).join(''.join(c['source']) for c in nb['cells'] if c['cell_type']=='code'), '1_Extraccion_Datos.ipynb', 'exec'))"
if errorlevel 1 (
  echo.
  echo  [X] La extraccion se detuvo con un error. Revisa resultados\log_extraccion.txt
  pause
  exit /b 1
)

echo.
echo Proceso terminado. Revisa sitios_a_evaluar\, resultados\resumen.csv y resultados\estructura.csv
pause

@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Transformacion de datos - Trabajo de Grado

rem --- Verificar Python (el acceso directo de la Microsoft Store no sirve: se prueba ejecutandolo) ---
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY (python -c "import sys" >nul 2>nul && set "PY=python")
if not defined PY (
  echo.
  echo  [X] No se encontro Python instalado. Instalalo desde https://www.python.org/downloads/
  echo      marcando "Add python.exe to PATH", y vuelve a hacer doble clic en este archivo.
  echo.
  pause
  exit /b 1
)

echo [1/2] Instalando librerias de Python (pandas, numpy, scipy)...
%PY% -m pip install --disable-pip-version-check -q pandas numpy scipy
if errorlevel 1 (
  echo.
  echo  [X] Fallo la instalacion de librerias. Copia el error de arriba y envialo.
  pause
  exit /b 1
)

echo [2/2] Ejecutando la transformacion (todas las celdas del notebook, en orden)...
echo.
%PY% -X utf8 -u -c "import json; nb=json.load(open('2_Transformacion_Datos.ipynb', encoding='utf-8')); exec(compile(chr(10).join(''.join(c['source']) for c in nb['cells'] if c['cell_type']=='code'), '2_Transformacion_Datos.ipynb', 'exec'))"
if errorlevel 1 (
  echo.
  echo  [X] La transformacion se detuvo con un error. Copia el mensaje de arriba y envialo.
  pause
  exit /b 1
)

echo.
echo Proceso terminado. Revisa resultados\dataset_consolidado.csv y resultados\diccionario_variables.csv
pause

@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Extraccion de datos - Trabajo de Grado

where python >nul 2>nul && (set "PY=python") || (set "PY=py")

echo [1/2] Instalando librerias de Python (pandas, numpy, requests, scipy)...
%PY% -m pip install --disable-pip-version-check -q pandas numpy requests scipy

echo [2/2] Iniciando la extraccion de los 1.000 sitios.
echo      No cierres esta ventana ni suspendas el computador.
echo      Si se interrumpe, vuelve a hacer doble clic: retoma donde quedo.
%PY% -X utf8 -u ejecutar_extraccion.py

echo.
echo Proceso terminado. Revisa la carpeta resultados\muestra_1000\Verificacion
pause

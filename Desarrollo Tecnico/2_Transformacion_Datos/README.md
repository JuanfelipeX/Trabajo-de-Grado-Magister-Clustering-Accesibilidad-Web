# 2. Transformación de datos

**Qué hace:** limpia los reportes de cada herramienta, construye las variables analíticas, arma el dataset consolidado, aplica la transformación logarítmica exploratoria, trata faltantes y outliers, y estandariza.

- **Entrada:** reportes JSON de `1. Obtencion/` (Drive).
- **Salida:** CSV limpios por herramienta (`2. Limpieza/`) y `dataset_consolidado*.csv` (`4. Dataset_Consolidado/`).
- **Configuración:** `config/variables_consolidadas.json` define las variables del dataset (nombre, descripción, criterio WCAG).

> ⚠️ Pendiente: este notebook todavía lee los reportes de Axe y la muestra de 250 sitios. Hay que adaptarlo a la nueva tercera herramienta y a la salida nueva de la etapa 1 (`1_Extraccion_Datos/resultados/`: `muestra_final.csv` y las carpetas `Pa11y/`, `Lighthouse/` e `IBM/`).

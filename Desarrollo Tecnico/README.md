# Desarrollo técnico

Cada etapa del proyecto vive en su propia carpeta, con su notebook, su configuración y un README que explica qué hace, qué recibe y qué entrega.

| Carpeta | Qué hace | Entrada | Salida |
|---|---|---|---|
| `1_Extraccion_Datos/` | Arma la muestra de sitios web colombianos, la verifica con el agente y extrae los reportes de las herramientas de accesibilidad | Registros oficiales y listas de candidatos (`config/`) | Reportes JSON por herramienta y muestra final (Drive: `1. Obtencion/`) |
| `2_Transformacion_Datos/` | Limpia los reportes, construye las variables y el dataset consolidado, trata outliers y estandariza | Reportes JSON de la etapa 1 | `dataset_consolidado_estandarizado.csv` |
| `3_EDA/` | Análisis exploratorio: correlaciones, PCA exploratorio, reglas de asociación, perfiles | Datasets de la etapa 2 | Gráficas y tablas (Drive: `3. Visualizacion/`) |
| `4_Clustering/` | PCA, K-Means, DBSCAN y (pendiente) jerárquico, con sus métricas | Dataset estandarizado | Asignaciones y métricas (Drive: `5. Clustering/`) |
| `5_Analisis_Clusters/` | *Pendiente.* Interpretación de los clusters y datasets para el dashboard | Asignaciones de la etapa 4 | Datasets del dashboard |
| `6_Dashboard/` | *Pendiente.* Página web interactiva con KPIs y resultados | Datasets de la etapa 5 | Sitio web |

`Codigo_Clasificacion_Sitios_Accesibilidad_revisado.ipynb` es el notebook original. Se conserva sin cambios como referencia.

Los datos generados (reportes, CSV, gráficas) se guardan en Google Drive (`Trabajo de Grado/Archivos_Generados/`), no en el repositorio.

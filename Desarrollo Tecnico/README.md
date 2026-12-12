# Desarrollo técnico

Cada etapa del proyecto vive en su propia carpeta, con su notebook, su configuración y un README que explica qué hace, qué recibe y qué entrega.

| Carpeta | Qué hace | Entrada | Salida |
|---|---|---|---|
| `1_Extraccion_Datos/` | Evalúa 1.000 sitios web colombianos (200 por sector) con Pa11y, Lighthouse e IBM Equal Access y cuenta su estructura | Listados `sitios_a_evaluar/` | Reportes JSON por herramienta y `resultados/estructura.csv` |
| `2_Transformacion_Datos/` | Cuenta las fallas por barrera y herramienta y construye las variables (tasas, gravedad, tipo de problema, estructura) | Reportes de la etapa 1 | `resultados/dataset_consolidado.csv` |
| `3_EDA/` | *Por adaptar al dataset nuevo.* Análisis exploratorio | Dataset de la etapa 2 | Gráficas y tablas |
| `4_Clustering/` | *Por adaptar al dataset nuevo.* K-Means, DBSCAN y jerárquico con silueta, Davies-Bouldin, comparación con el azar y estabilidad | Dataset de la etapa 2 | Asignaciones y métricas |
| `5_Analisis_Clusters/` | *Pendiente.* Interpretación de los clusters y datasets para el dashboard | Asignaciones de la etapa 4 | Datasets del dashboard |
| `6_Dashboard/` | *Pendiente.* Página web interactiva con KPIs y resultados | Datasets de la etapa 5 | Sitio web |

`Codigo_Clasificacion_Sitios_Accesibilidad_revisado.ipynb` es el notebook original. Se conserva sin cambios como referencia.

Todo se ejecuta en local. Los CSV de resultados se suben a GitHub; los reportes crudos de las herramientas (más de 1 GB) se quedan en el computador.

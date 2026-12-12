# 2. Transformación de datos

**Qué hace:** convierte los reportes de la etapa 1 en un dataset con **una fila por sitio** y variables definidas según WCAG 2.2.

| Archivo o carpeta | Para qué sirve |
|---|---|
| `iniciar_transformacion.bat` | Doble clic en Windows: ejecuta todo el notebook de una vez |
| `2_Transformacion_Datos.ipynb` | Notebook de la etapa: lee los reportes, cuenta las fallas, calcula las variables y guarda el dataset |
| `config/barreras.json` | Las 6 barreras: qué regla de cada herramienta cuenta en cada una, su criterio WCAG, su severidad y su peso |
| `config/criterios_wcag.csv` | Los 86 criterios de WCAG 2.2 y cuáles puede evaluar cada herramienta (automático, semiautomático o manual) |
| `resultados/dataset_consolidado.csv` | El dataset: una fila por sitio aprobado |
| `resultados/diccionario_variables.csv` | Qué es cada variable, su tipo, su criterio WCAG y su uso |

**Entrada:** `../1_Extraccion_Datos/sitios_a_evaluar/` (sitios con `estado = ok`), `../1_Extraccion_Datos/resultados/Pa11y|Lighthouse|IBM/` y `../1_Extraccion_Datos/resultados/estructura.csv`.

## Las barreras

Una **barrera** es la misma comprobación hecha por las herramientas. Solo se usan las que las herramientas miden de forma consistente (acuerdo entre herramientas medido con Spearman en el notebook).

| Barrera | Criterio WCAG | Severidad (Lighthouse) | Peso Lighthouse | Herramientas |
|---|---|---|---|---|
| Texto con bajo contraste | 1.4.3 | Seria | 7 | Pa11y, Lighthouse, IBM |
| Enlaces sin nombre accesible | 2.4.4, 4.1.2 | Seria | 7 | Pa11y, Lighthouse, IBM |
| Imágenes sin texto alternativo | 1.1.1 | Crítica | 10 | Pa11y, Lighthouse, IBM |
| Botones y campos sin nombre | 4.1.2, 1.3.1, 3.3.2 | Crítica | 10 | Pa11y, Lighthouse, IBM |
| Foco dentro de contenido oculto | 4.1.2 | Seria | 7 | Lighthouse, IBM |
| Nombre que no contiene el texto visible | 2.5.3 | Seria | 0 | Lighthouse, IBM |

Solo se cuentan **fallas seguras**: errores de Pa11y, auditorías de Lighthouse con puntaje 0 y violaciones de IBM. Las posibles fallas de IBM, las advertencias y las revisiones manuales no se cuentan. Se descartaron como variables: idioma y título de la página (casi ningún sitio falla), iframes sin título (Pa11y cuenta iframes invisibles), ARIA mal usado (las herramientas no coinciden) y tamaño de objetivos táctiles (las herramientas no coinciden).

## Las variables

| Grupo | Variables | Tipo | Uso |
|---|---|---|---|
| Tasas de incumplimiento (4) | `tasa_contraste`, `tasa_enlaces_sin_nombre`, `tasa_imagenes_sin_alternativa`, `tasa_controles_sin_nombre`: % de elementos de ese tipo que fallan | Continua (0–100) | Clustering |
| Gravedad (1) | `gravedad`: las 4 tasas ponderadas por el peso de Lighthouse | Continua (0–100) | Clustering |
| Tipo de problema (4) | `proporcion_<barrera>`: % de la gravedad que aporta cada barrera | Continua (0–100) | Clustering |
| Barreras complementarias (2) | `densidad_foco_en_oculto`, `tasa_nombre_sin_texto_visible` | Continua | Describir los grupos |
| Estructura y semántica (10) | landmarks usados, saltos de encabezado, densidad de encabezados, densidad de ARIA, elementos y profundidad del DOM, interactividad, campos de formulario, densidad de imágenes, scripts | Discretas y continuas | Describir los grupos |
| Fallas por herramienta (16) | `<barrera>_pa11y`, `<barrera>_lighthouse`, `<barrera>_ibm` | Discreta (conteo) | Comparar herramientas |
| Contexto | sector, subsector, puntaje de Lighthouse, elementos del DOM según IBM | — | Describir los grupos |

La **gravedad** es un índice inspirado en WAQM, no WAQM: WAQM necesita los elementos que pasan cada regla, y las herramientas solo reportan los que fallan.

Si el conteo de estructura vio menos del 25 % de los elementos que vio IBM, la página cargó incompleta (anti-bots o carga lenta) y ese sitio queda sin tasas (`conteo_valido = False`).

## Cómo ejecutarlo

Doble clic en `iniciar_transformacion.bat` (o abrir el notebook y ejecutar todas las celdas). Tarda 1 a 2 minutos. Hay que correrlo cuando termine la extracción, para que el dataset tenga los 1.000 sitios.

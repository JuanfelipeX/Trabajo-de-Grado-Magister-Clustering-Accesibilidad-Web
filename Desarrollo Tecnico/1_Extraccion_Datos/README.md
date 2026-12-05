# 1. Extracción de datos

**Qué hace:** audita 1.000 sitios web colombianos (**200 por sector**: Salud, Educación, Financiero, Tecnología y E-commerce) con tres herramientas gratuitas de motores distintos: **Pa11y** (HTML_CodeSniffer), **Lighthouse** (axe-core) e **IBM Equal Access** (motor de IBM).

| Archivo | Para qué sirve |
|---|---|
| `config/candidatos/<sector>.csv` | **El listado de 200 sitios del sector** (se abre en Excel). El agente lo mantiene actualizado |
| `1_Extraccion_Datos.ipynb` | Notebook de la etapa |
| `ejecutar_extraccion.py` | El mismo código del notebook en un solo script, para la corrida larga. Se genera desde el notebook |
| `iniciar_extraccion.bat` | Doble clic en Windows: revisa que estén Python, Node.js y Chrome, instala librerías y lanza la extracción |
| `resultados/` | Salida de la etapa (ver abajo) |

## Cómo ejecutarlo (Windows)

Requisitos: Python 3 (marcando "Add python.exe to PATH" al instalarlo), Node.js LTS y Google Chrome.

1. Doble clic en `iniciar_extraccion.bat`.
2. Dejar la ventana abierta y el computador sin suspender (tarda varias horas).
3. Si se interrumpe, volver a hacer doble clic: sigue con los sitios pendientes.

El avance se ve en la ventana y en `resultados/log_extraccion.txt`.

## El listado

Cada fila: `nombre`, `url`, `subsector`, `fuente` (de dónde salió el sitio), `origen_confianza`, `nota`, y lo que llena el agente: `estado` (**ok** = pasó las tres herramientas, **pendiente** = falta auditarlo, **suplente** = reemplazo disponible, no cuenta en los 200), `reintentos`, `url_auditada` y `fecha_auditoria`.

- **Estratificado por subsector:** cada sector tiene sus cupos por subsector (por ejemplo, 20 bancos y 63 entidades públicas financieras), definidos en el notebook (`SUBSECTORES`).
- **Origen colombiano:** solo organizaciones fundadas en Colombia. Las filiales de grupos extranjeros (Claro, BBVA, Falabella…) están en `EXCLUIDOS` y nunca entran.
- **Cómo se armó la primera vez:** las listas elaboradas para este trabajo se ordenaron al azar (semilla 2026) y llenaron los cupos de su subsector; las que sobraban quedaron de suplentes. Los hospitales públicos, las entidades públicas y la educación superior se completaron con los registros oficiales del **DAFP** (Función Pública) y del **SNIES** (Ministerio de Educación). Lo que faltaba se buscó en internet.

## Agente verificador

Recorre el listado **sitio por sitio**. Cada sitio pasa seguido, en pocos minutos y sobre la misma versión de la página, por:

1. **Prechequeo:** responde, es HTML, no está en venta, no redirige a otro país, **está en español** y (salvo DAFP y SNIES) muestra alguna señal de Colombia (dominio .co, la palabra Colombia, NIT o teléfono +57). En E-commerce encontrado en internet, además, tiene tienda en línea.
2. **Pa11y**, 3. **Lighthouse**, 4. **IBM Equal Access:** cada herramienta entrega un reporte válido, con contenido y que no sea una pantalla anti-bots.
5. **Consistencia:** las tres auditaron la misma página (mismo dominio final, títulos parecidos y tamaño de página similar).

**Si un sitio falla en cualquier paso, sale del listado** (queda en `resultados/descartes.csv` con el paso y el motivo) **y entra un reemplazo del mismo subsector**: primero un suplente; si no hay, uno nuevo **buscado en internet** (DuckDuckGo o Bing, con frases como *"Bancos Colombia sitio oficial"*). Solo se toman páginas de inicio que nunca hayan estado en el listado (no artículos, listas, noticias, directorios ni redes sociales). El reemplazo se audita igual. Si internet no da más para ese subsector, el reemplazo sale de otro subsector del mismo sector, para que cada sector siempre tenga 200.

- **Fallas temporales** (timeout, error 5xx): se reintentan hasta 2 veces antes de descartar el sitio.
- **Ventana de tiempo:** un sitio aprobado hace más de 30 días se vuelve a auditar.
- Los sitios encontrados en internet tienen `fuente = Búsqueda web: "…"`. Su origen colombiano solo se comprueba por las señales de Colombia, así que conviene revisarlos a mano.

## Prueba de estabilidad

Con la muestra completa, el notebook vuelve a auditar al azar el 5 % de los sitios (unos 50) y compara las dos mediciones. Sirve para mostrar en la metodología que las herramientas dan resultados repetibles: si una diera 70 un día y 40 al otro para la misma página, sus datos no serían confiables. Se reporta la correlación de Spearman, la diferencia relativa mediana y el % de sitios que cambian menos de 10 %.

## Resultados (`resultados/`)

| Archivo | Contenido | ¿GitHub? |
|---|---|---|
| `muestra_final.csv` | Los 1.000 sitios aprobados con su fuente, URL auditada y resumen de cada herramienta | Sí |
| `descartes.csv` | Cada sitio que salió del listado: paso, motivo y sitio que lo reemplazó | Sí |
| `resumen.csv` | Por sector: aprobados, descartes por paso y reemplazos encontrados en internet | Sí |
| `estabilidad/estabilidad.csv` | Resultado de la prueba de estabilidad | Sí |
| `Pa11y/`, `Lighthouse/`, `IBM/` | Reportes JSON de cada herramienta, por sector (entrada de la etapa 2) | No (pesan más de 1 GB) |
| `fuentes/` | Copia de DAFP y SNIES descargados | No |
| `log_extraccion.txt` | Registro de la corrida | No |

## Herramientas y costo

Las tres son gratuitas y de código abierto. Se descartaron WAVE (su API cuesta unos USD 75 para esta muestra) y Axe (usa el mismo motor que Lighthouse, así que no aporta una medición independiente).

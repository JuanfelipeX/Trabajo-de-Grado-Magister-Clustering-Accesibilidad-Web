# 1. Extracción de datos

**Qué hace:** evalúa 1.000 sitios web colombianos (**200 por sector**: Salud, Educación, Financiero, Tecnología y E-commerce) con tres herramientas gratuitas de motores distintos: **Pa11y** (HTML_CodeSniffer), **Lighthouse** (axe-core) e **IBM Equal Access** (motor de IBM).

| Archivo o carpeta | Para qué sirve |
|---|---|
| `sitios_a_evaluar/` | **Los 200 sitios de cada sector** (`salud.csv`, `educacion.csv`, `financiero.csv`, `tecnologia.csv`, `ecommerce.csv`). Se abren en Excel |
| `1_Extraccion_Datos.ipynb` | Notebook de la etapa: es el único código (el `.bat` ejecuta sus celdas en orden) |
| `iniciar_extraccion.bat` | Doble clic en Windows: revisa que estén Python, Node.js y Chrome y ejecuta el notebook (evaluación y, al final, conteo de estructura) |
| `resultados/` | Lo que produce la etapa (ver abajo) |

## Cómo ejecutarlo (Windows)

Requisitos: Python 3 (marcando "Add python.exe to PATH" al instalarlo), Node.js LTS y Google Chrome.

1. Doble clic en `iniciar_extraccion.bat`.
2. Dejar la ventana abierta y el computador sin suspender (tarda varias horas).
3. Si se interrumpe, volver a hacer doble clic: sigue con los sitios pendientes.

## Flujo

1. El agente toma cada sitio del listado y lo evalúa con **Pa11y, Lighthouse e IBM Equal Access**, uno detrás de otro.
2. Si pasa las tres, queda en el listado con `estado = ok`.
3. Si no carga o **falla en cualquiera de las tres**, **se borra del listado** (queda registrado en `resultados/descartes.csv` con el motivo) y el agente **busca en internet otro sitio del mismo subsector** (DuckDuckGo o Bing), lo agrega al listado y lo evalúa igual.
4. Termina cuando los 200 sitios de cada sector están en `ok`.
5. Al final, el notebook abre cada sitio aprobado una vez más y cuenta sus imágenes, enlaces, botones, campos, textos, encabezados, landmarks, atributos ARIA y tamaño del DOM. Esos totales son el denominador de las tasas de la etapa 2 (por ejemplo, % de imágenes sin texto alternativo).

Antes de las herramientas se hace un **prechequeo** rápido: la página responde, está en español, no está en venta, no redirige a otro país y muestra alguna señal de Colombia (dominio .co, la palabra Colombia, NIT o teléfono +57). Al final se comprueba que las tres herramientas evaluaron **la misma página**.

## Balance por subsector

Cada sector está repartido en partes **casi iguales** entre sus subsectores, para que la muestra sea variada. Si un subsector no tiene suficientes organizaciones colombianas (por ejemplo, hay pocas aseguradoras de origen colombiano), los cupos que faltan se reparten entre los demás.

| Sector | Subsectores (número de sitios) |
|---|---|
| **Salud** | EPS (24), Clínicas y hospitales privados (28), Medicina prepagada, ambulancias y fundaciones de salud (19), Cajas de compensación familiar (27), Droguerías y farmacias (18), Laboratorios farmacéuticos y clínicos (20), Odontología, óptica, diagnóstico y salud mental (16), Hospitales públicos (ESE) (28), Entidades públicas de salud (20) |
| **Educación** | Idiomas, preuniversitarios y educación virtual (15), Colegios (33), Universidades públicas (33), Universidades privadas (34), Instituciones universitarias (34), Instituciones tecnológicas y técnicas (33), Entidades públicas de educación (18) |
| **Financiero** | Bancos (22), Financiamiento, microcrédito y crédito de consumo (26), Aseguradoras (18), Fiduciarias, valores y pensiones (29), Cooperativas (34), Fintech y pagos (40), Entidades públicas financieras (31) |
| **Tecnología** | Operadores de telecomunicaciones e internet (24), Software y servicios de TI (50), Ciberseguridad, certificación digital e infraestructura (19), Ecosistema, gremios y hardware (26), Medios de comunicación digitales (51), Entidades públicas TIC y de ciencia (30) |
| **E-commerce** | Retail, supermercados y tecnología (28), Hogar, muebles y ferretería (28), Moda, calzado y accesorios (30), Belleza, cuidado personal y mascotas (25), Alimentos, bebidas y restaurantes (30), Deportes, juguetes, libros y entretenimiento (30), Marketplaces, delivery, viajes y servicios en línea (29) |

**Un reemplazo siempre es del mismo subsector**, así el balance no cambia: si falla un colegio, entra otro colegio; si falla un banco, entra otro banco. Las búsquedas usan frases como *"Bancos Colombia sitio oficial"* o *"Bancos Medellín"*, solo toman páginas de inicio que nunca hayan estado en el listado (no artículos, listas, noticias, directorios ni redes sociales) y, en los subsectores privados, nunca páginas del gobierno.

Antes de aceptar un candidato, el agente **abre su página de inicio y comprueba** que:
- **es del subsector:** el título, la descripción o el texto principal mencionan palabras propias del subsector (por ejemplo, "caja de compensación" o "subsidio familiar" para Cajas de compensación, no solo "cajas");
- **es colombiano:** dominio `.co` o la página menciona Colombia, un NIT o un teléfono +57;
- **no es un artículo ni un directorio:** títulos como "qué es…", "significado", "tipos de", "guía", "buscador", "mejores" o "listado" se rechazan.

Las palabras de cada subsector están en `PALABRAS_SUBSECTOR`, en el notebook.

## El listado

| Columna | Qué es |
|---|---|
| `nombre`, `url`, `subsector` | El sitio y su subsector |
| `fuente` | De dónde salió: SNIES (Ministerio de Educación), lista elaborada para este trabajo o `Búsqueda web: "…"` si lo encontró el agente |
| `nota` | Ciudad u origen de la organización |
| `estado` | **pendiente** (falta evaluarlo) u **ok** (pasó las tres herramientas) |
| `fecha_evaluacion` | Cuándo pasó las tres herramientas |

**Origen colombiano:** solo organizaciones fundadas en Colombia. Las filiales de grupos extranjeros (Claro, BBVA, Falabella…) nunca entran. Los sitios encontrados en internet solo se comprueban por sus señales de Colombia, así que conviene revisarlos a mano (se reconocen por la `fuente`).

## Prueba de estabilidad

Con la muestra completa, el notebook vuelve a evaluar al azar el 5 % de los sitios (unos 50) y compara las dos mediciones: si una herramienta diera 70 un día y 40 al otro para la misma página, sus datos no serían confiables. Se reporta la correlación de Spearman, la diferencia relativa mediana y el % de sitios que cambian menos de 10 %.

## Resultados (`resultados/`)

| Archivo | Contenido | ¿GitHub? |
|---|---|---|
| `descartes.csv` | Cada sitio borrado del listado: paso, motivo y sitio que lo reemplazó | Sí |
| `estructura.csv` | Conteo de estructura de cada sitio aprobado (entrada de la etapa 2) | Sí |
| `resumen.csv` | Por sector: aprobados, reemplazos encontrados en internet y descartes por paso | Sí |
| `estabilidad/estabilidad.csv` | Resultado de la prueba de estabilidad | Sí |
| `Pa11y/`, `Lighthouse/`, `IBM/` | Reportes de cada herramienta, por sector (entrada de la etapa 2) | No (pesan más de 1 GB) |
| `log_extraccion.txt` | Registro de la corrida | No |

## Herramientas y costo

Las tres son gratuitas y de código abierto. Se descartaron WAVE (su API cuesta unos USD 75 para esta muestra) y Axe (usa el mismo motor que Lighthouse, así que no aporta una medición independiente).

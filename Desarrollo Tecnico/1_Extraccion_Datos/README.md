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

**Ciclo de revisión.** Al terminar cada ronda, la ventana no se cierra: queda esperando (sin dejar que el computador se suspenda) a que aparezca uno de dos archivos en `sitios_a_evaluar/`:
- `relanzar.txt`: se agregaron sitios de reserva a los listados (por ejemplo, para reemplazar los que fallaron); la ventana lo borra y corre otra ronda solo con los pendientes.
- `terminar.txt`: la muestra está completa; la ventana lo borra y termina.

Así la extracción puede seguir sola durante la noche mientras alguien revisa los resultados de cada ronda y agrega reservas. Para detenerla en cualquier momento basta con cerrar la ventana.

## Flujo

1. El agente toma cada sitio del listado y lo evalúa con **Pa11y, Lighthouse e IBM Equal Access**, uno detrás de otro. Evalúa **4 sitios a la vez** (`SITIOS_EN_PARALELO`).
2. Si pasa las tres, queda en el listado con `estado = ok`.
3. Si no carga o **falla en cualquiera de las tres**, **se borra del listado** (queda registrado en `resultados/descartes.csv` con el motivo) y entra en su lugar un sitio de **reserva** del mismo listado (`estado = reserva`): primero uno del mismo subsector y, si ya no quedan, uno del mismo sector.
4. Termina cuando los 200 sitios de cada sector están en `ok`.
5. **Verificación de las tres herramientas:** cada sitio aprobado debe tener su reporte en Pa11y, Lighthouse e IBM, en la carpeta de su sector. Se borran los reportes de sitios que ya no están aprobados y los `.tmp`; si a un aprobado le falta un reporte, vuelve a `pendiente`. El log muestra una tabla con los aprobados y los reportes de cada herramienta por sector, que deben coincidir.
6. Al final, el notebook abre cada sitio aprobado una vez más y cuenta sus imágenes, enlaces, botones, campos, textos, encabezados, landmarks, atributos ARIA y tamaño del DOM. Esos totales son el denominador de las tasas de la etapa 2 (por ejemplo, % de imágenes sin texto alternativo).

Antes de las herramientas se hace un **prechequeo** rápido: la página responde, está en español, no está en venta, no redirige a otro país y muestra alguna señal de Colombia (dominio .co, la palabra Colombia, NIT o teléfono +57). Al final se comprueba que las tres herramientas evaluaron **la misma página**.

Si la página no responde o el dominio no resuelve, el prechequeo lo intenta tres veces (también con y sin `www.`). Las fallas de red, de DNS o del navegador (página de error de Chrome, *Runtime error* de Lighthouse) se tratan como **temporales**: el sitio se reintenta más tarde, hasta `MAX_REINTENTOS_TEMPORALES = 3` veces, antes de descartarlo. Una página que declara `lang="es"` se acepta como española.

**Caídas de internet:** antes de descartar un sitio porque "no responde" o "el dominio no existe", el agente prueba si hay internet con sitios de control (Google, gov.co, Bancolombia). Si tampoco responden, el problema es la conexión del computador, no el sitio: la evaluación se pausa hasta que vuelva el internet y el sitio se evalúa de nuevo, sin contarlo como intento. Se evalúan 4 sitios a la vez para no saturar la conexión.

## Balance por subsector

Cada sector está repartido en partes **casi iguales** entre sus subsectores, para que la muestra sea variada. Si un subsector no tiene suficientes organizaciones colombianas (por ejemplo, hay pocas aseguradoras de origen colombiano), los cupos que faltan se reparten entre los demás.

| Sector | Subsectores (número de sitios) |
|---|---|
| **Salud** | EPS (24), Clínicas y hospitales privados (28), Medicina prepagada, ambulancias y fundaciones de salud (19), Cajas de compensación familiar (27), Droguerías y farmacias (18), Laboratorios farmacéuticos y clínicos (20), Odontología, óptica, diagnóstico y salud mental (16), Hospitales públicos (ESE) (28), Entidades públicas de salud (20) |
| **Educación** | Idiomas, preuniversitarios y educación virtual (15), Colegios (33), Universidades públicas (33), Universidades privadas (34), Instituciones universitarias (34), Instituciones tecnológicas y técnicas (33), Entidades públicas de educación (18) |
| **Financiero** | Bancos (22), Financiamiento, microcrédito y crédito de consumo (26), Aseguradoras (18), Fiduciarias, valores y pensiones (29), Cooperativas (34), Fintech y pagos (40), Entidades públicas financieras (31) |
| **Tecnología** | Operadores de telecomunicaciones e internet (24), Software y servicios de TI (50), Ciberseguridad, certificación digital e infraestructura (19), Ecosistema, gremios y hardware (26), Medios de comunicación digitales (51), Entidades públicas TIC y de ciencia (30) |
| **E-commerce** | Retail, supermercados y tecnología (28), Hogar, muebles y ferretería (28), Moda, calzado y accesorios (30), Belleza, cuidado personal y mascotas (25), Alimentos, bebidas y restaurantes (30), Deportes, juguetes, libros y entretenimiento (30), Marketplaces, delivery, viajes y servicios en línea (29) |

**Reemplazos.** Cada listado trae al final unos sitios en `estado = reserva`. Cuando un sitio falla, se activa una reserva del mismo subsector (si falla un colegio, entra otro colegio); si ese subsector ya no tiene reservas, entra una del mismo sector, porque algunos subsectores (bancos, EPS, aseguradoras) casi no tienen más organizaciones colombianas. La búsqueda automática en internet está **apagada** (`BUSCAR_EN_INTERNET = False`): los buscadores bloquean las consultas automáticas y devolvían sitios que no eran del sector. Si se enciende, las búsquedas usan frases como *"Bancos Colombia sitio oficial"* o *"Bancos Medellín"*, solo toman páginas de inicio que nunca hayan estado en el listado (no artículos, listas, noticias, directorios ni redes sociales) y, en los subsectores privados, nunca páginas del gobierno.

Los sitios cuya `fuente` empieza por `Búsqueda web` (los que agregó el agente o Claude) pasan además, en el prechequeo, por esta comprobación de su página de inicio:
- **es del subsector:** el título, la descripción o el texto principal mencionan palabras propias del subsector (por ejemplo, "caja de compensación" o "subsidio familiar" para Cajas de compensación, no solo "cajas");
- **es colombiano:** dominio `.co` o la página menciona Colombia, un NIT o un teléfono +57;
- **no es un artículo ni un directorio:** títulos como "qué es…", "significado", "tipos de", "guía", "buscador", "mejores" o "listado" se rechazan.

Las palabras de cada subsector están en `PALABRAS_SUBSECTOR`, en el notebook.

## Revisión manual de los listados (15 de diciembre de 2026)

Se revisó que cada sitio aprobado corresponda a su sector y que no haya organizaciones repetidas. Se quitaron 33 sitios (quedan en `resultados/descartes.csv` con `paso = revision` y el motivo):
- **Duplicados** (la misma organización con dos dominios): Hospital Pablo Tobón Uribe, Helpharma, Procaps, Laboratorio Clínico Hematológico, Laproff, Droguerías Pasteur, Fundación Cardioinfantil, Universidad de Medellín, Aseguradora Solidaria, Global Seguros, Canal Trece, Juan Valdez, OMA y Tiendas D1.
- **De otro sector:** Superintendencia del Subsidio Familiar e ICBF (no son salud); Biblioteca Nacional y BibloRed (cultura); Junta Central de Contadores, Superintendencia de Sociedades y Fondo Adaptación (no son financieros); XM, Cámaras de Comercio de Cali y Medellín, ProColombia, Colombia Productiva, Superintendencia de Industria y Comercio, Imprenta Nacional y Celsia (no son tecnología); Manuelita, Riopaila Castilla e Incauca (ingenios sin tienda en línea).
- **Origen extranjero:** Bavaria (AB InBev).

## El listado

| Columna | Qué es |
|---|---|
| `nombre`, `url`, `subsector` | El sitio y su subsector |
| `fuente` | De dónde salió: SNIES (Ministerio de Educación), lista elaborada para este trabajo o `Búsqueda web: "…"` si lo encontró el agente |
| `nota` | Ciudad u origen de la organización |
| `estado` | **pendiente** (falta evaluarlo), **ok** (pasó las tres herramientas) o **reserva** (entra solo si otro sitio falla) |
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
| `Pa11y/`, `Lighthouse/`, `IBM/` | Reportes de cada herramienta, por sector (entrada de la etapa 2); los de la prueba de estabilidad están en `estabilidad/` | Sí (unos 1,4 GB) |
| `log_extraccion.txt` | Registro de la corrida | Sí |

## Herramientas y costo

Las tres son gratuitas y de código abierto. Se descartaron WAVE (su API cuesta unos USD 75 para esta muestra) y Axe (usa el mismo motor que Lighthouse, así que no aporta una medición independiente).

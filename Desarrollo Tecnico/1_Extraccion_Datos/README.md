# 1. Extracción de datos

**Qué hace:** construye la muestra de 1.000 sitios web colombianos (5 sectores × 200), la pasa por el agente verificador y extrae los reportes de accesibilidad de cada sitio con tres herramientas gratuitas y de motores independientes: **Lighthouse** (axe-core), **Pa11y** (HTML_CodeSniffer) e **IBM Equal Access** (motor propio de IBM).

| Archivo | Para qué sirve |
|---|---|
| `1_Extraccion_Datos.ipynb` | Notebook de la etapa (Colab o Jupyter) |
| `ejecutar_extraccion.py` | El mismo código del notebook como script, para correrlo en el computador. Se genera desde el notebook: no editarlo a mano |
| `iniciar_extraccion.bat` | Doble clic en Windows: instala las librerías y lanza la extracción |
| `resultados/` | Salida de la etapa. Los reportes crudos (más de 1 GB) quedan solo en el computador; la muestra final, el catálogo, el flujo y los descartes se suben a GitHub |
| `config/marco_muestral.json` | Diseño de la muestra: sectores, subsectores, sitios web obtenidos por subsector, fuentes y reglas |
| `config/candidatos/*.csv` | Listas de candidatos por sector (se abren en Excel) |
| `config/exclusiones_origen.csv` | Organizaciones excluidas por no ser de origen colombiano |
| `config/sitios_web.json` | Muestra anterior de 250 sitios (referencia) |
| `config/metadata_herramientas.json` | Descripción de las variables de cada herramienta |

## Cómo ejecutarlo en el computador (Windows)

Requisitos: Python 3, Node.js y Google Chrome instalados.

1. Doble clic en `iniciar_extraccion.bat`.
2. Dejar la ventana abierta y el computador sin suspender (la muestra completa tarda varias horas).
3. Si se interrumpe, volver a hacer doble clic: el agente retoma donde quedó.

El avance queda en `resultados/log_extraccion.txt` y los resultados en `resultados/muestra_1000/`.

---

# Muestra de sitios web: diseño, fuentes y verificación

Este archivo explica **qué sitios se evalúan, por qué y de dónde salen**. Es la base de la sección de recolección de datos del documento.

## 1. Diseño

- **Población:** sitios web principales de organizaciones colombianas en cinco sectores: Salud, Educación, Financiero, Tecnología (sector TIC: telecomunicaciones, software y medios) y E-commerce.
- **Tamaño:** 1.000 sitios, **200 por sector**, repartidos por subsector (sitios web obtenidos) según `marco_muestral.json`.
- **Tipo de muestreo:** estratificado (sector × subsector). Dentro de cada estrato los candidatos se ordenan al azar con una **semilla fija** (`2026`), de modo que la selección es reproducible.
- **Reemplazo:** si un candidato no supera el agente verificador, se toma el siguiente de su mismo estrato. Si un estrato se queda sin candidatos, sus cupos pasan a otros estratos del mismo sector (un subsector puede recibir como máximo hasta 1,5 veces sus sitios web obtenidos originales). Todo reemplazo y redistribución queda registrado.

## 2. Regla de origen colombiano

Solo entran organizaciones **fundadas en Colombia**:

1. Entidades públicas del Estado colombiano.
2. Instituciones de educación superior reconocidas en el SNIES.
3. Empresas y organizaciones privadas fundadas en Colombia, aunque hoy tengan sede o accionistas en el exterior (por ejemplo, Rappi o Platzi).

Se excluyen filiales, sucursales u oficinas de organizaciones fundadas en otros países (por ejemplo, British Council, Claro, Falabella). La lista explícita está en `exclusiones_origen.csv`.

En las listas elaboradas para este trabajo, cada sitio tiene `origen_confianza`:
- **alta:** origen colombiano claro.
- **media:** fundada en Colombia, pero hoy controlada por un grupo extranjero, u origen que conviene confirmar (la nota dice cuál). Entra a la muestra, pero el notebook la lista en `revisar_origen.csv` para revisión manual.

## 3. Fuentes por subsector

| Sector | Subsector | Fuente |
|---|---|---|
| Salud | Hospitales públicos (ESE) | DAFP – Universo de entidades (datos.gov.co `h7zv-k39x`), naturaleza jurídica *Empresa Social del Estado* |
| Salud | Entidades públicas del sector salud | DAFP, sector administrativo *Salud y Protección Social* |
| Salud | EPS | Supersalud – EPS autorizadas (`candidatos/salud.csv`) |
| Salud | Clínicas, prepagadas, cajas, droguerías, odontología y diagnóstico | Supersalud/REPS, Supersubsidio, Invima (`candidatos/salud.csv`) |
| Educación | Universidades, instituciones universitarias, tecnológicas y técnicas | MEN – SNIES (datos.gov.co `n5yy-8nav`), solo sedes principales activas |
| Educación | Entidades públicas del sector educación | DAFP, sector *Educación* |
| Educación | Colegios, idiomas y educación virtual | Lista elaborada para este trabajo (`candidatos/educacion.csv`) |
| Financiero | Bancos, financiamiento, aseguradoras, fiduciarias, valores y pensiones | Superintendencia Financiera – entidades vigiladas (`candidatos/financiero.csv`) |
| Financiero | Cooperativas y microfinanzas | SFC (cooperativas financieras) y Supersolidaria (cooperativas de ahorro y crédito) |
| Financiero | Fintech, pagos y SEDPE | SFC (SEDPE, sistemas de pago), Colombia Fintech y el directorio de fintech colombianas de LatamFintech (descarga automática, solo país de origen Colombia) |
| Financiero | Entidades públicas del sector financiero | DAFP, sector *Hacienda y Crédito Público*, banca pública e institutos de fomento (INFI) |
| Tecnología | Entidades públicas TIC, ciencia y medios públicos | DAFP, sector TIC y CTeI, institutos científicos, canales y empresas públicas de telecomunicaciones |
| Tecnología | Operadores | MinTIC – Registro Único de TIC (`candidatos/tecnologia.csv`) |
| Tecnología | Software y servicios de TI | Fedesoft – directorio de afiliados (descarga automática; entran los de dominio .co, el resto requiere revisión) + lista elaborada para este trabajo |
| Tecnología | Ciberseguridad y certificación digital | ONAC (entidades de certificación digital) + lista elaborada para este trabajo |
| Tecnología | Medios de comunicación digitales | Lista elaborada para este trabajo de medios colombianos |
| E-commerce | Todos los subsectores | Lista elaborada para este trabajo de marcas y empresas colombianas con venta o servicio en línea (no existe un registro oficial con URLs) |

**Las listas elaboradas para este trabajo (`candidatos/*.csv`) se pueden abrir y editar en Excel.** Cada fila trae nombre, URL, subsector, fuente, confianza en el origen y una nota. Para agregar sitios basta con añadir filas; para sacar uno, borrar la fila o pasarlo a `exclusiones_origen.csv`.

## 4. Agente verificador

Cada candidato pasa por cinco filtros, del más barato al más caro.

1. **Prechequeo HTTP:** el dominio existe, responde, es HTML, no está en venta, no redirige al sitio de otro país, **está en español** y, en las listas elaboradas para este trabajo, muestra alguna señal de Colombia (dominio .co, la palabra Colombia, NIT o un teléfono +57).
2. **Pa11y:** reporte válido, con hallazgos, y la página auditada **no es una pantalla anti-bots o captcha** ("Just a moment…", Cloudflare, etc.).
3. **Lighthouse:** reporte válido, sin `runtimeError` y con puntaje de accesibilidad.
4. **IBM Equal Access:** reporte válido sobre una página con contenido y sin pantalla anti-bots.
5. **Consistencia:** las tres herramientas deben haber auditado **la misma página**. Se comparan el dominio final, el título (Pa11y vs. IBM Equal Access) y el tamaño del DOM (Lighthouse vs. IBM Equal Access, máximo 4 veces de diferencia).

**Fallas temporales y definitivas.** Un dominio inexistente, un 404 o una página en otro idioma descartan el sitio de inmediato. Un timeout, un error 5xx o una conexión cortada son fallas temporales: el sitio vuelve al final de la fila y se reintenta hasta 2 veces antes de descartarlo.

**Ventana de tiempo.** Todas las auditorías de la muestra deben caer dentro de 30 días (`VENTANA_DIAS`). Un reporte más viejo no se reutiliza: el sitio se vuelve a auditar. El notebook informa el rango de fechas de la muestra final.

**Igual número de sitios por sector.** Los 5 sectores deben quedar con 200 sitios. Si a un sector le faltan, el notebook marca la muestra como incompleta e indica cuántos candidatos hay que agregar.

**Prueba de estabilidad.** Con la muestra completa, se vuelve a auditar al azar el 5 % de los sitios (semilla fija) y se compara con la primera medición: correlación de Spearman, diferencia relativa mediana y % de sitios que cambian menos de 10 %. Mide si los resultados de las herramientas son repetibles.

## 5. Salidas para el documento

En `resultados/muestra_1000/Verificacion/` (en Colab: Drive, `1. Obtencion/muestra_1000/Verificacion/`):
- `flujo_seleccion.csv`: conteos para el diagrama de flujo (candidatos → exclusiones → descartes por etapa → muestra final).
- `catalogo_muestra.md`: lista final por sector y subsector (para un anexo).
- `descartes.csv`, `revisar_origen.csv`, `redistribucion_cupos.csv`, `muestra_final.json`.

## 6. Costo

Las tres herramientas son gratuitas y de código abierto. Se descartó WAVE porque su API cobra por página (≈ USD 75 para esta muestra), y Axe porque usa el mismo motor que Lighthouse (axe-core), lo que duplicaría información. Con Lighthouse (axe-core), Pa11y (HTML_CodeSniffer) e IBM Equal Access (motor propio) cada herramienta aporta un motor de reglas distinto.

**Piloto:** `MODO_PILOTO = True` verifica 100 sitios (20 por sector) antes de la ejecución completa.

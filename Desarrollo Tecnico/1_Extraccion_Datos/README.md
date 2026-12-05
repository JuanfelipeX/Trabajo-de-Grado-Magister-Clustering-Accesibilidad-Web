# 1. Extracción de datos

**Qué hace:** arma una muestra de 1.000 sitios web colombianos (5 sectores × 200) y audita cada sitio con tres herramientas gratuitas de motores distintos: **Pa11y** (HTML_CodeSniffer), **Lighthouse** (axe-core) e **IBM Equal Access** (motor de IBM).

| Archivo | Para qué sirve |
|---|---|
| `1_Extraccion_Datos.ipynb` | Notebook de la etapa |
| `ejecutar_extraccion.py` | El mismo código del notebook en un solo script, para la corrida larga. Se genera desde el notebook |
| `iniciar_extraccion.bat` | Doble clic en Windows: revisa que estén Python, Node.js y Chrome, instala librerías y lanza la extracción |
| `config/marco_muestral.json` | Diseño de la muestra: subsectores y sitios por subsector, fuentes oficiales y lista de exclusiones por origen extranjero |
| `config/candidatos/*.csv` | Listas de candidatos elaboradas para este trabajo, una por sector (se abren en Excel) |
| `resultados/` | Salida de la etapa (ver abajo) |

## Cómo ejecutarlo (Windows)

Requisitos: Python 3 (marcando "Add python.exe to PATH" al instalarlo), Node.js LTS y Google Chrome.

1. Doble clic en `iniciar_extraccion.bat`.
2. Dejar la ventana abierta y el computador sin suspender (la muestra completa tarda varias horas).
3. Si se interrumpe, volver a hacer doble clic: sigue donde iba.

El avance se ve en la ventana y en `resultados/log_extraccion.txt`.

## Diseño de la muestra

- **Población:** sitios web principales de organizaciones colombianas de cinco sectores: Salud, Educación, Financiero, Tecnología (sector TIC, Ley 1341 de 2009) y E-commerce.
- **Tamaño:** 1.000 sitios, **200 por sector**, repartidos por subsector según `marco_muestral.json`.
- **Muestreo estratificado** (sector × subsector). Dentro de cada subsector los candidatos se ordenan al azar con una **semilla fija (2026)**: cualquiera puede reproducir la misma selección.
- **Origen colombiano:** solo organizaciones fundadas en Colombia (entidades públicas, IES del SNIES y empresas privadas fundadas en el país, aunque hoy tengan dueños en el exterior). Se excluyen filiales de organizaciones extranjeras; la lista está en `marco_muestral.json` → `exclusiones`.

## Fuentes

**Principales** (se usan primero):

| Fuente | Sectores |
|---|---|
| Listas elaboradas para este trabajo (`config/candidatos/`), cada fila dice de qué registro o gremio sale (Supersalud, SFC, MinTIC, Fedesoft, etc.) | Todos |
| Función Pública (DAFP) – Universo de entidades (datos.gov.co `h7zv-k39x`) | Entidades públicas de los cuatro primeros sectores |
| Ministerio de Educación – SNIES (datos.gov.co `n5yy-8nav`) | Educación superior |

**De reserva** (solo se usan si un subsector se queda sin candidatos principales):

| Fuente | Sectores |
|---|---|
| Superintendencia Financiera – Entidades vigiladas (datos.gov.co `sr9n-792w`) | Financiero |
| Supersolidaria – Cooperativas de ahorro y crédito (datos.gov.co `kg2d-yfyg`); la web sale del dominio del correo institucional | Financiero |
| SECOP II – Proveedores registrados (datos.gov.co `qmzu-gj57`): empresas colombianas con categoría TIC, o de bienes de consumo con tienda en línea | Tecnología y E-commerce |

## Agente verificador (sitio por sitio)

Cada sitio pasa **seguido** por cinco pasos, por ejemplo la DIAN: prechequeo → Pa11y → Lighthouse → IBM Equal Access → consistencia, todo en pocos minutos y sobre la misma versión de la página. Si falla en cualquiera, se descarta y en ese momento entra el siguiente candidato de su subsector. Se auditan 3 sitios a la vez solo para aprovechar el computador.

1. **Prechequeo:** el sitio responde, es HTML, no está en venta, no redirige a otro país, **está en español** y (salvo DAFP y SNIES) muestra alguna señal de Colombia (dominio .co, la palabra Colombia, NIT o teléfono +57).
2. **Pa11y**, 3. **Lighthouse**, 4. **IBM Equal Access:** cada herramienta entrega un reporte válido, con contenido y que no sea una pantalla anti-bots o captcha.
5. **Consistencia:** las tres herramientas auditaron la misma página (mismo dominio final, títulos parecidos y tamaño de página similar).

- **Fallas temporales** (timeout, error 5xx): el sitio se reintenta al final, hasta 2 veces.
- **Completar los 200 por sector:** si un subsector agota sus candidatos (principales y de reserva), sus cupos pasan a otro subsector del mismo sector. Cada cupo movido queda en `resumen_seleccion.csv`.
- **Ventana de tiempo:** todas las auditorías caen dentro de 30 días; un reporte más viejo se vuelve a hacer.

## Prueba de estabilidad

Con la muestra completa, el notebook vuelve a auditar al azar el 5 % de los sitios (unos 50) y compara las dos mediciones. Sirve para mostrar en la metodología que las herramientas dan resultados repetibles: si una diera 70 un día y 40 al otro para la misma página, sus datos no serían confiables. Se reporta la correlación de Spearman, la diferencia relativa mediana y el % de sitios que cambian menos de 10 %.

## Resultados (`resultados/`)

| Archivo | Contenido | ¿GitHub? |
|---|---|---|
| `muestra_final.csv` | Los 1.000 sitios aceptados: nombre, sector, subsector, fuente, URL auditada y resumen de cada herramienta | Sí |
| `descartes.csv` | Cada sitio descartado, con el paso y el motivo | Sí |
| `resumen_seleccion.csv` | Conteos para el diagrama de flujo de la metodología y sitios por sector | Sí |
| `marco_muestral.csv` | Todos los candidatos, en el orden aleatorio en que se prueban | Sí |
| `estabilidad/estabilidad.csv` | Resultado de la prueba de estabilidad | Sí |
| `Pa11y/`, `Lighthouse/`, `IBM/` | Reportes JSON de cada herramienta, por sector (entrada de la etapa 2) | No (pesan más de 1 GB) |
| `fuentes/` | Copia de las fuentes descargadas de datos.gov.co | No |
| `estado.json`, `log_extraccion.txt` | Avance del agente (para retomar) y registro de la corrida | No |

## Herramientas y costo

Las tres son gratuitas y de código abierto. Se descartaron WAVE (su API cuesta unos USD 75 para esta muestra) y Axe (usa el mismo motor que Lighthouse, así que no aporta una medición independiente).

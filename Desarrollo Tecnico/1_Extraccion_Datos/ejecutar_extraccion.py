# -*- coding: utf-8 -*-
"""Extracción de datos: mismo código que 1_Extraccion_Datos.ipynb, para correrlo de una vez
(doble clic en iniciar_extraccion.bat). Se genera desde el notebook: no editar a mano."""

# Todo lo que se imprime también queda en resultados/log_extraccion.txt
import os as _os, sys as _sys
_os.makedirs("resultados", exist_ok=True)
class _Tee:
    def __init__(self, *flujos): self.flujos = flujos
    def write(self, t):
        for f in self.flujos:
            try: f.write(t); f.flush()
            except Exception: pass
    def flush(self):
        for f in self.flujos:
            try: f.flush()
            except Exception: pass
_log = open(_os.path.join("resultados", "log_extraccion.txt"), "a", encoding="utf-8")
_sys.stdout = _Tee(_sys.__stdout__, _log)
_sys.stderr = _Tee(_sys.__stderr__, _log)

# ======================================================================
# CELDA 1
# ======================================================================
# ============================================================
# PARÁMETROS
# ============================================================
SITIOS_EN_PARALELO = 3          # sitios que se auditan a la vez (cada uno pasa por las 3 herramientas seguidas)
VENTANA_DIAS = 30               # todas las auditorías de la muestra deben caer dentro de estos días
MAX_REINTENTOS_TEMPORALES = 2   # un sitio con falla temporal (timeout, error 5xx) se reintenta hasta 2 veces
INTENTOS = 2                    # intentos por herramienta (el segundo con una carga más tolerante)
TOLERANCIA_DOM = 4.0            # Lighthouse e IBM deben ver una página de tamaño parecido (máx. 4 veces)
PORCENTAJE_ESTABILIDAD = 0.05   # parte de la muestra que se vuelve a auditar al final (0 = no hacer la prueba)

IBM_POLITICA = "WCAG_2_2"       # reglas de IBM Equal Access: WCAG 2.2 (A y AA)
IBM_ESPERA_MS = 3000            # espera tras cargar la página antes de evaluarla
CATEGORIAS_LIGHTHOUSE = "accessibility,performance,seo,best-practices"
TIMEOUT_PRECHEQUEO, TIMEOUT_PA11Y, TIMEOUT_LIGHTHOUSE, TIMEOUT_IBM = 25, 150, 180, 240   # segundos
CHROME_PATH = None              # None = se busca automáticamente

# ======================================================================
# CELDA 2
# ======================================================================
# ============================================================
# RUTAS Y CONFIGURACIÓN
# ============================================================
import os, json, time, re, csv, shutil, subprocess, threading, tempfile
from urllib.parse import urlparse
from collections import OrderedDict
import numpy as np
import pandas as pd
import requests

try:
    display                       # existe en Jupyter; fuera de él se imprime la tabla
except NameError:
    def display(x):
        print(x.to_string() if hasattr(x, "to_string") else x)

# Carpeta de la etapa: la que contiene config/
RAIZ = next((os.path.abspath(p) for p in [".", "1_Extraccion_Datos", os.path.join("Desarrollo Tecnico", "1_Extraccion_Datos")]
             if os.path.isdir(os.path.join(p, "config"))), None)
assert RAIZ, "Ejecuta el notebook desde la carpeta 1_Extraccion_Datos"
CONFIG = os.path.join(RAIZ, "config")
RESULTADOS = os.path.join(RAIZ, "resultados")
FUENTES = os.path.join(RESULTADOS, "fuentes")
TEMP = os.path.join(tempfile.gettempdir(), "extraccion_temp")
for carpeta in [RESULTADOS, FUENTES, TEMP]:
    os.makedirs(carpeta, exist_ok=True)

HERRAMIENTAS = ["pa11y", "lighthouse", "ibm"]                 # orden en que se audita cada sitio
CARPETA = {"pa11y": "Pa11y", "lighthouse": "Lighthouse", "ibm": "IBM"}

def guardar_json(datos, ruta):
    """Escribe primero un temporal y luego lo renombra: si se corta la luz no queda un archivo a medias."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + ".tmp", "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False, default=str)
    os.replace(ruta + ".tmp", ruta)

with open(os.path.join(CONFIG, "marco_muestral.json"), encoding="utf-8") as f:
    MARCO = json.load(f)
SEMILLA = MARCO["semilla"]
# Sitios que debe aportar cada subsector (sector, subsector) → número
SITIOS_WEB_OBTENIDOS = OrderedDict(((sector, sub), cfg["sitios_web_obtenidos"])
                                   for sector, subs in MARCO["sectores"].items() for sub, cfg in subs.items())
print(f"📂 Resultados en: {RESULTADOS}")
print(f"🎯 Meta: {sum(SITIOS_WEB_OBTENIDOS.values())} sitios | {len(SITIOS_WEB_OBTENIDOS)} subsectores | semilla {SEMILLA}")

# ======================================================================
# CELDA 3
# ======================================================================
# ============================================================
# UTILIDADES DE URL
# ============================================================
SLD_CO = {"com", "gov", "edu", "org", "net", "mil", "coop"}
ALOJAMIENTOS = ("facebook.com", "instagram.com", "linkedin.com", "wixsite.com", "blogspot.com", "wordpress.com",
                "google.com", "youtube.com", "twitter.com", "x.com", "linktr.ee")

def normalizar_url(u):
    u = str(u or "").strip().strip("/")
    if not u or "@" in u or u.lower() in {"nan", "pendiente", "no provisto", "no disponible en la fuente", "no aplica", "n/a"}:
        return None
    u = u.split()[0].replace("\\", "/")
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u.lstrip("/")
    p = urlparse(u)
    host = (p.hostname or "").lower().strip(".")
    if "." not in host or host.endswith(ALOJAMIENTOS):
        return None
    return f"https://{host}{p.path.rstrip('/')}"

def host_sin_www(u):
    return (urlparse(u).hostname or "").lower().removeprefix("www.")

def dominio_base(u):
    partes = (host_sin_www(u) if "://" in u else u.lower().removeprefix("www.")).split(".")
    if len(partes) >= 3 and partes[-1] == "co" and partes[-2] in SLD_CO:
        return ".".join(partes[-3:])
    return ".".join(partes[-2:])

def crear_id(u):
    ruta = urlparse(u).path.strip("/")
    return re.sub(r"[^a-z0-9]+", "_", (host_sin_www(u) + ("_" + ruta if ruta else "")).lower()).strip("_")[:80]

# ======================================================================
# CELDA 4
# ======================================================================
# ============================================================
# FUENTES PRINCIPALES
# ============================================================
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
SESION = requests.Session()
SESION.headers.update({"User-Agent": UA, "Accept-Language": "es-CO,es;q=0.9"})

def descargar(clave):
    """Descarga una fuente de datos.gov.co una sola vez y guarda la copia en resultados/fuentes/."""
    ruta = os.path.join(FUENTES, f"{clave}.csv")
    if not os.path.exists(ruta):
        fuente = MARCO["fuentes"][clave]
        r = SESION.get(fuente["api"], params=fuente.get("consulta", {}), timeout=180)
        r.raise_for_status()
        with open(ruta, "wb") as f:
            f.write(r.content)
    return pd.read_csv(ruta, dtype=str).fillna("")

candidatos = []
def agregar(nombre, url, sector, subsector, fuente, confianza, nota=""):
    url = normalizar_url(url)
    if url and (sector, subsector) in SITIOS_WEB_OBTENIDOS:
        candidatos.append(dict(nombre=str(nombre).strip(), url=url, sector=sector, subsector=subsector, fuente=fuente,
                               origen_confianza=confianza, nota=nota, busqueda_web=False))

# 1) SNIES va primero: para una universidad pública prevalece sobre el DAFP
def subsector_snies(f):
    caracter, oficial = f["car_cter_acad_mico"], f["sector"].lower().startswith("oficial")
    if caracter == "Universidad":
        return "Universidades públicas" if oficial else "Universidades privadas"
    if caracter.startswith("Institución Universitaria"):
        return "Instituciones universitarias y escuelas tecnológicas"
    if caracter in {"Institución Tecnológica", "Institución Técnica Profesional"}:
        return "Instituciones tecnológicas y técnicas profesionales"
    return None

snies = descargar("snies")
snies = snies[snies["principal_seccional"].str.lower().eq("principal") & snies["estado"].str.lower().str.startswith("activa")]
for _, f in snies.iterrows():
    agregar(f["nombre_instituci_n"].title(), f["p_gina_web"], "Educacion", subsector_snies(f),
            "Registro oficial: SNIES (Ministerio de Educación)", "alta", f["car_cter_acad_mico"])

# 2) DAFP: entidades públicas
def asignar_dafp(f):
    nombre, sector, naturaleza = f["nombre"].upper(), f["sector"].upper(), f["naturaleza_juridica"].upper()
    if naturaleza in {"EMPRESAS SOCIALES DEL ESTADO", "INSTITUCIÓN PRESTADORA DE SERVICIOS DE SALUD"}:
        return "Salud", "Hospitales públicos (ESE)"
    if sector == "SALUD Y PROTECCIÓN SOCIAL":
        return "Salud", "Entidades públicas del sector salud"
    if sector == "EDUCACIÓN" or naturaleza in {"ENTE UNIVERSITARIO AUTÓNOMO", "INSTITUCIÓN UNIVERSITARIA"}:
        return "Educacion", "Entidades públicas del sector educación"
    if sector == "HACIENDA Y CRÉDITO PÚBLICO" or re.search(
            r"\bBANCO\b|FONDO NACIONAL DEL AHORRO|FONDO NACIONAL DE GARANT|FIDUCIAR|PREVISORA|POSITIVA|FINDETER|"
            r"FINAGRO|BANCOLDEX|BANCÓLDEX|INSTITUTO (DE|PARA EL) (FOMENTO|DESARROLLO)|\bINFI", nombre):
        return "Financiero", "Entidades públicas del sector financiero"
    if (sector in {"TECNOLOGÍAS DE LA INFORMACION Y LAS COMUNICACIONES", "CIENCIA TECNOLOGÍA E INNOVACIÓN"}
            or naturaleza in {"INSTITUTO CIENTÍFICO Y TECNOLOGICO", "CORPORACIONES E INSTITUCIONES DE INVESTIGACIÓN"}
            or re.search(r"TELECOMUNICACI|TELEVISI|\bCANAL\b|TELEFON", nombre)):
        return "Tecnologia", "Entidades públicas TIC, ciencia y medios públicos"
    return None, None    # alcaldías, concejos, etc. no pertenecen a los cinco sectores

dafp = descargar("dafp")
dafp = dafp[dafp["estado_ins"].str.upper().eq("ACTIVA")]
for _, f in dafp.iterrows():
    sector, sub = asignar_dafp(f)
    if sector:
        agregar(f["nombre"].title(), f["ccb_pagina_web"], sector, sub, "Registro oficial: Función Pública (DAFP)", "alta",
                f["naturaleza_juridica"])

# 3) Listas elaboradas para este trabajo
SECTOR_DE_ARCHIVO = {"salud.csv": "Salud", "educacion.csv": "Educacion", "financiero.csv": "Financiero",
                     "tecnologia.csv": "Tecnologia", "ecommerce.csv": "E-commerce"}
for archivo, sector in SECTOR_DE_ARCHIVO.items():
    with open(os.path.join(CONFIG, "candidatos", archivo), encoding="utf-8-sig") as f:
        for fila in csv.DictReader(f):
            agregar(fila["nombre"], fila["url"], sector, fila["subsector"], fila["fuente"],
                    fila["origen_confianza"].strip().lower(), fila.get("nota", ""))
print(f"✅ Fuentes principales: {len(candidatos)} candidatos (SNIES {len(snies)} IES, DAFP {len(dafp)} entidades activas)")

# ======================================================================
# CELDA 5
# ======================================================================
# ============================================================
# DEPURACIÓN DEL MARCO Y ORDEN ALEATORIO
# ============================================================
marco = pd.DataFrame(candidatos)
flujo = OrderedDict()
flujo["Candidatos reunidos de todas las fuentes"] = len(marco)

# Exclusiones por origen extranjero (lista en marco_muestral.json → "exclusiones")
excluidos = {dominio_base(normalizar_url(e["url"])) for e in MARCO["exclusiones"]}
fuera = marco["url"].map(dominio_base).isin(excluidos)
flujo["Excluidos por origen extranjero"] = int(fuera.sum())
marco = marco[~fuera]

# Un mismo dominio en varias fuentes cuenta una sola vez (se queda la primera: SNIES > DAFP > listas)
marco["dominio"] = marco["url"].map(host_sin_www)
dup = marco.duplicated("dominio")
flujo["Duplicados por dominio"] = int(dup.sum())
marco = marco[~dup].copy()
flujo["Marco muestral elegible"] = len(marco)

marco["id"] = marco["url"].map(crear_id)
marco["id"] = marco["id"] + marco.groupby("id").cumcount().map(lambda n: f"_{n}" if n else "")

# Orden reproducible: al azar con la semilla
marco = marco.sort_values("id").reset_index(drop=True)
marco["orden"] = np.random.RandomState(SEMILLA).permutation(len(marco))
marco = marco.sort_values("orden").reset_index(drop=True)
marco.to_csv(os.path.join(RESULTADOS, "marco_muestral.csv"), index=False, encoding="utf-8-sig")

ESTRATOS = OrderedDict()
for (sector, sub), n in SITIOS_WEB_OBTENIDOS.items():
    grupo = marco[(marco["sector"] == sector) & (marco["subsector"] == sub)]
    ESTRATOS[(sector, sub)] = {"sitios_web_obtenidos": n, "candidatos": grupo.to_dict("records")}
CANDIDATO_POR_ID = {c["id"]: c for e in ESTRATOS.values() for c in e["candidatos"]}

tabla = pd.DataFrame({"sitios_web_obtenidos": pd.Series(SITIOS_WEB_OBTENIDOS),
                      "candidatos": marco.groupby(["sector", "subsector"]).size()}).fillna(0).astype(int)
tabla["faltarán (se buscan en internet)"] = (tabla["sitios_web_obtenidos"] - tabla["candidatos"]).clip(lower=0)
display(tabla.loc[list(SITIOS_WEB_OBTENIDOS)])
for paso, n in flujo.items():
    print(f"{paso:<45} {n:>6}")

# ======================================================================
# CELDA 6
# ======================================================================
# ============================================================
# INSTALACIÓN Y VERSIONES DE LAS HERRAMIENTAS
# ============================================================
def sh(cmd, cwd=None):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=cwd, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print((r.stdout + r.stderr).strip()[-800:])
    return r

os.environ["PUPPETEER_SKIP_DOWNLOAD"] = "true"        # se usa el Chrome instalado, no se descarga otro

CHROME_PATH = CHROME_PATH or next((p for p in [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    "/usr/bin/google-chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"] if os.path.exists(p)), None)
assert CHROME_PATH, "No se encontró Google Chrome"
NODE, NPM = shutil.which("node"), shutil.which("npm")
assert NODE and NPM, "No se encontró Node.js: instálalo desde https://nodejs.org"

NPM_ROOT = sh(f'"{NPM}" root -g').stdout.strip()
LIGHTHOUSE_CLI = os.path.join(NPM_ROOT, "lighthouse", "cli", "index.js")
faltan = [p for p in ["lighthouse", "pa11y"] if not os.path.isdir(os.path.join(NPM_ROOT, p))]
if faltan:
    print(f"📦 Instalando {' y '.join(faltan)}...")
    sh(f'"{NPM}" install -g --silent {" ".join(faltan)}')

DIR_IBM = os.path.join(RAIZ, ".herramientas", "ibm")          # IBM se instala en una carpeta propia
os.makedirs(DIR_IBM, exist_ok=True)
if not os.path.exists(os.path.join(DIR_IBM, "node_modules", "accessibility-checker")):
    print("📦 Instalando IBM Equal Access...")
    sh(f'"{NPM}" init -y', cwd=DIR_IBM)
    sh(f'"{NPM}" install --silent accessibility-checker puppeteer', cwd=DIR_IBM)
with open(os.path.join(DIR_IBM, ".achecker.yml"), "w", encoding="utf-8") as f:
    f.write(f"ruleArchive: latest\npolicies:\n  - {IBM_POLITICA}\nfailLevels:\n  - violation\n  - potentialviolation\n"
            "reportLevels:\n  - violation\n  - potentialviolation\n  - recommendation\n  - potentialrecommendation\n  - manual\n"
            f"outputFormat:\n  - disable\noutputFolder: {os.path.join(DIR_IBM, 'resultados')}\n"
            f"cacheFolder: {os.path.join(DIR_IBM, 'cache')}\n")

def version_paquete(carpeta):
    with open(os.path.join(carpeta, "package.json"), encoding="utf-8") as f:
        return json.load(f)["version"]

VERSIONES = {"node": sh(f'"{NODE}" --version').stdout.strip(),
             "pa11y": version_paquete(os.path.join(NPM_ROOT, "pa11y")),
             "lighthouse": version_paquete(os.path.join(NPM_ROOT, "lighthouse")),
             "ibm_equal_access": version_paquete(os.path.join(DIR_IBM, "node_modules", "accessibility-checker")),
             "ibm_politica": IBM_POLITICA, "chrome": CHROME_PATH}
print("✅ Herramientas:", VERSIONES)

# ======================================================================
# CELDA 7
# ======================================================================
# ============================================================
# PASO 1: PRECHEQUEO (HTTP, idioma y señales de Colombia)
# ============================================================
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

CCTLD_EXTRANJEROS = {"mx", "pe", "cl", "ar", "ec", "es", "br", "ve", "uy", "py", "bo", "pa", "cr", "gt", "do", "us", "uk"}
PATRONES_PARQUEO = ["domain is for sale", "buy this domain", "dominio está en venta", "dominio en venta", "sedoparking",
                    "parkingcrew", "hugedomains", "godaddy.com/forsale", "dan.com/buy-domain", "domain parking"]
PATRONES_BLOQUEO = ["just a moment", "attention required", "checking your browser", "verify you are human",
                    "verifying you are human", "verificando que eres humano", "cf-browser-verification", "cf-chl",
                    "captcha", "access denied", "acceso denegado", "request unsuccessful", "incapsula",
                    "pardon our interruption", "are you a robot", "error 1020"]
REGISTROS_PUBLICOS = ("Registro oficial: Función Pública", "Registro oficial: SNIES")
TIENDA_EN_LINEA = r"carrito|agregar al carrito|añadir al carrito|comprar ahora|checkout|woocommerce|shopify|vtex|tienda en l[ií]nea"

def es_pagina_bloqueo(texto):
    t = (texto or "").lower()
    return next((p for p in PATRONES_BLOQUEO if p in t), None)

def es_temporal(motivo):
    return bool(re.search(r"timeout|timed out|ETIMEDOUT|ECONNRESET|ECONNREFUSED|connection reset|HTTP 5\d\d|"
                          r"temporar|ReadTimeout|ConnectTimeout|RemoteDisconnected|ChunkedEncoding", str(motivo or ""), re.I))

PALABRAS_ES = {"de", "la", "el", "y", "en", "los", "las", "del", "para", "con", "por", "una", "que", "inicio",
               "contacto", "servicios", "más", "quiénes", "somos", "nuestros"}
PALABRAS_EN = {"the", "and", "of", "to", "for", "with", "our", "your", "home", "about", "contact", "services", "more"}

def esta_en_espanol(html):
    m = re.search(r"<html[^>]*\blang=[\"']?([a-zA-Z\-]+)", html, re.I)
    lang = m.group(1).lower() if m else None
    texto = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S | re.I).lower()
    palabras = re.findall(r"[a-záéíóúñ]+", texto)
    es = sum(p in PALABRAS_ES for p in palabras)
    en = sum(p in PALABRAS_EN for p in palabras)
    if lang and not lang.startswith("es"):
        return es >= 10 and es >= en, lang
    return not (en > es and en >= 10), lang

def senales_colombia(html, url):
    h, s = html.lower(), []
    if host_sin_www(url).endswith(".co"): s.append("dominio .co")
    if "colombia" in h: s.append("menciona Colombia")
    if re.search(r"\bnit\b", h): s.append("NIT")
    if re.search(r"\+\s?57|\(60\d\)", h): s.append("teléfono colombiano")
    return s

def fallo(motivo, temporal=False):
    return {"ok": False, "motivo": motivo, "temporal": temporal}

def prechequeo(c):
    try:
        try:
            r = SESION.get(c["url"], timeout=TIMEOUT_PRECHEQUEO, allow_redirects=True)
        except requests.exceptions.SSLError:     # certificado vencido: se revisa igual, las herramientas lo ignoran
            r = SESION.get(c["url"], timeout=TIMEOUT_PRECHEQUEO, allow_redirects=True, verify=False)
    except (requests.exceptions.Timeout, requests.exceptions.ChunkedEncodingError) as e:
        return fallo(f"no responde a tiempo ({type(e).__name__})", temporal=True)
    except Exception as e:
        if re.search(r"NameResolution|Name or service not known|getaddrinfo|No address", str(e)):
            return fallo("el dominio no existe (DNS)")
        return fallo(f"no responde ({type(e).__name__})", temporal=es_temporal(e))
    final = r.url
    if r.status_code in (404, 410):
        return fallo(f"HTTP {r.status_code}")
    if r.status_code >= 500 and r.status_code != 503:
        return fallo(f"HTTP {r.status_code}", temporal=True)
    html = r.text[:400000] if "html" in r.headers.get("Content-Type", "html").lower() else ""
    if r.status_code < 400 and len(html.strip()) < 200:
        return fallo("no es una página HTML con contenido")
    if any(p in html.lower() for p in PATRONES_PARQUEO):
        return fallo("dominio en venta")
    tld = host_sin_www(final).split(".")[-1]
    if tld in CCTLD_EXTRANJEROS:
        return fallo(f"redirige a un sitio de otro país (.{tld})")
    bloqueo = es_pagina_bloqueo(html[:20000])       # si hay anti-bots, lo confirman las herramientas
    if html and not bloqueo:
        espanol, lang = esta_en_espanol(html)
        if not espanol:
            return fallo(f"la página no está en español (lang={lang})")
        if not c["fuente"].startswith(REGISTROS_PUBLICOS) and not senales_colombia(html, final):
            return fallo("sin señales de Colombia en el sitio")
        if c["busqueda_web"] and c["sector"] == "E-commerce" and not re.search(TIENDA_EN_LINEA, html, re.I):
            return fallo("no tiene tienda en línea")
    # Se audita la página a la que de verdad llega el visitante (si hay redirección, la final)
    return {"ok": True, "url_auditada": final.split("#")[0] if r.status_code < 400 else c["url"],
            "senales_colombia": senales_colombia(html, final)}

# ======================================================================
# CELDA 8
# ======================================================================
# ============================================================
# VALIDACIÓN DE REPORTES Y PASO 5: CONSISTENCIA
# ============================================================
def ruta_reporte(h, c, base=None):
    return os.path.join(base or RESULTADOS, CARPETA[h], c["sector"], f"{c['id']}.json")

def resumir_pa11y(d):
    issues = d["issues"]
    tipos = [i.get("type") for i in issues]
    return {"total_issues": len(issues), "errores": tipos.count("error"), "titulo": d.get("titulo"),
            "url_final": d.get("url_final"), "sospechas": [] if issues else ["0 hallazgos (página vacía o bloqueada)"]}

def resumir_lighthouse(d):
    acc = (d["categories"].get("accessibility") or {}).get("score")
    sospechas = ([f"runtimeError {d['runtimeError'].get('code')}"] if d.get("runtimeError") else []) + \
                (["sin puntaje de accesibilidad"] if acc is None else [])
    return {"accesibilidad": None if acc is None else round(acc * 100, 2),
            "url_final": d.get("finalDisplayedUrl") or d.get("finalUrl"),
            "elementos_dom": (d["audits"].get("dom-size") or {}).get("numericValue"), "sospechas": sospechas}

def resumir_ibm(d):
    conteos = d.get("conteos", {})
    sospechas = []
    if (d.get("elementos_dom") or 0) < 30: sospechas.append(f"página casi vacía ({d.get('elementos_dom')} elementos)")
    return {"violaciones": conteos.get("violation", 0), "violaciones_potenciales": conteos.get("potentialviolation", 0),
            "titulo": d.get("titulo"), "url_final": d.get("url_final"), "elementos_dom": d.get("elementos_dom"),
            "sospechas": sospechas}

RESUMIR = {"pa11y": resumir_pa11y, "lighthouse": resumir_lighthouse, "ibm": resumir_ibm}

def revisar_reporte(h, c):
    """ok / sospechoso / faltante / vencido / invalido"""
    ruta = ruta_reporte(h, c)
    if not os.path.exists(ruta):
        return {"estado": "faltante"}
    if (time.time() - os.path.getmtime(ruta)) / 86400 > VENTANA_DIAS:
        return {"estado": "vencido", "motivo": f"reporte con más de {VENTANA_DIAS} días"}
    try:
        with open(ruta, encoding="utf-8") as f:
            res = RESUMIR[h](json.load(f))
    except Exception as e:
        return {"estado": "invalido", "motivo": f"reporte inválido: {str(e)[:200]}"}
    if res.get("url_final") and dominio_base(res["url_final"]) != dominio_base(c["url_auditada"]):
        res["sospechas"].append(f"el reporte corresponde a {host_sin_www(res['url_final'])}")
    bloqueo = es_pagina_bloqueo(res.get("titulo"))
    if bloqueo:
        res["sospechas"].append(f"pantalla anti-bots ('{bloqueo}')")
    return {"estado": "sospechoso" if res["sospechas"] else "ok", **res}

def similitud_titulos(a, b):
    ta = set(re.findall(r"[a-záéíóúñ0-9]{3,}", (a or "").lower()))
    tb = set(re.findall(r"[a-záéíóúñ0-9]{3,}", (b or "").lower()))
    return len(ta & tb) / len(ta | tb) if ta and tb else None

def consistencia(r):
    """r = resúmenes de las tres herramientas para un sitio. ¿Auditaron la misma página?"""
    p, l, w = r["pa11y"], r["lighthouse"], r["ibm"]
    problemas = []
    dominios = {h: dominio_base(x["url_final"]) for h, x in r.items() if x.get("url_final")}
    if len(set(dominios.values())) > 1:
        problemas.append(f"dominios finales distintos {dominios}")
    sim = similitud_titulos(p.get("titulo"), w.get("titulo"))
    if sim is not None and sim < 0.2:
        problemas.append(f"títulos distintos (Pa11y '{p.get('titulo')}' / IBM '{w.get('titulo')}')")
    dl, dw = l.get("elementos_dom"), w.get("elementos_dom")
    if dl and dw and max(dl, dw) / max(1, min(dl, dw)) > TOLERANCIA_DOM:
        problemas.append(f"tamaño de página muy distinto (Lighthouse {int(dl)} / IBM {int(dw)} elementos)")
    return "; ".join(problemas)

# ======================================================================
# CELDA 9
# ======================================================================
# ============================================================
# PASOS 2-4: PA11Y, LIGHTHOUSE E IBM EQUAL ACCESS
# ============================================================
SCRIPT_PA11Y = os.path.join(TEMP, "pa11y_auditar.js")
with open(SCRIPT_PA11Y, "w", encoding="utf-8") as f:
    f.write(r"""
// Pa11y (HTML_CodeSniffer, WCAG2AA). Intento 1: carga normal. Intento 2: carga tolerante para sitios lentos.
// Guarda los hallazgos junto con el título y la URL final (se usan en el paso de consistencia).
const fs = require('fs'); const {createRequire} = require('module');
const [url, output, intento, pa11yPath, chromePath] = process.argv.slice(2);
const req = createRequire(pa11yPath + '/index.js'); const pa11y = req('pa11y'); const puppeteer = req('puppeteer');
(async () => { let browser = null;
  try {
    browser = await puppeteer.launch({headless: true, executablePath: chromePath, ignoreHTTPSErrors: true,
      args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu', '--window-size=1920,1080']});
    const opciones = {browser, runner: 'htmlcs', standard: 'WCAG2AA', timeout: 120000, wait: 3000, ignoreHTTPSErrors: true};
    let res;
    if (intento === '2') {
      const page = await browser.newPage(); await page.setViewport({width: 1920, height: 1080});
      try { await page.goto(url, {waitUntil: 'domcontentloaded', timeout: 60000}); } catch (e) {}
      await new Promise(r => setTimeout(r, 5000));
      res = await pa11y(url, {...opciones, page, ignoreUrl: true});
      res.pageUrl = page.url(); res.documentTitle = await page.title();
    } else {
      res = await pa11y(url, opciones);
    }
    fs.writeFileSync(output, JSON.stringify({herramienta: 'Pa11y', titulo: res.documentTitle || null,
      url_final: res.pageUrl || null, fecha: new Date().toISOString(), issues: res.issues || []}, null, 2), 'utf8');
  } catch (e) { console.error(e.stack || e.message); process.exitCode = 1; }
  finally { if (browser) { try { await browser.close(); } catch (e) {} } } })();
""")

SCRIPT_IBM = os.path.join(DIR_IBM, "ibm_auditar.js")
with open(SCRIPT_IBM, "w", encoding="utf-8") as f:
    f.write(r"""
// IBM Equal Access Accessibility Checker sobre el Chrome del computador.
// Guarda los hallazgos (sin las reglas aprobadas), conteos por nivel, título, URL final y tamaño del DOM.
const fs = require('fs'); const aChecker = require('accessibility-checker'); const puppeteer = require('puppeteer');
const [url, output, chromePath, esperaMs] = process.argv.slice(2);
(async () => { let browser = null;
  try {
    browser = await puppeteer.launch({headless: true, executablePath: chromePath, ignoreHTTPSErrors: true,
      args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu', '--window-size=1920,1080']});
    const page = await browser.newPage(); await page.setViewport({width: 1920, height: 1080});
    try { await page.goto(url, {waitUntil: 'networkidle2', timeout: 90000}); }
    catch (e) { await page.goto(url, {waitUntil: 'domcontentloaded', timeout: 60000}); }
    await new Promise(r => setTimeout(r, parseInt(esperaMs || '3000')));
    const rep = (await aChecker.getCompliance(page, 'sitio_' + Date.now())).report || {};
    const resultados = (rep.results || []).filter(r => r.level !== 'pass');
    const conteos = {};
    for (const r of resultados) conteos[r.level] = (conteos[r.level] || 0) + 1;
    fs.writeFileSync(output, JSON.stringify({herramienta: 'IBM Equal Access', version_reglas: rep.ruleset || null,
      url_final: page.url(), titulo: await page.title(),
      elementos_dom: await page.evaluate(() => document.getElementsByTagName('*').length),
      fecha: new Date().toISOString(), conteos, resultados}, null, 2), 'utf8');
    await aChecker.close();
  } catch (e) { console.error(e.stack || e.message); process.exitCode = 1; }
  finally { if (browser) { try { await browser.close(); } catch (e) {} } } })();
""")

def correr(cmd, salida, timeout, cwd=None):
    """Ejecuta una herramienta que escribe su reporte en un temporal ({salida}); si sale bien, lo copia a su carpeta."""
    tmp = os.path.join(TEMP, f"{os.path.basename(salida)}.{threading.get_ident()}.json")
    try:
        p = subprocess.run([x.replace("{salida}", tmp) for x in cmd], cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        if p.returncode != 0 or not os.path.exists(tmp):
            raise RuntimeError((p.stderr or "la herramienta no generó reporte").strip()[-300:])
        with open(tmp, encoding="utf-8") as f:
            guardar_json(json.load(f), salida)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

def auditar(h, c, salida, intento=1):
    url = c["url_auditada"]
    if h == "pa11y":
        correr([NODE, SCRIPT_PA11Y, url, "{salida}", str(intento), os.path.join(NPM_ROOT, "pa11y"), CHROME_PATH],
               salida, TIMEOUT_PA11Y + 60 * (intento - 1))
    elif h == "lighthouse":
        correr([NODE, LIGHTHOUSE_CLI, url, "--output=json", "--output-path={salida}", f"--chrome-path={CHROME_PATH}",
                "--chrome-flags=--headless=new --no-sandbox --disable-dev-shm-usage --disable-gpu",
                "--quiet", "--disable-full-page-screenshot", f"--only-categories={CATEGORIAS_LIGHTHOUSE}"],
               salida, TIMEOUT_LIGHTHOUSE)
    else:
        correr([NODE, SCRIPT_IBM, url, "{salida}", CHROME_PATH, str(IBM_ESPERA_MS * intento)],
               salida, TIMEOUT_IBM, cwd=DIR_IBM)

# ======================================================================
# CELDA 10
# ======================================================================
# ============================================================
# BÚSQUEDA EN INTERNET (cuando a un subsector se le acaban los candidatos)
# ============================================================
import base64, html as html_lib
from urllib.parse import unquote, parse_qs

RUTA_BUSQUEDA = os.path.join(FUENTES, "busqueda_web.csv")
NO_SON_SITIOS_PROPIOS = ("wikipedia.org", "facebook.com", "instagram.com", "linkedin.com", "youtube.com", "twitter.com",
                         "x.com", "tiktok.com", "google.", "bing.com", "duckduckgo.com", "datos.gov.co",
                         "computrabajo", "elempleo.com", "paginasamarillas", "einforma", "empresite", "informacolombia",
                         "dnb.com", "tripadvisor", "eltiempo.com", "semana.com", "portafolio.co", "larepublica.co",
                         "elespectador.com", "infobae.com", "valoraanalitik", "forbes", "bloomberg",
                         "mercadolibre.com", "amazon.", "glassdoor", "indeed", "crunchbase")
ES_ARTICULO = re.compile(r"\b(mejores|top \d+|lista|listado|ranking|cuáles son|cuales son|directorio|noticias?|blog)\b", re.I)

def consultas_para(sector, sub):
    # Frases de búsqueda: las de marco_muestral.json ("busqueda") o, si no hay, a partir del nombre del subsector.
    propias = MARCO["sectores"][sector][sub].get("busqueda")
    if propias:
        return propias
    terminos = [t.strip() for t in re.split(r",| y | e ", re.sub(r"\(.*?\)", "", sub)) if len(t.strip()) > 3]
    return [f"{t} Colombia sitio oficial" for t in terminos] + [f"{t} colombianas" for t in terminos]

def buscar(consulta):
    # DuckDuckGo (versión HTML); si no responde o no da resultados, Bing. Devuelve [(url, título)].
    res = []
    try:
        r = SESION.get("https://html.duckduckgo.com/html/", params={"q": consulta, "kl": "co-es"}, timeout=30)
        for href, titulo in re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S):
            href = html_lib.unescape(href)
            if "uddg=" in href:
                href = unquote(parse_qs(urlparse(href).query)["uddg"][0])
            res.append((href, titulo))
    except Exception:
        pass
    if not res:
        try:
            r = SESION.get("https://www.bing.com/search", params={"q": consulta, "cc": "CO", "setlang": "es"}, timeout=30)
            for href, titulo in re.findall(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S):
                href = html_lib.unescape(href)
                u = parse_qs(urlparse(href).query).get("u", [""])[0]
                if "bing.com/ck/a" in href and u.startswith("a1"):
                    href = base64.urlsafe_b64decode(u[2:] + "=" * (-len(u[2:]) % 4)).decode("utf-8", "ignore")
                res.append((href, titulo))
        except Exception:
            pass
    return [(u, re.sub(r"<[^>]+>|\s+", " ", html_lib.unescape(t)).strip()) for u, t in res if u.startswith("http")]

DOMINIOS_VISTOS = set(marco["dominio"]) | excluidos
BUSQUEDA_AGOTADA = set()

def incorporar(c):
    # Agrega un sitio encontrado en internet al final de su subsector.
    ESTRATOS[(c["sector"], c["subsector"])]["candidatos"].append(c)
    CANDIDATO_POR_ID[c["id"]] = c
    DOMINIOS_VISTOS.add(c["dominio"])

if os.path.exists(RUTA_BUSQUEDA):                       # lo encontrado en ejecuciones anteriores
    for c in pd.read_csv(RUTA_BUSQUEDA, dtype=str).fillna("").to_dict("records"):
        if c["id"] not in CANDIDATO_POR_ID and (c["sector"], c["subsector"]) in ESTRATOS:
            c["busqueda_web"] = True
            incorporar(c)

def buscar_en_internet(clave, cuantos):
    # Busca sitios nuevos para un subsector y los agrega como candidatos. Devuelve cuántos encontró.
    sector, sub = clave
    publico = "públic" in sub.lower()
    nuevos = []
    for consulta in consultas_para(sector, sub):
        for url, titulo in buscar(consulta):
            p = urlparse(url)
            home = normalizar_url(f"https://{p.hostname}") if p.hostname else None
            if not home or p.path.strip("/").count("/") >= 1 or ES_ARTICULO.search(titulo):
                continue                                    # solo páginas de inicio, no artículos ni listas
            dominio = host_sin_www(home)
            if (dominio in DOMINIOS_VISTOS or dominio_base(home) in excluidos
                    or any(x in url for x in NO_SON_SITIOS_PROPIOS)
                    or dominio.split(".")[-1] in CCTLD_EXTRANJEROS
                    or (not publico and re.search(r"\.(gov|mil)\.co$", dominio))):
                continue
            c = dict(nombre=re.split(r" [|\-–:] ", titulo)[0][:80] or dominio, url=home, sector=sector, subsector=sub,
                     fuente=f'Búsqueda web: "{consulta}"', origen_confianza="media",
                     nota=f"encontrado el {time.strftime('%Y-%m-%d')} en {url}", busqueda_web=True,
                     dominio=dominio, id=crear_id(home))
            if c["id"] in CANDIDATO_POR_ID:
                continue
            incorporar(c)
            nuevos.append(c)
            if len(nuevos) >= cuantos:
                break
        if len(nuevos) >= cuantos:
            break
        time.sleep(3)                                       # pausa entre búsquedas para no saturar el buscador
    if nuevos:
        pd.DataFrame(nuevos).to_csv(RUTA_BUSQUEDA, mode="a", header=not os.path.exists(RUTA_BUSQUEDA),
                                    index=False, encoding="utf-8-sig")
    print(f"🔎 {sub} ({sector}): {len(nuevos)} sitios nuevos encontrados en internet")
    return len(nuevos)

# ======================================================================
# CELDA 11
# ======================================================================
# ============================================================
# AGENTE VERIFICADOR: SITIO POR SITIO
# ============================================================
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

RUTA_ESTADO = os.path.join(RESULTADOS, "estado.json")
ESTADO = {}                                   # id → decisión y resultados de cada sitio probado
if os.path.exists(RUTA_ESTADO):
    with open(RUTA_ESTADO, encoding="utf-8") as f:
        ESTADO = json.load(f)
_candado = threading.Lock()

def registrar(c, **datos):
    with _candado:
        ESTADO.setdefault(c["id"], {"id": c["id"], "sector": c["sector"], "subsector": c["subsector"]}).update(datos)

def guardar_estado():
    with _candado:
        guardar_json(ESTADO, RUTA_ESTADO)

def descartar(c, paso, motivo, temporal=False):
    """Falla temporal → se reintenta al final de la fila. Falla definitiva → descartado y se borran sus reportes."""
    reintentos = ESTADO.get(c["id"], {}).get("reintentos", 0)
    if temporal and reintentos < MAX_REINTENTOS_TEMPORALES:
        registrar(c, decision="reintentar", reintentos=reintentos + 1, paso=paso, motivo=motivo)
        return
    registrar(c, decision="descartado", paso=paso, motivo=motivo, fecha=time.strftime("%Y-%m-%d %H:%M"))
    for h in HERRAMIENTAS:
        if os.path.exists(ruta_reporte(h, c)):
            os.remove(ruta_reporte(h, c))

def pasar_por(h, c):
    """Audita el sitio con una herramienta (reutiliza el reporte si es reciente) y lo valida."""
    rev, intento = revisar_reporte(h, c), 0
    while rev["estado"] != "ok" and intento < INTENTOS:
        intento += 1
        try:
            auditar(h, c, ruta_reporte(h, c), intento)
            rev = revisar_reporte(h, c)
        except subprocess.TimeoutExpired:
            rev = {"estado": "fallo", "motivo": "timeout"}
        except Exception as e:
            rev = {"estado": "fallo", "motivo": str(e)}
    if rev["estado"] == "sospechoso":
        rev["motivo"] = "; ".join(rev["sospechas"])
    return rev

def verificar_sitio(c):
    """Los cinco pasos seguidos. Devuelve (paso_que_falló, motivo) o (None, None) si el sitio entra a la muestra."""
    r = prechequeo(c)
    if not r["ok"]:
        descartar(c, "prechequeo", r["motivo"], r["temporal"])
        return "prechequeo", r["motivo"]
    c["url_auditada"] = r["url_auditada"]
    registrar(c, url_auditada=c["url_auditada"], senales_colombia=r["senales_colombia"])
    resumenes = {}
    for h in HERRAMIENTAS:
        rev = pasar_por(h, c)
        if rev["estado"] != "ok":
            descartar(c, h, rev.get("motivo"), es_temporal(rev.get("motivo")))
            return h, rev.get("motivo")
        resumenes[h] = {k: v for k, v in rev.items() if k not in ("estado", "sospechas")}
    problema = consistencia(resumenes)
    if problema:
        descartar(c, "consistencia", problema)
        return "consistencia", problema
    registrar(c, decision="aceptado", fecha=time.strftime("%Y-%m-%d %H:%M"), fecha_ts=time.time(), **resumenes)
    return None, None

# --- Selección del siguiente sitio ---
META_SECTOR = pd.Series(SITIOS_WEB_OBTENIDOS).groupby(level=0).sum()      # 200 por sector

def aceptados_sector(s):
    return sum(1 for e in ESTADO.values() if e.get("decision") == "aceptado" and e["sector"] == s)

def aceptados_en(clave):
    return sum(1 for e in ESTADO.values() if e.get("decision") == "aceptado" and (e["sector"], e["subsector"]) == clave)

def disponibles_en(clave):
    """Candidatos sin probar del subsector (en su orden aleatorio) y, al final, los que tuvieron una falla temporal."""
    nuevos = [c for c in ESTRATOS[clave]["candidatos"] if ESTADO.get(c["id"], {}).get("decision") is None]
    reintentos = [c for c in ESTRATOS[clave]["candidatos"] if ESTADO.get(c["id"], {}).get("decision") == "reintentar"]
    return nuevos + reintentos

def faltan_en(clave, en_curso):
    corriendo = sum(1 for c in en_curso.values() if (c["sector"], c["subsector"]) == clave)
    return ESTRATOS[clave]["sitios_web_obtenidos"] - aceptados_en(clave) - corriendo

def sector_lleno(sector, en_curso):
    corriendo = sum(1 for c in en_curso.values() if c["sector"] == sector)
    return aceptados_sector(sector) + corriendo >= META_SECTOR[sector]

def siguiente_candidato(en_curso):
    """Del subsector al que proporcionalmente más le falta, su siguiente candidato (sin pasar de 200 por sector)."""
    opciones = [(faltan_en(k, en_curso) / e["sitios_web_obtenidos"], k) for k, e in ESTRATOS.items()
                if e["sitios_web_obtenidos"] and faltan_en(k, en_curso) > 0 and disponibles_en(k)
                and not sector_lleno(k[0], en_curso)]
    return disponibles_en(max(opciones)[1])[0] if opciones else None

def buscar_faltantes(en_curso):
    """Busca en internet para los subsectores a los que les faltan sitios y ya no tienen candidatos."""
    encontrados = 0
    for clave in ESTRATOS:
        if (faltan_en(clave, en_curso) > 0 and not disponibles_en(clave) and clave not in BUSQUEDA_AGOTADA
                and not sector_lleno(clave[0], en_curso)):
            n = buscar_en_internet(clave, max(10, 3 * faltan_en(clave, en_curso)))
            if n == 0:
                BUSQUEDA_AGOTADA.add(clave)
            encontrados += n
    return encontrados > 0

REDISTRIBUCIONES = []
def redistribuir(en_curso):
    """Si ni internet da más sitios para un subsector, cede sus cupos al subsector del mismo sector con más candidatos de sobra."""
    movido = False
    for clave, est in ESTRATOS.items():
        while faltan_en(clave, en_curso) > 0 and not disponibles_en(clave) and clave in BUSQUEDA_AGOTADA:
            sobrantes = {k: len(disponibles_en(k)) - max(0, faltan_en(k, en_curso)) for k in ESTRATOS
                         if k[0] == clave[0] and k != clave}
            sobrantes = {k: v for k, v in sobrantes.items() if v > 0}
            if not sobrantes:
                break
            receptor = max(sobrantes, key=sobrantes.get)
            est["sitios_web_obtenidos"] -= 1
            ESTRATOS[receptor]["sitios_web_obtenidos"] += 1
            REDISTRIBUCIONES.append({"sector": clave[0], "de": clave[1], "a": receptor[1]})
            movido = True
    return movido

# --- Bucle principal ---
for e in ESTADO.values():
    if e.get("decision") == "en_curso":                     # quedó a medias en una ejecución anterior
        e["decision"] = None
    if e.get("decision") == "aceptado" and time.time() - e.get("fecha_ts", 0) > VENTANA_DIAS * 86400:
        e["decision"] = None                                # aceptado hace más de VENTANA_DIAS: se vuelve a auditar

t_inicio, procesados = time.time(), 0
en_curso = {}
with ThreadPoolExecutor(max_workers=SITIOS_EN_PARALELO) as ex:
    while True:
        while len(en_curso) < SITIOS_EN_PARALELO:
            c = siguiente_candidato(en_curso)
            if c is None and buscar_faltantes(en_curso):           # 1.º buscar más sitios en internet
                c = siguiente_candidato(en_curso)
            if c is None and redistribuir(en_curso):               # 2.º mover cupos dentro del sector
                c = siguiente_candidato(en_curso)
            if c is None:
                break
            registrar(c, decision="en_curso")
            en_curso[ex.submit(verificar_sitio, c)] = c
        if not en_curso:
            break
        hechos, _ = wait(list(en_curso), return_when=FIRST_COMPLETED)
        for fut in hechos:
            c = en_curso.pop(fut)
            try:
                paso, motivo = fut.result()
            except Exception as e:
                paso, motivo = "error", str(e)[-200:]
                descartar(c, paso, motivo)
            procesados += 1
            total = sum(aceptados_sector(s) for s in META_SECTOR.index)
            if paso is None:
                print(f"✅ {total:>4}/{META_SECTOR.sum()} | {c['sector']} {aceptados_sector(c['sector'])}/{META_SECTOR[c['sector']]}"
                      f" | {c['nombre'][:45]} — pasó las 3 herramientas")
            else:
                accion = "se reintentará al final" if ESTADO[c["id"]]["decision"] == "reintentar" else "se reemplaza"
                print(f"❌ {total:>4}/{META_SECTOR.sum()} | {c['sector']} | {c['nombre'][:45]} — falló en {paso}: "
                      f"{str(motivo)[:90]} → {accion}")
            if procesados % 5 == 0:
                guardar_estado()
guardar_estado()
print(f"\n⏱️ {(time.time() - t_inicio) / 60:.0f} min | sitios procesados en esta ejecución: {procesados}")

# ======================================================================
# CELDA 12
# ======================================================================
# ============================================================
# MUESTRA FINAL, DESCARTES Y RESUMEN
# ============================================================
filas = []
for e in ESTADO.values():
    c = CANDIDATO_POR_ID.get(e["id"], {})
    filas.append({"id": e["id"], "nombre": c.get("nombre"), "sector": e["sector"], "subsector": e["subsector"],
                  "url": c.get("url"), "url_auditada": e.get("url_auditada"), "fuente": c.get("fuente"),
                  "busqueda_web": c.get("busqueda_web"), "origen_confianza": c.get("origen_confianza"), "nota": c.get("nota"),
                  "decision": e.get("decision"), "paso": e.get("paso"), "motivo": e.get("motivo"), "fecha": e.get("fecha"),
                  "pa11y_issues": (e.get("pa11y") or {}).get("total_issues"),
                  "lighthouse_accesibilidad": (e.get("lighthouse") or {}).get("accesibilidad"),
                  "ibm_violaciones": (e.get("ibm") or {}).get("violaciones")})
tabla_estado = pd.DataFrame(filas)
muestra = tabla_estado[tabla_estado["decision"] == "aceptado"].drop(columns=["decision", "paso", "motivo"]) \
    .sort_values(["sector", "subsector", "nombre"])
descartes = tabla_estado[tabla_estado["decision"] == "descartado"]
muestra.to_csv(os.path.join(RESULTADOS, "muestra_final.csv"), index=False, encoding="utf-8-sig")
descartes.to_csv(os.path.join(RESULTADOS, "descartes.csv"), index=False, encoding="utf-8-sig")

for paso in ["prechequeo"] + HERRAMIENTAS + ["consistencia", "error"]:
    flujo[f"Descartados en {paso}"] = int((descartes["paso"] == paso).sum())
flujo["Con falla temporal sin reintentar (su subsector ya se llenó)"] = int(tabla_estado["decision"].isin(["reintentar", "en_curso"]).sum())
flujo["Muestra final"] = len(muestra)
flujo["Muestra final: sitios encontrados en internet"] = int(muestra["busqueda_web"].astype(str).isin(["True", "1"]).sum())
por_sector = muestra.groupby("sector").size().reindex(META_SECTOR.index, fill_value=0)
for s in META_SECTOR.index:
    flujo[f"Sector {s}: aceptados / meta"] = f"{por_sector[s]} / {META_SECTOR[s]}"
if REDISTRIBUCIONES:
    for (sector, de, a), n in pd.DataFrame(REDISTRIBUCIONES).value_counts().items():
        flujo[f"Cupos movidos en {sector}: {de} → {a}"] = int(n)
pd.DataFrame(list(flujo.items()), columns=["paso", "sitios"]).to_csv(
    os.path.join(RESULTADOS, "resumen_seleccion.csv"), index=False, encoding="utf-8-sig")
for paso, n in flujo.items():
    print(f"{paso:<60} {n:>9}")

MUESTRA_COMPLETA = bool((por_sector >= META_SECTOR).all())
if MUESTRA_COMPLETA:
    print(f"\n✅ Muestra completa: {META_SECTOR.iloc[0]} sitios en cada sector")
else:
    print("\n❌ Muestra incompleta: se agotaron los candidatos y la búsqueda en internet en:")
    for s in META_SECTOR.index[por_sector < META_SECTOR]:
        print(f"   {s}: faltan {META_SECTOR[s] - por_sector[s]} → agrega filas en config/candidatos/ y vuelve a ejecutar")
if len(muestra):
    fechas = pd.to_datetime(muestra["fecha"])
    print(f"🗓️ Auditorías entre {fechas.min():%Y-%m-%d} y {fechas.max():%Y-%m-%d}")
if len(descartes):
    print("\nMotivos de descarte más frecuentes:")
    print(descartes["motivo"].str.slice(0, 70).value_counts().head(10).to_string())

# ======================================================================
# CELDA 13
# ======================================================================
# ============================================================
# PRUEBA DE ESTABILIDAD (test-retest)
# ============================================================
from scipy.stats import spearmanr
RUTA_ESTABILIDAD = os.path.join(RESULTADOS, "estabilidad")

def medir(h, ruta):
    with open(ruta, encoding="utf-8") as f:
        d = json.load(f)
    if h == "pa11y":
        return {"pa11y_issues": len(d["issues"])}
    if h == "lighthouse":
        return {"lighthouse_accesibilidad": (d["categories"]["accessibility"]["score"] or 0) * 100}
    return {"ibm_violaciones": d["conteos"].get("violation", 0), "ibm_potenciales": d["conteos"].get("potentialviolation", 0)}

if not PORCENTAJE_ESTABILIDAD:
    print("Prueba de estabilidad desactivada.")
elif not MUESTRA_COMPLETA:
    print("La prueba de estabilidad se hace cuando la muestra esté completa.")
else:
    submuestra = muestra.sample(n=max(3, round(len(muestra) * PORCENTAJE_ESTABILIDAD)), random_state=SEMILLA)
    filas = []
    for r in submuestra.itertuples():
        c = {**CANDIDATO_POR_ID[r.id], "url_auditada": r.url_auditada}
        fila = {"id": r.id, "sector": r.sector}
        for h in HERRAMIENTAS:
            fila.update({k + "_1": v for k, v in medir(h, ruta_reporte(h, c)).items()})
            ruta2 = ruta_reporte(h, c, base=RUTA_ESTABILIDAD)
            try:
                if not os.path.exists(ruta2):
                    auditar(h, c, ruta2)
                fila.update({k + "_2": v for k, v in medir(h, ruta2).items()})
            except Exception as e:
                fila[f"{h}_error"] = str(e)[:200]
        filas.append(fila)
    mediciones = pd.DataFrame(filas)
    mediciones.to_csv(os.path.join(RUTA_ESTABILIDAD, "mediciones.csv"), index=False, encoding="utf-8-sig")
    resumen = []
    for m in ["pa11y_issues", "lighthouse_accesibilidad", "ibm_violaciones", "ibm_potenciales"]:
        par = mediciones[[f"{m}_1", f"{m}_2"]].apply(pd.to_numeric, errors="coerce").dropna() \
            if f"{m}_2" in mediciones else pd.DataFrame()
        if len(par) >= 3:
            a, b = par.iloc[:, 0], par.iloc[:, 1]
            cambio = (b - a).abs() / a.abs().clip(lower=1)
            resumen.append({"metrica": m, "sitios": len(par), "spearman": round(spearmanr(a, b).correlation, 3),
                            "diferencia_relativa_mediana": round(cambio.median(), 3),
                            "pct_sitios_cambio_menor_10": round((cambio < 0.10).mean() * 100, 1)})
    resumen = pd.DataFrame(resumen)
    resumen.to_csv(os.path.join(RUTA_ESTABILIDAD, "estabilidad.csv"), index=False, encoding="utf-8-sig")
    display(resumen)

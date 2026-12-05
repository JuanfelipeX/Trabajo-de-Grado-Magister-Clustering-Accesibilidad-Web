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
SITIOS_POR_SECTOR = 200
SEMILLA = 2026                  # para elegir al azar los sitios de la prueba de estabilidad

# Organizaciones que NO son de origen colombiano (filiales de grupos extranjeros): nunca entran al listado
EXCLUIDOS = ["britishcouncil.co", "skandia.com.co", "ilumno.com", "claro.com.co", "movistar.co", "wom.co",
             "falabella.com.co", "homecenter.com.co", "tiendasjumbo.co", "cruzverde.com.co", "farmatodo.com.co",
             "locatelcolombia.com", "bbva.com.co", "itau.co", "bancopichincha.com.co", "bancofalabella.com.co",
             "nu.com.co", "mercadolibre.com.co", "dafiti.com.co", "yanbal.com", "esika.com"]

SITIOS_EN_PARALELO = 3          # sitios que se evalúan a la vez (cada uno pasa por las 3 herramientas seguidas)
VENTANA_DIAS = 30               # un sitio aprobado hace más de estos días se vuelve a evaluar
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
# RUTAS
# ============================================================
import os, json, time, re, shutil, subprocess, threading, tempfile
from urllib.parse import urlparse
import pandas as pd
import requests

try:
    display                       # existe en Jupyter; fuera de él se imprime la tabla
except NameError:
    def display(x):
        print(x.to_string() if hasattr(x, "to_string") else x)

# Carpeta de la etapa: la que contiene sitios_a_evaluar/
RAIZ = next((os.path.abspath(p) for p in [".", "1_Extraccion_Datos", os.path.join("Desarrollo Tecnico", "1_Extraccion_Datos")]
             if os.path.isdir(os.path.join(p, "sitios_a_evaluar"))), None)
assert RAIZ, "Ejecuta el notebook desde la carpeta 1_Extraccion_Datos"
CARPETA_LISTAS = os.path.join(RAIZ, "sitios_a_evaluar")
RESULTADOS = os.path.join(RAIZ, "resultados")
TEMP = os.path.join(tempfile.gettempdir(), "extraccion_temp")
for carpeta in [RESULTADOS, TEMP]:
    os.makedirs(carpeta, exist_ok=True)

ARCHIVO_SECTOR = {"Salud": "salud.csv", "Educacion": "educacion.csv", "Financiero": "financiero.csv",
                  "Tecnologia": "tecnologia.csv", "E-commerce": "ecommerce.csv"}
HERRAMIENTAS = ["pa11y", "lighthouse", "ibm"]                 # orden en que se audita cada sitio
CARPETA = {"pa11y": "Pa11y", "lighthouse": "Lighthouse", "ibm": "IBM"}
RUTA_DESCARTES = os.path.join(RESULTADOS, "descartes.csv")

def guardar_json(datos, ruta):
    """Escribe primero un temporal y luego lo renombra: si se corta la luz no queda un archivo a medias."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + ".tmp", "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False, default=str)
    os.replace(ruta + ".tmp", ruta)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
SESION = requests.Session()
SESION.headers.update({"User-Agent": UA, "Accept-Language": "es-CO,es;q=0.9"})
print(f"📂 Listados: {CARPETA_LISTAS}\n📂 Resultados: {RESULTADOS}")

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

CCTLD_EXTRANJEROS = {"mx", "pe", "cl", "ar", "ec", "es", "br", "ve", "uy", "py", "bo", "pa", "cr", "gt", "do", "us", "uk"}

def crear_id(u):
    ruta = urlparse(u).path.strip("/")
    return re.sub(r"[^a-z0-9]+", "_", (host_sin_www(u) + ("_" + ruta if ruta else "")).lower()).strip("_")[:80]

# ======================================================================
# CELDA 4
# ======================================================================
# ============================================================
# BÚSQUEDA EN INTERNET (para reemplazar un sitio que falla por otro del mismo subsector)
# ============================================================
import base64, html as html_lib
from urllib.parse import unquote, parse_qs

NO_SON_SITIOS_PROPIOS = ("wikipedia.org", "facebook.com", "instagram.com", "linkedin.com", "youtube.com", "twitter.com",
                         "x.com", "tiktok.com", "google.", "bing.com", "duckduckgo.com", "datos.gov.co",
                         "computrabajo", "elempleo.com", "paginasamarillas", "einforma", "empresite", "informacolombia",
                         "dnb.com", "tripadvisor", "eltiempo.com", "semana.com", "portafolio.co", "larepublica.co",
                         "elespectador.com", "infobae.com", "valoraanalitik", "forbes", "bloomberg",
                         "mercadolibre.com", "amazon.", "glassdoor", "indeed", "crunchbase")
ES_ARTICULO = re.compile(r"\b(mejores|top \d+|lista|listado|ranking|cuáles son|cuales son|directorio|noticias?|blog)\b", re.I)
DOMINIOS_VISTOS = set(EXCLUIDOS)      # lo que ya está en los listados o ya se descartó (se llena más abajo)
BUSQUEDA_AGOTADA = set()              # subsectores para los que internet ya no dio nada nuevo en esta ejecución

CIUDADES = ["Bogotá", "Medellín", "Cali", "Barranquilla", "Bucaramanga", "Cartagena", "Pereira", "Manizales"]

def consultas_para(sub):
    # "Bancos" → "Bancos Colombia sitio oficial", "Bancos colombianos", "Bancos Bogotá", "Bancos Medellín", ...
    terminos = [t.strip() for t in re.split(r",| y | e ", re.sub(r"\(.*?\)", "", sub)) if len(t.strip()) > 3]
    return ([f"{t} Colombia sitio oficial" for t in terminos] + [f"{t} colombianos" for t in terminos]
            + [f"{t} {ciudad}" for ciudad in CIUDADES for t in terminos])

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

def buscar_en_internet(sector, sub, cuantos):
    # Devuelve hasta `cuantos` sitios nuevos (filas para el listado) del subsector, encontrados en internet.
    if (sector, sub) in BUSQUEDA_AGOTADA:
        return []
    publico = bool(re.search(r"públic|ESE", sub))
    nuevos = []
    for consulta in consultas_para(sub):
        for url, titulo in buscar(consulta):
            p = urlparse(url)
            home = normalizar_url(f"https://{p.hostname}") if p.hostname else None
            if not home or p.path.strip("/").count("/") >= 1 or ES_ARTICULO.search(titulo):
                continue                                    # solo páginas de inicio, no artículos ni listas
            dominio = host_sin_www(home)
            if (dominio in DOMINIOS_VISTOS or dominio_base(home) in DOMINIOS_VISTOS
                    or any(x in url for x in NO_SON_SITIOS_PROPIOS) or dominio.split(".")[-1] in CCTLD_EXTRANJEROS
                    or (not publico and re.search(r"\.(gov|mil)\.co$", dominio))):
                continue
            DOMINIOS_VISTOS.add(dominio)
            nuevos.append(dict(nombre=re.split(r" [|\-–:] ", titulo)[0][:80] or dominio, url=home, subsector=sub,
                               fuente=f'Búsqueda web: "{consulta}"',
                               nota=f"encontrado el {time.strftime('%Y-%m-%d')} en {url}"))
            if len(nuevos) >= cuantos:
                break
        if len(nuevos) >= cuantos:
            break
        time.sleep(3)                                       # pausa entre búsquedas para no saturar el buscador
    if not nuevos:
        BUSQUEDA_AGOTADA.add((sector, sub))
    print(f"🔎 {sector} / {sub}: {len(nuevos)} sitios encontrados en internet")
    return nuevos

# ======================================================================
# CELDA 5
# ======================================================================
# ============================================================
# LISTADOS: LECTURA Y GUARDADO
# ============================================================
COLUMNAS = ["nombre", "url", "subsector", "fuente", "nota", "estado", "fecha_evaluacion"]

def leer_listado(sector):
    df = pd.read_csv(os.path.join(CARPETA_LISTAS, ARCHIVO_SECTOR[sector]), dtype=str, encoding="utf-8-sig").fillna("")
    for col in COLUMNAS:
        if col not in df:
            df[col] = ""
    df["estado"] = df["estado"].replace("", "pendiente")
    return df[COLUMNAS]

def guardar_listado(sector):
    # Guarda el listado del sector (si el CSV está abierto en Excel, espera a que lo cierres).
    ruta = os.path.join(CARPETA_LISTAS, ARCHIVO_SECTOR[sector])
    for intento in range(60):
        try:
            LISTADOS[sector].to_csv(ruta + ".tmp", index=False, encoding="utf-8-sig")
            os.replace(ruta + ".tmp", ruta)
            return
        except PermissionError:
            if intento == 0:
                print(f"⚠️ No se puede guardar {ARCHIVO_SECTOR[sector]}: ciérralo en Excel")
            time.sleep(5)

def registrar_descarte(sector, fila, paso, motivo, reemplazo=""):
    pd.DataFrame([{"fecha": time.strftime("%Y-%m-%d %H:%M"), "sector": sector, "subsector": fila["subsector"],
                   "nombre": fila["nombre"], "url": fila["url"], "fuente": fila["fuente"], "paso": paso,
                   "motivo": str(motivo)[:300], "reemplazado_por": reemplazo}]).to_csv(
        RUTA_DESCARTES, mode="a", header=not os.path.exists(RUTA_DESCARTES), index=False, encoding="utf-8-sig")

def reemplazo(sector, sub):
    # Busca en internet un sitio nuevo del MISMO subsector y lo agrega al listado como pendiente.
    nuevos = buscar_en_internet(sector, sub, 1)
    if not nuevos:
        return None
    fila = {**nuevos[0], "estado": "pendiente", "fecha_evaluacion": ""}
    LISTADOS[sector] = pd.concat([LISTADOS[sector], pd.DataFrame([fila])[COLUMNAS]], ignore_index=True)
    return fila

LISTADOS = {s: leer_listado(s) for s in ARCHIVO_SECTOR}
COLUMNAS_DESCARTES = ["fecha", "sector", "subsector", "nombre", "url", "fuente", "paso", "motivo", "reemplazado_por"]
descartados = (pd.read_csv(RUTA_DESCARTES, dtype=str).fillna("") if os.path.exists(RUTA_DESCARTES)
               else pd.DataFrame(columns=COLUMNAS_DESCARTES))
for df in list(LISTADOS.values()) + [descartados]:
    DOMINIOS_VISTOS.update(host_sin_www(u) for u in df["url"])      # nunca se vuelve a agregar un sitio ya usado

resumen_listados = pd.concat([df.assign(sector=s) for s, df in LISTADOS.items()]).groupby(["sector", "subsector"]).size()
display(resumen_listados.rename("sitios").to_frame())
print({s: len(df) for s, df in LISTADOS.items()})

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
        if c["fuente"].startswith("Búsqueda web") and c["sector"] == "E-commerce" and not re.search(TIENDA_EN_LINEA, html, re.I):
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
# AGENTE VERIFICADOR: SITIO POR SITIO
# ============================================================
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

def como_sitio(sector, fila):
    return {"id": crear_id(fila["url"]), "sector": sector, "subsector": fila["subsector"], "nombre": fila["nombre"],
            "url": fila["url"], "fuente": fila["fuente"]}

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
    """Los cinco pasos seguidos. Devuelve el paso que falló (None si pasó todo), el motivo y si la falla es temporal."""
    r = prechequeo(c)
    if not r["ok"]:
        return {"paso": "prechequeo", "motivo": r["motivo"], "temporal": r["temporal"]}
    c["url_auditada"] = r["url_auditada"]
    resumenes = {}
    for h in HERRAMIENTAS:
        rev = pasar_por(h, c)
        if rev["estado"] != "ok":
            return {"paso": h, "motivo": rev.get("motivo"), "temporal": es_temporal(rev.get("motivo"))}
        resumenes[h] = rev
    problema = consistencia(resumenes)
    if problema:
        return {"paso": "consistencia", "motivo": problema, "temporal": False}
    return {"paso": None, "url_auditada": c["url_auditada"]}

def borrar_reportes(c):
    for h in HERRAMIENTAS:
        if os.path.exists(ruta_reporte(h, c)):
            os.remove(ruta_reporte(h, c))

def aprobados(sector):
    return int((LISTADOS[sector]["estado"] == "ok").sum())

def siguiente(en_curso):
    """El próximo sitio pendiente, empezando por el sector que lleva menos aprobados."""
    ocupados = {c["url"] for c in en_curso.values()}
    opciones = []
    for s, df in LISTADOS.items():
        pend = df[(df["estado"] == "pendiente") & ~df["url"].isin(ocupados)]
        if len(pend):
            orden = pend["url"].map(lambda u: REINTENTOS.get(u, 0)).sort_values(kind="stable")
            opciones.append((aprobados(s), s, orden.index[0]))
    return min(opciones)[1:] if opciones else None

# Si en una ejecución anterior internet no dio reemplazo para algún sitio, se vuelve a intentar
pendientes_de_reemplazo = descartados[descartados["reemplazado_por"] == ""]
for s in LISTADOS:
    faltan = SITIOS_POR_SECTOR - len(LISTADOS[s])
    for sub in pendientes_de_reemplazo[pendientes_de_reemplazo["sector"] == s]["subsector"].tail(max(faltan, 0)):
        if reemplazo(s, sub) is not None:
            guardar_listado(s)

# Un sitio aprobado hace más de VENTANA_DIAS se vuelve a evaluar
REINTENTOS = {}
for s, df in LISTADOS.items():
    fechas = pd.to_datetime(df["fecha_evaluacion"], errors="coerce")
    df.loc[(df["estado"] == "ok") & (fechas < pd.Timestamp.now() - pd.Timedelta(days=VENTANA_DIAS)), "estado"] = "pendiente"

t_inicio, procesados = time.time(), 0
en_curso = {}
with ThreadPoolExecutor(max_workers=SITIOS_EN_PARALELO) as ex:
    while True:
        while len(en_curso) < SITIOS_EN_PARALELO and (sig := siguiente(en_curso)):
            s, i = sig
            c = como_sitio(s, LISTADOS[s].loc[i])
            en_curso[ex.submit(verificar_sitio, c)] = c
        if not en_curso:
            break
        hechos, _ = wait(list(en_curso), return_when=FIRST_COMPLETED)
        for fut in hechos:
            c = en_curso.pop(fut)
            s, procesados = c["sector"], procesados + 1
            try:
                r = fut.result()
            except Exception as e:
                r = {"paso": "error", "motivo": str(e)[-200:], "temporal": False}
            df = LISTADOS[s]
            fila_i = df.index[df["url"] == c["url"]]
            if not len(fila_i):
                continue
            i = fila_i[0]
            total = sum(aprobados(x) for x in LISTADOS)
            if r["paso"] is None:
                df.loc[i, ["estado", "fecha_evaluacion"]] = ["ok", time.strftime("%Y-%m-%d %H:%M")]
                print(f"✅ {total + 1:>4}/{SITIOS_POR_SECTOR * len(LISTADOS)} | {s} {aprobados(s)}/{SITIOS_POR_SECTOR} | "
                      f"{c['nombre'][:45]} — pasó las 3 herramientas")
            elif r["temporal"] and REINTENTOS.get(c["url"], 0) < MAX_REINTENTOS_TEMPORALES:
                REINTENTOS[c["url"]] = REINTENTOS.get(c["url"], 0) + 1
                print(f"⏳ {c['nombre'][:45]} — falla temporal en {r['paso']} ({str(r['motivo'])[:60]}): se reintentará más tarde")
            else:
                fila = df.loc[i].copy()
                LISTADOS[s] = df.drop(index=i).reset_index(drop=True)    # sale del listado
                borrar_reportes(c)
                nuevo = reemplazo(s, c["subsector"])
                registrar_descarte(s, fila, r["paso"], r["motivo"], "" if nuevo is None else nuevo["url"])
                print(f"❌ {c['nombre'][:40]} — falló en {r['paso']}: {str(r['motivo'])[:80]} → "
                      + ("⚠️ internet no dio un reemplazo de este subsector" if nuevo is None else f"entra {nuevo['nombre'][:40]} ({nuevo['url']})"))
            guardar_listado(s)
print(f"\n⏱️ {(time.time() - t_inicio) / 60:.0f} min | sitios evaluados en esta ejecución: {procesados}")

# ======================================================================
# CELDA 11
# ======================================================================
# ============================================================
# MUESTRA FINAL Y RESUMEN
# ============================================================
filas = []
for s, df in LISTADOS.items():
    for _, f in df[df["estado"] == "ok"].iterrows():
        c = {**como_sitio(s, f), "url_auditada": f["url"]}
        r = {h: revisar_reporte(h, c) for h in HERRAMIENTAS}
        filas.append({"id": c["id"], "sector": s, "subsector": f["subsector"], "nombre": f["nombre"], "url": f["url"],
                      "url_auditada": r["pa11y"].get("url_final") or f["url"], "fuente": f["fuente"],
                      "fecha_evaluacion": f["fecha_evaluacion"], "pa11y_issues": r["pa11y"].get("total_issues"),
                      "lighthouse_accesibilidad": r["lighthouse"].get("accesibilidad"),
                      "ibm_violaciones": r["ibm"].get("violaciones")})
muestra = pd.DataFrame(filas)
muestra.to_csv(os.path.join(RESULTADOS, "muestra_final.csv"), index=False, encoding="utf-8-sig")
descartes = pd.read_csv(RUTA_DESCARTES, dtype=str).fillna("") if os.path.exists(RUTA_DESCARTES) else pd.DataFrame(columns=["sector", "paso", "motivo"])

resumen = pd.DataFrame({
    "aprobados": {s: aprobados(s) for s in LISTADOS},
    "pendientes": {s: int((df["estado"] == "pendiente").sum()) for s, df in LISTADOS.items()},
    "aprobados_encontrados_en_internet": {s: int(((df["estado"] == "ok") & df["fuente"].str.startswith("Búsqueda web")).sum())
                                         for s, df in LISTADOS.items()},
})
for paso in ["prechequeo"] + HERRAMIENTAS + ["consistencia", "error"]:
    resumen[f"descartados_en_{paso}"] = descartes[descartes["paso"] == paso].groupby("sector").size()
resumen = resumen.fillna(0).astype(int)
resumen.loc["Total"] = resumen.sum()
resumen.to_csv(os.path.join(RESULTADOS, "resumen.csv"), encoding="utf-8-sig")
display(resumen.T)

MUESTRA_COMPLETA = all(aprobados(s) >= SITIOS_POR_SECTOR for s in LISTADOS)
print("\n✅ Muestra completa: 200 sitios aprobados en cada sector" if MUESTRA_COMPLETA else
      "\n❌ Muestra incompleta: " + ", ".join(f"{s} {aprobados(s)}/200" for s in LISTADOS if aprobados(s) < SITIOS_POR_SECTOR))
if len(muestra):
    fechas = pd.to_datetime(muestra["fecha_evaluacion"])
    print(f"🗓️ Auditorías entre {fechas.min():%Y-%m-%d} y {fechas.max():%Y-%m-%d}")
if len(descartes):
    print("\nMotivos de descarte más frecuentes:")
    print(descartes["motivo"].str.slice(0, 70).value_counts().head(10).to_string())

# ======================================================================
# CELDA 12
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
        c = {"id": r.id, "sector": r.sector, "url_auditada": r.url_auditada}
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

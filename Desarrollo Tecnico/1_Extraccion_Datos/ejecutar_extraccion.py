# -*- coding: utf-8 -*-
"""Extracción de datos y agente verificador (versión script de 1_Extraccion_Datos.ipynb).

Generado automáticamente a partir del notebook: no editar a mano.
Uso, desde la carpeta 1_Extraccion_Datos:  python -X utf8 -u ejecutar_extraccion.py
"""

# Todo lo que se imprime va también a resultados/log_extraccion.txt (para seguir el avance)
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
# PARÁMETROS (lo único que normalmente se modifica)
# ============================================================
import os

VERSION_MUESTRA = "muestra_1000"      # carpeta de salida dentro de "1. Obtencion"

# --- Piloto: verifica pocos sitios por sector antes de la ejecución completa ---
MODO_PILOTO = False                   # True = prueba piloto de 100 sitios (20 por sector)
SITIOS_PILOTO_POR_SECTOR = 20

# --- IBM Equal Access Accessibility Checker (gratis, código abierto) ---
IBM_POLITICA = "WCAG_2_2"             # conjunto de reglas: WCAG 2.2 (A y AA)
IBM_ESPERA_MS = 3000                  # espera tras la carga antes de evaluar

# --- Origen colombiano ---
ORIGENES_ACEPTADOS = {"alta", "media"}   # "media" entra, pero queda listado para revisión manual
USAR_FEDESOFT = True                  # descarga el directorio de afiliados de Fedesoft como fuente
                                      # (sus sitios solo entran si se marcan en fedesoft_revisado.csv)

# --- Selección ---
SEMILLA = None                        # None = usar la de marco_muestral.json
PRIORIZAR_MUESTRA_PREVIA = True       # los 250 sitios anteriores van primero en su estrato
DESCARTAR_SOSPECHOSOS = True          # un reporte "sospechoso" (0 hallazgos, página no cargada) descarta el sitio
REVERIFICAR = False                   # True = olvida decisiones anteriores y verifica todo de nuevo

# --- Calidad del agente verificador ---
VENTANA_DIAS = 30                     # todas las auditorías deben caer dentro de este número de días
MAX_REINTENTOS_TEMPORALES = 2         # veces que se reintenta un sitio con falla temporal (timeout, 5xx)
EXIGIR_ESPANOL = True                 # descarta páginas que no estén en español
TOLERANCIA_DOM = 4.0                  # Lighthouse e IBM deben ver un DOM de tamaño similar (máx. 4× de diferencia)
PRUEBA_ESTABILIDAD = True             # re-audita al azar un % de la muestra final para medir estabilidad
PORCENTAJE_ESTABILIDAD = 0.05         # 5 % (≈ 50 sitios en la muestra completa)
MAX_FACTOR_REDISTRIBUCION = 1.5       # un estrato puede recibir cupos de otros hasta 1,5× sus sitios web obtenidos originales

# --- Ejecución ---
WORKERS = {"prechequeo": 16, "pa11y": 2, "lighthouse": 2, "ibm": 2}
INTENTOS = 2
TIMEOUT_PRECHEQUEO = 25
TIMEOUT_LIGHTHOUSE = 180
TIMEOUT_PA11Y = 150
CATEGORIAS_LIGHTHOUSE = "accessibility,performance,seo,best-practices"   # solo "accessibility" ≈ 3× más rápido

CHROME_PATH = None                    # None = se detecta automáticamente (Windows, Linux, macOS o Colab)
import tempfile
TEMP_DIR = os.path.join(tempfile.gettempdir(), "extraccion_temp")

try:                                  # display() existe en Jupyter/Colab; fuera de ellos se imprime
    display
except NameError:
    def display(x):
        print(x.to_string() if hasattr(x, "to_string") else x)

# ======================================================================
# CELDA 2
# ======================================================================
# ============================================================
# GOOGLE DRIVE Y RUTAS
# ============================================================
import json, time, re, csv, io, shutil, subprocess, threading, random, urllib.request
from urllib.parse import urlparse
from collections import OrderedDict, Counter, defaultdict
import pandas as pd
import numpy as np

try:
    import google.colab  # noqa: F401
    EN_COLAB = True
except ImportError:
    EN_COLAB = False

# Carpeta de la etapa (la que contiene config/). Los resultados se guardan en <etapa>/resultados/
RAIZ_ETAPA = next((os.path.abspath(p) for p in [".", "1_Extraccion_Datos", os.path.join("Desarrollo Tecnico", "1_Extraccion_Datos")]
                   if os.path.isdir(os.path.join(p, "config"))), os.path.abspath("."))

if EN_COLAB:
    # En Colab el disco es temporal: los resultados se guardan en Google Drive
    from google.colab import drive
    if not os.path.exists("/content/drive/MyDrive"):
        drive.mount("/content/drive")
    RUTA_OBTENCION = os.path.join("/content/drive/MyDrive", "Trabajo de Grado", "Archivos_Generados", "1. Obtencion")
else:
    # En el computador: dentro de la carpeta de la etapa
    RUTA_OBTENCION = os.path.join(RAIZ_ETAPA, "resultados")
RUTA_VERSION = os.path.join(RUTA_OBTENCION, VERSION_MUESTRA)

HERRAMIENTAS = ["pa11y", "lighthouse", "ibm"]                  # orden de ejecución
CARPETA_HERRAMIENTA = {"lighthouse": "Lighthouse", "pa11y": "Pa11y", "ibm": "IBM"}
RUTA_MARCO = os.path.join(RUTA_VERSION, "Marco")
RUTA_VERIFICACION = os.path.join(RUTA_VERSION, "Verificacion")
RUTA_DESCARTADOS = os.path.join(RUTA_VERSION, "Descartados")
for r in [RUTA_VERSION, RUTA_MARCO, os.path.join(RUTA_MARCO, "fuentes"), RUTA_VERIFICACION, RUTA_DESCARTADOS, TEMP_DIR]:
    os.makedirs(r, exist_ok=True)

def guardar_json(datos, ruta):
    """Escritura atómica: evita archivos a medio escribir si la sesión se corta."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False, default=str)
    os.replace(tmp, ruta)

print("📂 Resultados de esta versión:", RUTA_VERSION)

# ======================================================================
# CELDA 3
# ======================================================================
# ============================================================
# CONFIGURACIÓN DE LA ETAPA (1_Extraccion_Datos/config)
# ============================================================
URL_CONFIG_GITHUB = ("https://raw.githubusercontent.com/JuanfelipeX/"
                     "Trabajo-de-Grado-Magister-Clustering-Accesibilidad-Web/main/Desarrollo%20Tecnico/1_Extraccion_Datos/config")

def leer_config(nombre, texto=False):
    """Busca el archivo en 1_Extraccion_Datos/config (copia local del repositorio); si no existe, lo descarga de GitHub."""
    for base in ["config", os.path.join("1_Extraccion_Datos", "config"),
                 os.path.join("Desarrollo Tecnico", "1_Extraccion_Datos", "config"),
                 "/content/Trabajo-de-Grado-Magister-Clustering-Accesibilidad-Web/Desarrollo Tecnico/1_Extraccion_Datos/config"]:
        ruta = os.path.join(base, nombre)
        if os.path.isfile(ruta):
            with open(ruta, encoding="utf-8") as f:
                contenido = f.read()
            return (contenido if texto else json.loads(contenido)), os.path.abspath(ruta)
    url = f"{URL_CONFIG_GITHUB}/{urllib.request.quote(nombre)}"
    with urllib.request.urlopen(url, timeout=30) as r:
        contenido = r.read().decode("utf-8")
    return (contenido if texto else json.loads(contenido)), url

MARCO, ORIGEN_MARCO = leer_config("marco_muestral.json")
SEMILLA = SEMILLA if SEMILLA is not None else MARCO["semilla"]

ARCHIVOS_CURADOS = ["salud.csv", "educacion.csv", "financiero.csv", "tecnologia.csv", "ecommerce.csv"]
SECTOR_DE_ARCHIVO = {"salud.csv": "Salud", "educacion.csv": "Educacion", "financiero.csv": "Financiero",
                     "tecnologia.csv": "Tecnologia", "ecommerce.csv": "E-commerce"}
curados = []
for archivo in ARCHIVOS_CURADOS:
    texto, _ = leer_config(f"candidatos/{archivo}", texto=True)
    for fila in csv.DictReader(io.StringIO(texto)):
        fila["sector"] = SECTOR_DE_ARCHIVO[archivo]
        curados.append(fila)

texto, _ = leer_config("exclusiones_origen.csv", texto=True)
EXCLUSIONES = list(csv.DictReader(io.StringIO(texto)))

try:
    previa, _ = leer_config("sitios_web.json")
    URLS_PREVIAS = {s["url"] for s in previa["sitios"]}
except Exception:
    URLS_PREVIAS = set()

try:
    texto, _ = leer_config("candidatos/fedesoft_revisado.csv", texto=True)
    FEDESOFT_REVISADO = {r["url"].strip(): r for r in csv.DictReader(io.StringIO(texto))}
except Exception:
    FEDESOFT_REVISADO = {}

SITIOS_WEB_OBTENIDOS = OrderedDict()
for sector, subs in MARCO["sectores"].items():
    for sub, cfg in subs.items():
        SITIOS_WEB_OBTENIDOS[(sector, sub)] = cfg["sitios_web_obtenidos"]

if MODO_PILOTO:
    factor = SITIOS_PILOTO_POR_SECTOR / MARCO["sitios_por_sector"]
    for sector in MARCO["sectores"]:
        claves = [k for k in SITIOS_WEB_OBTENIDOS if k[0] == sector]
        # reparto proporcional con redondeo de mayor residuo, para que sume exactamente lo pedido
        exactas = {k: SITIOS_WEB_OBTENIDOS[k] * factor for k in claves}
        base = {k: int(v) for k, v in exactas.items()}
        resto = SITIOS_PILOTO_POR_SECTOR - sum(base.values())
        for k in sorted(claves, key=lambda k: exactas[k] - base[k], reverse=True)[:resto]:
            base[k] += 1
        SITIOS_WEB_OBTENIDOS.update(base)

print(f"✅ Diseño: {ORIGEN_MARCO}")
print(f"🎯 Sitios objetivo: {sum(SITIOS_WEB_OBTENIDOS.values())} {'(PILOTO)' if MODO_PILOTO else ''} | semilla = {SEMILLA}")
print(f"📝 Candidatos curados: {len(curados)} | exclusiones por origen: {len(EXCLUSIONES)} | muestra previa: {len(URLS_PREVIAS)}")

# ======================================================================
# CELDA 4
# ======================================================================
# ============================================================
# UTILIDADES DE URL
# ============================================================
SLD_CO = {"com", "gov", "edu", "org", "net", "mil", "coop"}

def normalizar_url(u):
    u = str(u or "").strip().strip("/")
    if not u or u.lower() in {"nan", "no disponible en la fuente", "no aplica", "n/a", "sin dato"}:
        return None
    u = u.split()[0].replace("\\", "/")
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u.lstrip("/")
    p = urlparse(u)
    host = (p.hostname or "").lower().strip(".")
    if "." not in host or " " in host:
        return None
    ruta = p.path.rstrip("/")
    return f"https://{host}{ruta}"

def host_sin_www(u):
    return (urlparse(u).hostname or "").lower().removeprefix("www.")

def dominio_base(u_o_host):
    h = host_sin_www(u_o_host) if "://" in u_o_host else u_o_host.lower().removeprefix("www.")
    partes = h.split(".")
    if len(partes) >= 3 and partes[-1] == "co" and partes[-2] in SLD_CO:
        return ".".join(partes[-3:])
    return ".".join(partes[-2:])

def crear_id(u):
    h = host_sin_www(u)
    ruta = urlparse(u).path.strip("/")
    base = re.sub(r"[^a-z0-9]+", "_", (h + ("_" + ruta if ruta else "")).lower()).strip("_")
    return base[:80]

# ======================================================================
# CELDA 5
# ======================================================================
# ============================================================
# FUENTE 1: DAFP – UNIVERSO DE ENTIDADES PÚBLICAS
# ============================================================
FECHA = time.strftime("%Y-%m-%d")

def descargar_fuente(clave):
    cfg = MARCO["fuentes_oficiales"][clave]
    destino = os.path.join(RUTA_MARCO, "fuentes", f"{clave}_{FECHA}.csv")
    if os.path.exists(destino):
        return pd.read_csv(destino, dtype=str)
    df = pd.read_csv(cfg["api_csv"], dtype=str)
    df.to_csv(destino, index=False, encoding="utf-8-sig")
    return df

def asignar_dafp(fila):
    nombre = str(fila.get("nombre", "")).upper()
    sector = str(fila.get("sector", "")).upper()
    naturaleza = str(fila.get("naturaleza_juridica", "")).upper()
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
            or re.search(r"TELECOMUNICACI|TELEVISI|RADIO Y TELEVISI|\bCANAL\b|TELEFON", nombre)):
        return "Tecnologia", "Entidades públicas TIC, ciencia y medios públicos"
    return None, None

candidatos = []
try:
    dafp = descargar_fuente("dafp_universo_entidades")
    dafp = dafp[dafp["estado_ins"].str.upper().eq("ACTIVA")]
    for _, f in dafp.iterrows():
        sector, sub = asignar_dafp(f)
        url = normalizar_url(f.get("ccb_pagina_web"))
        if sector and url:
            candidatos.append(dict(nombre=str(f["nombre"]).title(), url=url, sector=sector, subsector=sub,
                                   fuente="Registro oficial: Función Pública (DAFP)",
                                   origen_confianza="alta", nota=f"{f.get('naturaleza_juridica','')} - {f.get('municipio','')}",
                                   prioridad_fuente=1))
    print(f"✅ DAFP: {len(dafp)} entidades activas → {len(candidatos)} candidatas en los 5 sectores")
except Exception as e:
    print(f"⚠️ No se pudo descargar DAFP: {e}")

# ======================================================================
# CELDA 6
# ======================================================================
# ============================================================
# FUENTE 2: SNIES – INSTITUCIONES DE EDUCACIÓN SUPERIOR
# ============================================================
def asignar_snies(f):
    caracter = str(f.get("car_cter_acad_mico", ""))
    oficial = str(f.get("sector", "")).lower().startswith("oficial")
    if caracter == "Universidad":
        return "Universidades públicas" if oficial else "Universidades privadas"
    if caracter.startswith("Institución Universitaria"):
        return "Instituciones universitarias y escuelas tecnológicas"
    if caracter in {"Institución Tecnológica", "Institución Técnica Profesional"}:
        return "Instituciones tecnológicas y técnicas profesionales"
    return None

try:
    snies = descargar_fuente("snies_ies")
    snies = snies[snies["principal_seccional"].str.lower().eq("principal") &
                  snies["estado"].str.lower().str.startswith("activa")]
    n0 = len(candidatos)
    for _, f in snies.iterrows():
        sub, url = asignar_snies(f), normalizar_url(f.get("p_gina_web"))
        if sub and url:
            candidatos.append(dict(nombre=str(f["nombre_instituci_n"]).title(), url=url, sector="Educacion",
                                   subsector=sub, fuente="Registro oficial: SNIES (Ministerio de Educación)",
                                   origen_confianza="alta",
                                   nota=f"{f.get('car_cter_acad_mico','')} - {f.get('municipio_domicilio','')}",
                                   prioridad_fuente=0))      # SNIES prevalece sobre DAFP para las IES
    print(f"✅ SNIES: {len(snies)} IES principales activas → {len(candidatos) - n0} candidatas")
except Exception as e:
    print(f"⚠️ No se pudo descargar SNIES: {e}")

# ======================================================================
# CELDA 7
# ======================================================================
# ============================================================
# FUENTE 3: FEDESOFT – DIRECTORIO DE AFILIADOS (software)
# ============================================================
import requests
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
SESION = requests.Session()
SESION.headers.update({"User-Agent": UA, "Accept-Language": "es-CO,es;q=0.9"})

def scrapear_fedesoft(max_paginas=40):
    destino = os.path.join(RUTA_MARCO, "fuentes", f"fedesoft_{FECHA}.csv")
    if os.path.exists(destino):
        return pd.read_csv(destino, dtype=str).fillna("").to_dict("records")
    perfiles = set()
    for pagina in range(1, max_paginas + 1):
        nuevos = 0
        for url in ([f"https://fedesoft.org/afiliados/?pg={pagina}", f"https://fedesoft.org/afiliados/page/{pagina}/"]
                    if pagina > 1 else ["https://fedesoft.org/afiliados/"]):
            try:
                html = SESION.get(url, timeout=30).text
            except Exception:
                continue
            for enlace in set(re.findall(r'href="(https://fedesoft\.org/directory/[^"#?]+/?)"', html)):
                if enlace not in perfiles:
                    perfiles.add(enlace); nuevos += 1
        if pagina > 1 and nuevos == 0:
            break
    filas = []
    for perfil in sorted(perfiles):
        try:
            html = SESION.get(perfil, timeout=30).text
            m = re.search(r"Sitio web:?\s*</[^>]+>\s*(?:<[^>]+>\s*)*<a[^>]+href=\"([^\"]+)\"", html, re.I) or \
                re.search(r"Sitio web:?.{0,300}?href=\"(https?://[^\"]+)\"", html, re.I | re.S)
            t = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
            nombre = re.sub("<[^>]+>", "", t.group(1)).strip() if t else perfil.rstrip("/").split("/")[-1]
            if m and "fedesoft.org" not in m.group(1):
                filas.append({"nombre": nombre, "url": m.group(1), "perfil_fedesoft": perfil})
        except Exception:
            pass
        time.sleep(0.3)
    pd.DataFrame(filas).to_csv(destino, index=False, encoding="utf-8-sig")
    return filas

if USAR_FEDESOFT:
    try:
        fedesoft = scrapear_fedesoft()
        por_revisar = []
        for f in fedesoft:
            url = normalizar_url(f["url"])
            if not url:
                continue
            revisado = FEDESOFT_REVISADO.get(url) or FEDESOFT_REVISADO.get(f["url"])
            incluir = revisado and str(revisado.get("incluir", "")).strip().lower() in {"si", "sí", "s", "1", "x"}
            candidatos.append(dict(nombre=f["nombre"], url=url, sector="Tecnologia",
                                   subsector="Software y servicios de TI",
                                   fuente="Fedesoft - Directorio de afiliados",
                                   # Revisado = sí → entra. Sin revisar: entra solo con dominio colombiano (.co);
                                   # el resto queda "por verificar" hasta que lo revises.
                                   origen_confianza="media" if (incluir or (not revisado and host_sin_www(url).endswith(".co")))
                                                    else "por_verificar",
                                   nota=f.get("perfil_fedesoft", ""), prioridad_fuente=3))
            if not revisado:
                por_revisar.append({"nombre": f["nombre"], "url": url, "perfil_fedesoft": f.get("perfil_fedesoft", ""),
                                    "incluir": "", "comentario": ""})
        ruta_rev = os.path.join(RUTA_MARCO, "fedesoft_por_revisar.csv")
        pd.DataFrame(por_revisar).to_csv(ruta_rev, index=False, encoding="utf-8-sig")
        print(f"✅ Fedesoft: {len(fedesoft)} afiliados con sitio web | sin revisar: {len(por_revisar)}")
        if por_revisar:
            print(f"   ✍️ Para usarlos: revisa {ruta_rev}, marca incluir = si/no y guárdalo como "
                  "config/candidatos/fedesoft_revisado.csv")
    except Exception as e:
        print(f"⚠️ No se pudo leer Fedesoft: {e}")

# ======================================================================
# CELDA 8
# ======================================================================
# ============================================================
# FUENTE 3b: DIRECTORIO DE FINTECH COLOMBIANAS (LatamFintech)
# ============================================================
# El directorio publica nombre, ciudad, categoría y PAÍS DE ORIGEN, pero no la página web.
# Se descubre el dominio probando variantes del nombre (empresa.co, empresa.com.co, empresa.com, ...)
# y solo se acepta si la página responde y el nombre de la empresa aparece en ella.
USAR_LATAMFINTECH = True
import unicodedata
from concurrent.futures import ThreadPoolExecutor

def sin_tildes(t):
    return "".join(ch for ch in unicodedata.normalize("NFD", t) if unicodedata.category(ch) != "Mn")

def descubrir_dominio(nombre, slug):
    base = re.sub(r"[^a-z0-9]", "", sin_tildes(slug.lower()))
    if len(base) < 3:
        return None
    clave = re.sub(r"[^a-z0-9]", "", sin_tildes(nombre.lower()))[:12]
    for url in [f"https://{base}.co", f"https://www.{base}.com.co", f"https://www.{base}.co", f"https://www.{base}.com",
                f"https://{base}.app", f"https://www.{base}.io"]:
        try:
            r = SESION.get(url, timeout=12, allow_redirects=True)
        except Exception:
            continue
        html = r.text[:20000].lower() if r.status_code < 400 else ""
        if not html or any(p in html for p in PATRONES_PARQUEO_MARCO):
            continue
        if clave and clave in re.sub(r"[^a-z0-9]", "", sin_tildes(html)):
            return r.url
    return None

PATRONES_PARQUEO_MARCO = ["domain is for sale", "buy this domain", "dominio en venta", "sedoparking", "hugedomains"]

def scrapear_latamfintech(max_paginas=6):
    destino = os.path.join(RUTA_MARCO, "fuentes", f"latamfintech_{FECHA}.csv")
    if os.path.exists(destino):
        return pd.read_csv(destino, dtype=str).fillna("").to_dict("records")
    perfiles = {}
    for pagina in range(1, max_paginas + 1):
        url = "https://www.latamfintech.co/countries/colombia" + (f"?98f25ef7_page={pagina}" if pagina > 1 else "")
        try:
            html = SESION.get(url, timeout=30).text
        except Exception:
            break
        nuevos = 0
        for slug in re.findall(r'href="/companies/([a-z0-9\-]+)"', html):
            if slug not in perfiles:
                perfiles[slug] = None; nuevos += 1
        if nuevos == 0:
            break

    def procesar(slug):
        try:
            html = SESION.get(f"https://www.latamfintech.co/companies/{slug}", timeout=30).text
        except Exception:
            return None
        texto = re.sub(r"<[^>]+>", " ", html)
        origen = re.search(r"Pa[ií]s de origen\s+([A-Za-zÁÉÍÓÚáéíóúñ ]+)", texto)
        pais = origen.group(1).strip().split("  ")[0] if origen else ""
        t = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        nombre = re.sub("<[^>]+>", "", t.group(1)).strip() if t else slug
        web = descubrir_dominio(nombre, slug) if pais.lower().startswith("colombia") else None
        return {"nombre": nombre, "slug": slug, "pais_origen": pais, "url": web or "",
                "perfil": f"https://www.latamfintech.co/companies/{slug}"}

    with ThreadPoolExecutor(max_workers=12) as ex:
        filas = [f for f in ex.map(procesar, list(perfiles)) if f]
    pd.DataFrame(filas).to_csv(destino, index=False, encoding="utf-8-sig")
    return filas

if USAR_LATAMFINTECH:
    try:
        fintech = scrapear_latamfintech()
        n0 = len(candidatos)
        for f in fintech:
            url = normalizar_url(f.get("url"))
            if url and str(f.get("pais_origen", "")).lower().startswith("colombia"):
                candidatos.append(dict(nombre=f["nombre"], url=url, sector="Financiero", subsector="Fintech, pagos y SEDPE",
                                       fuente="Directorio de fintech colombianas (LatamFintech)",
                                       origen_confianza="alta", nota=f"País de origen: Colombia - {f['perfil']}",
                                       prioridad_fuente=3))
        print(f"✅ LatamFintech: {len(fintech)} fintech | de origen colombiano y con web encontrada: {len(candidatos) - n0}")
    except Exception as e:
        print(f"⚠️ No se pudo leer LatamFintech: {e}")

# ======================================================================
# CELDA 9
# ======================================================================
# ============================================================
# FUENTE 4: LISTAS ELABORADAS PARA ESTE TRABAJO + DEPURACIÓN DEL MARCO
# ============================================================
for f in curados:
    url = normalizar_url(f.get("url"))
    if url:
        candidatos.append(dict(nombre=f["nombre"], url=url, sector=f["sector"], subsector=f["subsector"],
                               fuente=f.get("fuente", "Lista elaborada para este trabajo"),
                               origen_confianza=(f.get("origen_confianza") or "media").strip().lower(),
                               nota=f.get("nota", ""), prioridad_fuente=2))

marco = pd.DataFrame(candidatos)
marco["dominio"] = marco["url"].map(host_sin_www)
marco["muestra_previa"] = marco["url"].isin({normalizar_url(u) for u in URLS_PREVIAS})
flujo = OrderedDict()
flujo["1. Candidatos reunidos de todas las fuentes"] = len(marco)

# Estrato no definido en el diseño
estratos_validos = set(SITIOS_WEB_OBTENIDOS)
fuera = ~marco.apply(lambda r: (r["sector"], r["subsector"]) in estratos_validos, axis=1)
if fuera.any():
    print("⚠️ Candidatos con subsector que no existe en marco_muestral.json:")
    print(marco.loc[fuera, ["nombre", "sector", "subsector"]].to_string())
marco = marco[~fuera]

# Exclusión explícita por origen extranjero
dominios_excluidos = {host_sin_www(normalizar_url(e["url"])) for e in EXCLUSIONES if normalizar_url(e["url"])}
excl = marco["dominio"].isin(dominios_excluidos)
flujo["2. Excluidos por origen extranjero (lista de exclusión)"] = int(excl.sum())
marco = marco[~excl]

# Duplicados: mismo dominio en varias fuentes o sectores → se conserva la fuente de mayor prioridad
marco = marco.sort_values(["prioridad_fuente", "muestra_previa"], ascending=[True, False], kind="stable")
dup = marco.duplicated("dominio", keep="first")
flujo["3. Duplicados por dominio"] = int(dup.sum())
marco = marco[~dup]

# Confianza en el origen colombiano
no_ok = ~marco["origen_confianza"].isin(ORIGENES_ACEPTADOS)
flujo["4. Origen colombiano no confirmado (por verificar)"] = int(no_ok.sum())
marco = marco[~no_ok].copy()

marco["id"] = marco["url"].map(crear_id)
assert marco["id"].is_unique
flujo["5. Marco muestral elegible"] = len(marco)

marco.to_csv(os.path.join(RUTA_MARCO, f"marco_muestral_{FECHA}.csv"), index=False, encoding="utf-8-sig")

resumen = (marco.groupby(["sector", "subsector"]).size().rename("disponibles").to_frame()
           .join(pd.Series(SITIOS_WEB_OBTENIDOS, name="sitios_web_obtenidos").rename_axis(["sector", "subsector"]), how="right")
           .fillna(0).astype(int))
resumen["reserva"] = resumen["disponibles"] - resumen["sitios_web_obtenidos"]
display(resumen)
for k, v in flujo.items():
    print(f"{k:<58} {v:>6}")

# ======================================================================
# CELDA 10
# ======================================================================
rng = np.random.RandomState(SEMILLA)
marco = marco.sort_values("id").reset_index(drop=True)      # orden base estable antes de barajar
marco["orden_aleatorio"] = rng.permutation(len(marco))
claves_orden = (["muestra_previa", "orden_aleatorio"] if PRIORIZAR_MUESTRA_PREVIA else ["orden_aleatorio"])
marco = marco.sort_values(claves_orden, ascending=[False, True][-len(claves_orden):], kind="stable")

ESTRATOS = OrderedDict()
for clave, sitios_web_obtenidos in SITIOS_WEB_OBTENIDOS.items():
    sub = marco[(marco["sector"] == clave[0]) & (marco["subsector"] == clave[1])]
    ESTRATOS[clave] = {"sitios_web_obtenidos": sitios_web_obtenidos, "sitios_web_obtenidos_tras_redistribuir": sitios_web_obtenidos, "candidatos": sub.to_dict("records")}
CANDIDATO_POR_ID = {c["id"]: c for e in ESTRATOS.values() for c in e["candidatos"]}
print(f"✅ {len(ESTRATOS)} estratos listos | {len(CANDIDATO_POR_ID)} candidatos ordenados")

# ======================================================================
# CELDA 11
# ======================================================================
def sh(cmd, cwd=None):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=cwd, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print((r.stdout + r.stderr).strip()[-800:])
    return r

ES_WINDOWS = os.name == "nt"
os.environ["PUPPETEER_SKIP_DOWNLOAD"] = "true"
os.environ["PUPPETEER_SKIP_CHROMIUM_DOWNLOAD"] = "true"
t0 = time.time()

# --- Chrome ---
CANDIDATOS_CHROME = ["/usr/bin/google-chrome",
                     r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                     r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                     os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
                     "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
if CHROME_PATH is None:
    CHROME_PATH = next((p for p in CANDIDATOS_CHROME if os.path.exists(p)), CANDIDATOS_CHROME[0])
if not os.path.exists(CHROME_PATH):
    if EN_COLAB:
        print("🌐 Instalando Google Chrome...")
        sh("wget -q -O /tmp/chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb")
        if sh("dpkg -i /tmp/chrome.deb").returncode != 0:
            sh("apt-get update -qq && apt-get -f install -y -qq")
    else:
        raise RuntimeError("No se encontró Google Chrome. Instálalo o indica su ruta en CHROME_PATH.")

# --- Node.js, Lighthouse y Pa11y ---
NODE, NPM = shutil.which("node"), shutil.which("npm")
if not NODE or not NPM:
    raise RuntimeError("No se encontró Node.js (node/npm). Instálalo desde https://nodejs.org")
NPM_ROOT = sh(f'"{NPM}" root -g').stdout.strip()
LIGHTHOUSE_CLI = os.path.join(NPM_ROOT, "lighthouse", "cli", "index.js")
faltan = [p for p in ["lighthouse", "pa11y"] if not os.path.isdir(os.path.join(NPM_ROOT, p))]
if faltan:
    print(f"📦 npm install -g {' '.join(faltan)}")
    sh(f'"{NPM}" install -g --silent {" ".join(faltan)}')

# --- IBM Equal Access: carpeta propia con accessibility-checker y puppeteer ---
DIR_IBM = os.path.join(TEMP_DIR if EN_COLAB else os.path.join(RAIZ_ETAPA, ".herramientas"), "ibm")
os.makedirs(DIR_IBM, exist_ok=True)
if not os.path.exists(os.path.join(DIR_IBM, "node_modules", "accessibility-checker")):
    print("📦 npm install accessibility-checker puppeteer")
    sh(f'"{NPM}" init -y', cwd=DIR_IBM)
    sh(f'"{NPM}" install --silent accessibility-checker puppeteer', cwd=DIR_IBM)
with open(os.path.join(DIR_IBM, ".achecker.yml"), "w", encoding="utf-8") as f:
    f.write(f"""ruleArchive: latest
policies:
  - {IBM_POLITICA}
failLevels:
  - violation
  - potentialviolation
reportLevels:
  - violation
  - potentialviolation
  - recommendation
  - potentialrecommendation
  - manual
outputFormat:
  - disable
outputFolder: {os.path.join(DIR_IBM, 'resultados')}
cacheFolder: {os.path.join(DIR_IBM, 'cache')}
""")

VERSIONES = {
    "chrome": CHROME_PATH,
    "node": sh(f'"{NODE}" --version').stdout.strip(),
    "lighthouse": sh(f'"{NODE}" -p "require(String.raw`{os.path.join(NPM_ROOT, "lighthouse", "package.json")}`).version"').stdout.strip(),
    "pa11y": sh(f'"{NODE}" -p "require(String.raw`{os.path.join(NPM_ROOT, "pa11y", "package.json")}`).version"').stdout.strip(),
    "ibm_equal_access": sh(f'"{NODE}" -p "require(\'accessibility-checker/package.json\').version"', cwd=DIR_IBM).stdout.strip(),
    "ibm_politica": IBM_POLITICA,
}
print(f"⏱️ Entorno listo en {time.time() - t0:.0f} s | {VERSIONES}")

# ======================================================================
# CELDA 12
# ======================================================================
# ============================================================
# ETAPA 1: PRECHEQUEO HTTP + ESPAÑOL + SEÑALES DE COLOMBIA
# ============================================================
CCTLD_EXTRANJEROS = {"mx", "pe", "cl", "ar", "ec", "es", "br", "ve", "uy", "py", "bo", "pa", "cr", "gt", "do", "us", "uk"}
PATRONES_PARQUEO = ["domain is for sale", "this domain is for sale", "buy this domain", "dominio está en venta",
                    "este dominio esta en venta", "dominio en venta", "sedoparking", "parkingcrew", "hugedomains",
                    "godaddy.com/forsale", "dan.com/buy-domain", "domain parking"]
# Pantallas de protección anti-bots / captcha (Cloudflare, Imperva, Akamai, etc.)
PATRONES_BLOQUEO = ["just a moment", "attention required", "un momento", "checking your browser",
                    "verifying you are human", "verify you are human", "verificando que eres humano",
                    "cf-browser-verification", "challenge-platform", "cf-chl", "captcha", "access denied",
                    "acceso denegado", "request unsuccessful", "incapsula", "pardon our interruption",
                    "ddos protection", "are you a robot", "bot protection", "error 1020"]

def es_pagina_bloqueo(texto):
    t = (texto or "").lower()
    return next((p for p in PATRONES_BLOQUEO if p in t), None)

class FallaTemporal(Exception):
    pass   # error que puede desaparecer si se intenta más tarde

def es_temporal(motivo):
    return bool(re.search(r"timeout|timed out|time out|ETIMEDOUT|ECONNRESET|ECONNREFUSED|connection reset|"
                          r"HTTP 5\d\d|50[234]|temporarily|temporalmente|ReadTimeout|ConnectTimeout|"
                          r"RemoteDisconnected|ChunkedEncoding|net::ERR_TIMED_OUT", str(motivo or ""), re.I))

PALABRAS_ES = {"de", "la", "el", "y", "en", "los", "las", "del", "para", "con", "por", "una", "que", "nuestros",
               "inicio", "contacto", "servicios", "más", "quiénes", "somos", "aquí", "también"}
PALABRAS_EN = {"the", "and", "of", "to", "for", "with", "our", "your", "home", "about", "contact", "services",
               "more", "here", "this", "that", "from"}

def idioma_pagina(html):
    m = re.search(r"<html[^>]*\blang=[\"']?([a-zA-Z\-]+)", html, re.I)
    lang = m.group(1).lower() if m else None
    texto = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S | re.I).lower()
    palabras = re.findall(r"[a-záéíóúñ]+", texto)
    es = sum(1 for p in palabras if p in PALABRAS_ES)
    en = sum(1 for p in palabras if p in PALABRAS_EN)
    contenido_es = es >= 10 and es >= en
    return lang, contenido_es, es, en

def senales_colombia(html, url_final):
    h = html.lower()
    s = []
    if host_sin_www(url_final).endswith(".co"): s.append("dominio .co")
    if "colombia" in h: s.append("menciona Colombia")
    if re.search(r"\bnit\b", h): s.append("NIT")
    if re.search(r"\+\s?57|\(60\d\)|\b60[1-8]\s?\d{3}\s?\d{4}\b", h): s.append("teléfono colombiano")
    return s

def fallo(motivo, temporal=False, **extra):
    return {"ok": False, "motivo": motivo, "temporal": temporal, **extra}

def prechequeo(c):
    url = c["url"]; aviso = []
    try:
        try:
            r = SESION.get(url, timeout=TIMEOUT_PRECHEQUEO, allow_redirects=True)
        except requests.exceptions.SSLError:
            r = SESION.get(url, timeout=TIMEOUT_PRECHEQUEO, allow_redirects=True, verify=False)
            aviso.append("certificado SSL inválido")
    except (requests.exceptions.Timeout, requests.exceptions.ChunkedEncodingError) as e:
        return fallo(f"no responde a tiempo: {type(e).__name__}", temporal=True)
    except Exception as e:
        txt = str(e)
        if re.search(r"NameResolution|Name or service not known|nodename nor servname|getaddrinfo|No address", txt):
            return fallo("el dominio no existe (DNS)")
        return fallo(f"no responde: {type(e).__name__}", temporal=es_temporal(txt) or "reset" in txt.lower())
    final = r.url
    tld_final = host_sin_www(final).split(".")[-1]
    if r.status_code in (404, 410):
        return fallo(f"HTTP {r.status_code}", url_final=final)
    if r.status_code >= 500 and r.status_code != 503:
        return fallo(f"HTTP {r.status_code}", temporal=True, url_final=final)
    if r.status_code in (401, 403, 429, 503):
        aviso.append(f"HTTP {r.status_code} (posible protección anti-bots)")
    html = r.text[:400000] if "html" in r.headers.get("Content-Type", "html").lower() else ""
    if r.status_code < 400 and not html:
        return fallo("la respuesta no es HTML", url_final=final)
    if r.status_code < 400 and len(html.strip()) < 200:
        return fallo("página vacía", url_final=final)
    if any(p in html.lower() for p in PATRONES_PARQUEO):
        return fallo("dominio estacionado o en venta", url_final=final)
    if tld_final in CCTLD_EXTRANJEROS:
        return fallo(f"redirige a un sitio de otro país (.{tld_final})", url_final=final)
    bloqueo = es_pagina_bloqueo(html[:20000])
    if bloqueo:
        aviso.append(f"posible pantalla anti-bots ('{bloqueo}'); se confirmará con las herramientas")
    if dominio_base(final) != dominio_base(url):
        aviso.append(f"redirige a {host_sin_www(final)}")
    lang, contenido_es, n_es, n_en = idioma_pagina(html) if html else (None, True, 0, 0)
    if EXIGIR_ESPANOL and html and not bloqueo:
        lang_no_es = lang is not None and not lang.startswith("es")
        if lang_no_es and not contenido_es:
            return fallo(f"la página no está en español (lang={lang})", url_final=final)
        if lang is None and n_en > n_es and n_en >= 10:
            return fallo("la página no está en español (contenido en inglés)", url_final=final)
    senales = senales_colombia(html, final) if html else []
    if c["fuente"].startswith(("Lista elaborada", "Fedesoft", "Colombia Fintech", "Gremio", "Directorio")) and html \
            and not senales and not bloqueo:
        return fallo("sin señales de Colombia en el sitio", url_final=final)
    # Se audita la página a la que realmente llega el visitante (p. ej. globalseguros.com.co → globalseguroscolombia.com),
    # así las tres herramientas y la etapa de consistencia comparan la misma URL.
    url_auditada = final.split("#")[0] if r.status_code < 400 else url
    return {"ok": True, "http": r.status_code, "url_final": final, "url_auditada": url_auditada, "lang": lang,
            "senales_colombia": senales, "avisos": aviso}

# ======================================================================
# CELDA 13
# ======================================================================
# ============================================================
# VALIDACIÓN DE REPORTES (común a las tres herramientas)
# ============================================================
def ruta_reporte(herramienta, c, descartado=False):
    base = RUTA_DESCARTADOS if descartado else RUTA_VERSION
    return os.path.join(base, CARPETA_HERRAMIENTA[herramienta], c["sector"],
                        f"obtencion_{c['id']}_{herramienta}.json")

def resumir_pa11y(issues):
    if not isinstance(issues, list):
        raise ValueError("el reporte no es una lista de issues")
    tipos = [i.get("type") for i in issues]
    return {"total_issues": len(issues), "errores": tipos.count("error"), "warnings": tipos.count("warning"),
            "notices": tipos.count("notice"), "url_en_reporte": None,
            "sospechas": ["0 issues (página bloqueada o vacía)"] if not issues else []}

def resumir_lighthouse(d):
    if not isinstance(d, dict) or "audits" not in d or "categories" not in d:
        raise ValueError("estructura de Lighthouse inválida")
    acc = (d["categories"].get("accessibility") or {}).get("score")
    sos = []
    if d.get("runtimeError"): sos.append(f"runtimeError {d['runtimeError'].get('code')}")
    if acc is None: sos.append("sin puntaje de accesibilidad")
    return {"accessibility_score": None if acc is None else round(acc * 100, 2),
            "version": d.get("lighthouseVersion"), "fecha": d.get("fetchTime"),
            "url_en_reporte": d.get("requestedUrl"),
            "url_final": d.get("finalDisplayedUrl") or d.get("finalUrl"),
            "elementos_dom": (d["audits"].get("dom-size") or {}).get("numericValue"), "sospechas": sos}

def resumir_ibm(d):
    if not isinstance(d, dict) or "resultados" not in d:
        raise ValueError("estructura de IBM Equal Access inválida")
    conteos = d.get("conteos", {})
    sos = []
    if (d.get("elementos_dom") or 0) < 30: sos.append(f"página casi vacía ({d.get('elementos_dom')} elementos)")
    bloqueo = es_pagina_bloqueo(d.get("titulo"))
    if bloqueo: sos.append(f"pantalla anti-bots ('{bloqueo}')")
    return {"violaciones": conteos.get("violation", 0), "violaciones_potenciales": conteos.get("potentialviolation", 0),
            "recomendaciones": conteos.get("recommendation", 0), "revision_manual": conteos.get("manual", 0),
            "titulo": d.get("titulo"), "elementos_dom": d.get("elementos_dom"),
            "url_en_reporte": d.get("url_final"), "url_final": d.get("url_final"), "sospechas": sos}

RESUMIDORES = {"pa11y": resumir_pa11y, "lighthouse": resumir_lighthouse, "ibm": resumir_ibm}

def antiguedad_dias(ruta):
    return (time.time() - os.path.getmtime(ruta)) / 86400

def revisar_reporte(herramienta, c):
    ruta = ruta_reporte(herramienta, c)
    if not os.path.exists(ruta):
        return {"estado": "faltante"}
    if antiguedad_dias(ruta) > VENTANA_DIAS:
        return {"estado": "vencido", "error": f"reporte con más de {VENTANA_DIAS} días"}
    try:
        with open(ruta, encoding="utf-8") as f:
            res = RESUMIDORES[herramienta](json.load(f))
    except Exception as e:
        return {"estado": "invalido", "error": str(e)[:300]}
    u = res.get("url_en_reporte")
    if u and dominio_base(u) != dominio_base(c.get("url_auditada", c["url"])):
        res["sospechas"].append(f"el reporte corresponde a {host_sin_www(u)}")
    if herramienta == "pa11y":                      # el título lo entrega el script de Pa11y
        meta = (ESTADO.get(c["id"]) or {}).get("pa11y_pagina") or c.get("pa11y_pagina") or {}
        res.update(titulo=meta.get("titulo"), url_final=meta.get("url"))
        bloqueo = es_pagina_bloqueo(meta.get("titulo"))
        if bloqueo:
            res["sospechas"].append(f"pantalla anti-bots ('{bloqueo}')")
    return {"estado": "sospechoso" if res["sospechas"] else "ok", **res}

# ============================================================
# ETAPA 5: CONSISTENCIA ENTRE HERRAMIENTAS (¿auditaron la misma página?)
# ============================================================
def similitud_titulos(a, b):
    ta = set(re.findall(r"[a-záéíóúñ0-9]{3,}", (a or "").lower()))
    tb = set(re.findall(r"[a-záéíóúñ0-9]{3,}", (b or "").lower()))
    if not ta or not tb:
        return None
    return len(ta & tb) / len(ta | tb)

def consistencia(c):
    e = ESTADO.get(c["id"], {})
    p, l, w = e.get("pa11y", {}), e.get("lighthouse", {}), e.get("ibm", {})
    problemas = []
    urls = {h: u for h, u in [("pa11y", p.get("url_final")), ("lighthouse", l.get("url_final")),
                              ("ibm", w.get("url_final"))] if u}
    dominios = {h: dominio_base(u) for h, u in urls.items()}
    if len(set(dominios.values())) > 1:
        problemas.append(f"dominios finales distintos: {dominios}")
    sim = similitud_titulos(p.get("titulo"), w.get("titulo"))
    if sim is not None and sim < 0.2:
        problemas.append(f"títulos distintos (Pa11y: '{p.get('titulo')}' / IBM: '{w.get('titulo')}')")
    dl, dw = l.get("elementos_dom"), w.get("elementos_dom")
    if dl and dw and max(dl, dw) / max(1, min(dl, dw)) > TOLERANCIA_DOM:
        problemas.append(f"tamaño de DOM muy distinto (Lighthouse {int(dl)} / IBM {int(dw)})")
    return {"ok": not problemas, "motivo": "; ".join(problemas), "similitud_titulos": sim}

# ======================================================================
# CELDA 14
# ======================================================================
# ============================================================
# ETAPAS 2-4: PA11Y, LIGHTHOUSE E IBM EQUAL ACCESS
# ============================================================
PA11Y_CONFIG = os.path.join(TEMP_DIR, "pa11y_config.json")
guardar_json({"chromeLaunchConfig": {"executablePath": CHROME_PATH,
              "args": ["--headless=new", "--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage",
                       "--disable-gpu", "--window-size=1920,1080", "--disable-notifications", "--no-first-run",
                       "--no-default-browser-check"]},
              "timeout": 120000, "wait": 3000, "ignoreHTTPSErrors": True}, PA11Y_CONFIG)
SCRIPT_PA11Y = os.path.join(TEMP_DIR, "pa11y_auditar.js")
with open(SCRIPT_PA11Y, "w", encoding="utf-8") as f:
    f.write(r"""
// modo "normal": Pa11y navega la página (equivalente al CLI).
// modo "recuperacion": carga tolerante (domcontentloaded + espera) para sitios lentos.
// Ambos usan HTML_CodeSniffer con WCAG2AA y guardan título y URL final para la etapa de consistencia.
const fs = require('fs'); const {createRequire} = require('module');
const [url, output, meta, modo, pa11yPath, chromePath] = process.argv.slice(2);
const req = createRequire(pa11yPath + '/index.js'); const pa11y = req('pa11y'); const puppeteer = req('puppeteer');
(async () => { let browser = null;
  try {
    browser = await puppeteer.launch({headless: true, executablePath: chromePath, ignoreHTTPSErrors: true,
      args: ['--no-sandbox','--disable-setuid-sandbox','--disable-dev-shm-usage','--disable-gpu','--window-size=1920,1080']});
    const opciones = {browser, runner: 'htmlcs', standard: 'WCAG2AA', timeout: 120000, wait: 3000, ignoreHTTPSErrors: true};
    let res;
    if (modo === 'recuperacion') {
      const page = await browser.newPage(); await page.setViewport({width: 1920, height: 1080});
      try { await page.goto(url, {waitUntil: 'domcontentloaded', timeout: 60000}); } catch (e) {}
      await new Promise(r => setTimeout(r, 5000));
      res = await pa11y(url, {...opciones, page, ignoreUrl: true});
      res.pageUrl = page.url(); res.documentTitle = await page.title();
    } else {
      res = await pa11y(url, opciones);
    }
    fs.writeFileSync(output, JSON.stringify(res.issues || [], null, 2), 'utf8');
    fs.writeFileSync(meta, JSON.stringify({titulo: res.documentTitle || null, url: res.pageUrl || null}), 'utf8');
  } catch (e) { console.error(e.stack || e.message); process.exitCode = 1; }
  finally { if (browser) { try { await browser.close(); } catch (e) {} } } })();
""")

def auditar_pa11y(c, ruta, intento):
    modo = "normal" if intento == 1 else "recuperacion"
    tmp = os.path.join(TEMP_DIR, f"pa11y_{c['id']}.json")
    meta = os.path.join(TEMP_DIR, f"pa11y_{c['id']}.meta.json")
    p = subprocess.run([NODE, SCRIPT_PA11Y, c["url_auditada"], tmp, meta, modo, os.path.join(NPM_ROOT, "pa11y"),
                        CHROME_PATH], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=TIMEOUT_PA11Y if intento == 1 else 210)
    if p.returncode != 0 or not os.path.exists(tmp):
        raise RuntimeError(p.stderr.strip()[-400:] or "falló Pa11y")
    with open(tmp, encoding="utf-8") as f:
        guardar_json(json.load(f), ruta)
    with open(meta, encoding="utf-8") as f:
        c["pa11y_pagina"] = json.load(f)
    registrar(c, pa11y_pagina=c["pa11y_pagina"])
    for t in (tmp, meta):
        os.remove(t)
    c["pa11y_metodo"] = "pa11y_" + modo

def auditar_lighthouse(c, ruta, intento):
    tmp = os.path.join(TEMP_DIR, f"lighthouse_{c['id']}.json")
    try:
        p = subprocess.run([NODE, LIGHTHOUSE_CLI, c["url_auditada"], "--output=json", f"--output-path={tmp}",
                            f"--chrome-path={CHROME_PATH}",
                            "--chrome-flags=--headless=new --no-sandbox --disable-dev-shm-usage --disable-gpu",
                            "--quiet", "--disable-full-page-screenshot", f"--only-categories={CATEGORIAS_LIGHTHOUSE}"],
                           capture_output=True, text=True, timeout=TIMEOUT_LIGHTHOUSE)
        if p.returncode != 0 or not os.path.exists(tmp):
            raise RuntimeError((p.stderr or "error de Lighthouse").strip()[-400:])
        with open(tmp, encoding="utf-8") as f:
            guardar_json(json.load(f), ruta)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

class DetenerVerificacion(Exception):
    pass   # error de entorno que impide seguir (p. ej. IBM Equal Access no quedó instalado)

SCRIPT_IBM = os.path.join(DIR_IBM, "ibm_auditar.js")
with open(SCRIPT_IBM, "w", encoding="utf-8") as f:
    f.write(r"""
// Audita una URL con IBM Equal Access Accessibility Checker sobre el Chrome del sistema.
// Guarda: hallazgos (sin las reglas aprobadas), conteos por nivel, título, URL final y tamaño del DOM.
const fs = require('fs');
const aChecker = require('accessibility-checker');
const puppeteer = require('puppeteer');
const [url, output, chromePath, esperaMs] = process.argv.slice(2);
(async () => { let browser = null;
  try {
    browser = await puppeteer.launch({headless: true, executablePath: chromePath, ignoreHTTPSErrors: true,
      args: ['--no-sandbox','--disable-setuid-sandbox','--disable-dev-shm-usage','--disable-gpu','--window-size=1920,1080']});
    const page = await browser.newPage(); await page.setViewport({width: 1920, height: 1080});
    try { await page.goto(url, {waitUntil: 'networkidle2', timeout: 90000}); }
    catch (e) { await page.goto(url, {waitUntil: 'domcontentloaded', timeout: 60000}); }
    await new Promise(r => setTimeout(r, parseInt(esperaMs || '3000')));
    const res = await aChecker.getCompliance(page, 'sitio_' + Date.now());
    const rep = res.report || {};
    const resultados = (rep.results || []).filter(r => r.level !== 'pass');
    const conteos = {};
    for (const r of resultados) conteos[r.level] = (conteos[r.level] || 0) + 1;
    fs.writeFileSync(output, JSON.stringify({
      herramienta: 'IBM Equal Access Accessibility Checker', politicas: (rep.summary || {}).policies || null,
      version_reglas: rep.ruleset || null, url_final: page.url(), titulo: await page.title(),
      elementos_dom: await page.evaluate(() => document.getElementsByTagName('*').length),
      fecha: new Date().toISOString(), conteos, resultados}, null, 2), 'utf8');
    await aChecker.close();
  } catch (e) { console.error(e.stack || e.message); process.exitCode = 1; }
  finally { if (browser) { try { await browser.close(); } catch (e) {} } } })();
""")

def auditar_ibm(c, ruta, intento):
    if not os.path.exists(os.path.join(DIR_IBM, "node_modules", "accessibility-checker")):
        raise DetenerVerificacion("IBM Equal Access no está instalado")
    tmp = os.path.join(TEMP_DIR, f"ibm_{c['id']}.json")
    p = subprocess.run([NODE, SCRIPT_IBM, c["url_auditada"], tmp, CHROME_PATH, str(IBM_ESPERA_MS * intento)],
                       cwd=DIR_IBM, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    if p.returncode != 0 or not os.path.exists(tmp):
        raise RuntimeError(p.stderr.strip()[-400:] or "falló IBM Equal Access")
    with open(tmp, encoding="utf-8") as f:
        guardar_json(json.load(f), ruta)
    os.remove(tmp)

AUDITORES = {"pa11y": auditar_pa11y, "lighthouse": auditar_lighthouse, "ibm": auditar_ibm}

# ======================================================================
# CELDA 15
# ======================================================================
# ============================================================
# ESTADO PERSISTENTE (permite retomar si se corta la sesión)
# ============================================================
from concurrent.futures import ThreadPoolExecutor, as_completed
RUTA_ESTADO = os.path.join(RUTA_VERIFICACION, "estado_verificacion.json")
ESTADO = {}
if os.path.exists(RUTA_ESTADO) and not REVERIFICAR:
    with open(RUTA_ESTADO, encoding="utf-8") as f:
        ESTADO = json.load(f)
_lock_estado = threading.Lock()

def guardar_estado():
    with _lock_estado:
        guardar_json(ESTADO, RUTA_ESTADO)

def registrar(c, **datos):
    with _lock_estado:
        e = ESTADO.setdefault(c["id"], {"id": c["id"], "sector": c["sector"], "subsector": c["subsector"],
                                         "url": c["url"], "nombre": c["nombre"]})
        e.update(datos)

def mover_a_descartados(c):
    for h in HERRAMIENTAS:
        o = ruta_reporte(h, c)
        if os.path.exists(o):
            d = ruta_reporte(h, c, descartado=True)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            os.replace(o, d)

def descartar(c, etapa, motivo, temporal=False):
    """Falla temporal → el sitio vuelve al final de su fila. Falla definitiva → descartado."""
    previos = (ESTADO.get(c["id"]) or {}).get("reintentos_temporales", 0)
    if temporal and previos < MAX_REINTENTOS_TEMPORALES:
        registrar(c, decision="reintentar", reintentos_temporales=previos + 1, etapa_falla=etapa, motivo=motivo)
        return
    registrar(c, decision="descartado", etapa_descarte=etapa, motivo=motivo, tipo_falla="temporal" if temporal else "definitiva",
              fecha=time.strftime("%Y-%m-%d %H:%M"))
    mover_a_descartados(c)

def en_paralelo(funcion, items, workers, etiqueta):
    resultados = {}
    if not items:
        return resultados
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futuros = {ex.submit(funcion, it): it for it in items}
        for n, fut in enumerate(as_completed(futuros), 1):
            it = futuros[fut]
            try:
                resultados[it["id"]] = fut.result()
            except Exception as e:
                resultados[it["id"]] = e
            if n % 10 == 0 or n == len(items):
                print(f"   {etiqueta}: {n}/{len(items)}")
    return resultados

# ======================================================================
# CELDA 16
# ======================================================================
# ============================================================
# EJECUCIÓN DE UNA ETAPA DE HERRAMIENTA SOBRE UN LOTE
# ============================================================
def etapa_herramienta(h, lote):
    def tarea(c):
        rev = revisar_reporte(h, c)              # reutiliza el reporte si ya existe y es válido
        if rev["estado"] == "ok":
            return rev
        ultimo = None
        for intento in range(1, INTENTOS + 1):
            try:
                AUDITORES[h](c, ruta_reporte(h, c), intento)
                rev = revisar_reporte(h, c)
                if rev["estado"] == "ok" or (rev["estado"] == "sospechoso" and not DESCARTAR_SOSPECHOSOS):
                    return rev
                ultimo = "; ".join(rev.get("sospechas", [])) or rev.get("error") or rev["estado"]
            except DetenerVerificacion:
                raise
            except subprocess.TimeoutExpired:
                ultimo = "timeout"
            except Exception as e:
                ultimo = str(e)[-300:]
            time.sleep(2)
        return {"estado": "fallo", "motivo": ultimo}

    res = en_paralelo(tarea, lote, WORKERS[h], h)
    siguen, detenidos = [], []
    for c in lote:
        r = res.get(c["id"])
        if isinstance(r, DetenerVerificacion):
            detenidos.append(c)
            registrar(c, decision="pendiente", etapa_pendiente=h, motivo=str(r))
        elif isinstance(r, Exception) or r.get("estado") not in ("ok", "sospechoso"):
            motivo = str(r) if isinstance(r, Exception) else r.get("motivo")
            descartar(c, h, motivo, temporal=es_temporal(motivo))
        else:
            registrar(c, **{h: {k: v for k, v in r.items() if k != "estado"}})
            siguen.append(c)
    return siguen, detenidos

# ======================================================================
# CELDA 17
# ======================================================================
# ============================================================
# PLANIFICACIÓN POR OLEADAS + REEMPLAZO + REDISTRIBUCIÓN
# ============================================================
REDISTRIBUCIONES = []

def aceptados_en(clave):
    return sum(1 for e in ESTADO.values() if e.get("decision") == "aceptado" and (e["sector"], e["subsector"]) == clave)

def disponibles_en(clave):
    """Primero los que nunca se han probado (o quedaron pendientes); al final, los que tuvieron una falla temporal."""
    nuevos, reintentos = [], []
    for c in ESTRATOS[clave]["candidatos"]:
        d = (ESTADO.get(c["id"]) or {}).get("decision")
        if d in (None, "pendiente"):
            nuevos.append(c)
        elif d == "reintentar":
            reintentos.append(c)
    return nuevos + reintentos

def planificar():
    lote = []
    for clave, est in ESTRATOS.items():
        falta = est["sitios_web_obtenidos_tras_redistribuir"] - aceptados_en(clave)
        if falta > 0:
            lote += disponibles_en(clave)[:falta]
    return lote

def redistribuir():
    """Mueve los cupos de estratos agotados a otros estratos del mismo sector que aún tienen candidatos."""
    movido = False
    for clave, est in ESTRATOS.items():
        deficit = est["sitios_web_obtenidos_tras_redistribuir"] - aceptados_en(clave)
        if deficit <= 0 or disponibles_en(clave):
            continue
        def puede_recibir(k, con_tope=True):
            if not (k[0] == clave[0] and k != clave and disponibles_en(k)):
                return False
            return (not con_tope) or ESTRATOS[k]["sitios_web_obtenidos_tras_redistribuir"] < ESTRATOS[k]["sitios_web_obtenidos"] * MAX_FACTOR_REDISTRIBUCION
        # Primero se respeta el tope de 1,5×; si ningún subsector puede recibir, se ignora el tope:
        # la prioridad es que todos los sectores lleguen al mismo total.
        con_tope = any(puede_recibir(k) for k in ESTRATOS)
        receptores = sorted([k for k in ESTRATOS if puede_recibir(k, con_tope)],
                            key=lambda k: len(disponibles_en(k)) - (ESTRATOS[k]["sitios_web_obtenidos_tras_redistribuir"] - aceptados_en(k)),
                            reverse=True)
        for _ in range(deficit):
            if not receptores:
                break
            receptores = [k for k in receptores if puede_recibir(k, con_tope)]
            if not receptores and con_tope:
                con_tope = False
                receptores = [k for k in ESTRATOS if puede_recibir(k, False)]
            if not receptores:
                break
            k = receptores[0]
            est["sitios_web_obtenidos_tras_redistribuir"] -= 1
            ESTRATOS[k]["sitios_web_obtenidos_tras_redistribuir"] += 1
            REDISTRIBUCIONES.append({"sector": clave[0], "de": clave[1], "a": k[1]})
            movido = True
            receptores.sort(key=lambda k: len(disponibles_en(k)) - (ESTRATOS[k]["sitios_web_obtenidos_tras_redistribuir"] - aceptados_en(k)),
                            reverse=True)
    return movido

def verificar_lote(lote):
    for c in lote:
        registrar(c, decision="en_verificacion")
    # 1. Prechequeo
    res = en_paralelo(prechequeo, lote, WORKERS["prechequeo"], "prechequeo")
    vivos = []
    for c in lote:
        r = res[c["id"]]
        if isinstance(r, Exception) or not r.get("ok"):
            if isinstance(r, Exception):
                descartar(c, "prechequeo", str(r), temporal=es_temporal(r))
            else:
                descartar(c, "prechequeo", r["motivo"], temporal=r.get("temporal", False))
        else:
            c.update(url_auditada=r["url_auditada"])
            registrar(c, prechequeo=r, url_auditada=r["url_auditada"])
            vivos.append(c)
    guardar_estado()
    # 2-4. Herramientas en orden
    for h in HERRAMIENTAS:
        vivos, detenidos = etapa_herramienta(h, vivos)
        guardar_estado()
        if detenidos:
            return False
    # 5. Consistencia: las tres herramientas deben haber auditado la misma página
    for c in vivos:
        r = consistencia(c)
        registrar(c, consistencia=r)
        if not r["ok"]:
            descartar(c, "consistencia", r["motivo"])
        else:
            registrar(c, decision="aceptado", fecha=time.strftime("%Y-%m-%d %H:%M"), fecha_ts=time.time(),
                      pa11y_metodo=c.get("pa11y_metodo"))
    guardar_estado()
    return True

# --- Bucle principal ---
t_inicio, oleada = time.time(), 0
vencidos = 0
for e in ESTADO.values():                 # una sesión cortada a mitad de oleada se retoma
    if e.get("decision") == "en_verificacion":
        e["decision"] = "pendiente"
    # Ventana de tiempo: un sitio aprobado hace más de VENTANA_DIAS se vuelve a auditar
    if e.get("decision") == "aceptado" and time.time() - e.get("fecha_ts", time.time()) > VENTANA_DIAS * 86400:
        e["decision"] = "pendiente"; vencidos += 1
if vencidos:
    print(f"🕒 {vencidos} sitios aprobados hace más de {VENTANA_DIAS} días se volverán a auditar")
while True:
    lote = planificar()
    if not lote and redistribuir():
        lote = planificar()
    if not lote:
        break
    oleada += 1
    print(f"\n🌊 Oleada {oleada}: {len(lote)} candidatos | aceptados hasta ahora: "
          f"{sum(1 for e in ESTADO.values() if e.get('decision') == 'aceptado')} / {sum(SITIOS_WEB_OBTENIDOS.values())}")
    if not verificar_lote(lote):
        print("⛔ Verificación detenida: revisa la instalación de las herramientas (mensaje arriba).")
        break
print(f"\n⏱️ Tiempo total: {(time.time() - t_inicio) / 60:.1f} min")

# ======================================================================
# CELDA 18
# ======================================================================
filas = []
for e in ESTADO.values():
    c = CANDIDATO_POR_ID.get(e["id"], {})
    filas.append({**{k: c.get(k) for k in ["nombre", "url", "sector", "subsector", "fuente", "origen_confianza", "nota",
                                            "muestra_previa"]},
                  "id": e["id"], "decision": e.get("decision"), "etapa_descarte": e.get("etapa_descarte"),
                  "motivo": e.get("motivo"), "tipo_falla": e.get("tipo_falla"), "fecha": e.get("fecha"),
                  "url_auditada": e.get("url_auditada"),
                  "pa11y_metodo": e.get("pa11y_metodo"),
                  "lighthouse_accesibilidad": (e.get("lighthouse") or {}).get("accessibility_score"),
                  "ibm_violaciones": (e.get("ibm") or {}).get("violaciones"),
                  "senales_colombia": "; ".join((e.get("prechequeo") or {}).get("senales_colombia", []))})
df_ver = pd.DataFrame(filas)
muestra = df_ver[df_ver["decision"] == "aceptado"].sort_values(["sector", "subsector", "nombre"])
descartes = df_ver[df_ver["decision"] == "descartado"]

# Flujo de selección (para el diagrama de la metodología)
for etapa in ["prechequeo"] + HERRAMIENTAS + ["consistencia"]:
    flujo[f"6. Descartados en verificación: {etapa}"] = int((descartes["etapa_descarte"] == etapa).sum())
flujo["6b. De ellos, por fallas temporales que persistieron"] = int((descartes.get("tipo_falla", pd.Series(dtype=str)) == "temporal").sum()) if "tipo_falla" in descartes else 0
flujo["7. Pendientes (reintentos / sin terminar)"] = int(df_ver["decision"].isin(["pendiente", "en_verificacion", "reintentar"]).sum())
flujo["8. Candidatos verificados"] = len(df_ver)
flujo["9. MUESTRA FINAL"] = len(muestra)
pd.DataFrame(list(flujo.items()), columns=["paso", "sitios"]).to_csv(
    os.path.join(RUTA_VERIFICACION, "flujo_seleccion.csv"), index=False, encoding="utf-8-sig")

cobertura = (muestra.groupby(["sector", "subsector"]).size().rename("aprobados").to_frame()
             .join(pd.Series({k: v["sitios_web_obtenidos"] for k, v in ESTRATOS.items()}, name="sitios_web_obtenidos").rename_axis(["sector", "subsector"]), how="right")
             .join(pd.Series({k: v["sitios_web_obtenidos_tras_redistribuir"] for k, v in ESTRATOS.items()}, name="sitios_web_obtenidos_tras_redistribuir").rename_axis(["sector", "subsector"]))
             .fillna(0).astype(int))
display(cobertura)
# Regla: los 5 sectores deben quedar con exactamente el mismo número de sitios
por_sector = muestra.groupby("sector").size().reindex(list(MARCO["sectores"]), fill_value=0)
meta = sum(v for k, v in SITIOS_WEB_OBTENIDOS.items() if k[0] == por_sector.index[0])
faltan = (meta - por_sector).clip(lower=0)
MUESTRA_COMPLETA = bool((faltan == 0).all())
if MUESTRA_COMPLETA:
    print(f"✅ Muestra balanceada: {meta} sitios en cada sector")
else:
    print("❌ MUESTRA INCOMPLETA: todos los sectores deben tener el mismo número de sitios.")
    for s, n in faltan[faltan > 0].items():
        print(f"   {s}: faltan {n} sitios → agrega candidatos en config/candidatos/ y vuelve a ejecutar (retoma donde quedó)")
print(cobertura.groupby(level=0)[["sitios_web_obtenidos", "aprobados"]].sum())
for k, v in flujo.items():
    print(f"{k:<58} {v:>6}")
if len(descartes):
    print("\nMotivos de descarte más frecuentes:")
    print(descartes["motivo"].str.slice(0, 70).value_counts().head(15).to_string())

# Ventana de tiempo de las auditorías
if len(muestra):
    fechas = pd.to_datetime(muestra["fecha"], errors="coerce")
    dias = (fechas.max() - fechas.min()).days
    print(f"\n🗓️ Auditorías entre {fechas.min():%Y-%m-%d} y {fechas.max():%Y-%m-%d} ({dias} días)"
          + ("" if dias <= VENTANA_DIAS else f" ⚠️ supera la ventana de {VENTANA_DIAS} días"))

# Archivos de salida
muestra.to_csv(os.path.join(RUTA_VERIFICACION, "muestra_final.csv"), index=False, encoding="utf-8-sig")
descartes.to_csv(os.path.join(RUTA_VERIFICACION, "descartes.csv"), index=False, encoding="utf-8-sig")
muestra[muestra["origen_confianza"] == "media"].to_csv(os.path.join(RUTA_VERIFICACION, "revisar_origen.csv"),
                                                       index=False, encoding="utf-8-sig")
pd.DataFrame(REDISTRIBUCIONES).to_csv(os.path.join(RUTA_VERIFICACION, "redistribucion_cupos.csv"),
                                      index=False, encoding="utf-8-sig")
guardar_json({
    "descripcion": f"Muestra verificada ({VERSION_MUESTRA}). Mismo formato que config/sitios_web.json.",
    "version": VERSION_MUESTRA, "fecha_actualizacion": FECHA, "semilla": SEMILLA, "piloto": MODO_PILOTO, "ventana_dias": VENTANA_DIAS,
    "herramientas": VERSIONES, "criterio_origen_colombiano": MARCO["criterio_origen_colombiano"],
    "total_sitios": len(muestra), "muestra_completa": MUESTRA_COMPLETA,
    "sitios": [{"id": r.id, "url": r.url_auditada or r.url, "url_original": r.url, "nombre": r.nombre,
                "sector": r.sector, "subsector": r.subsector, "fuente": r.fuente,
                "origen_confianza": r.origen_confianza, "activo": True} for r in muestra.itertuples()],
}, os.path.join(RUTA_VERIFICACION, "muestra_final.json"))

# Catálogo legible
lineas = [f"# Catálogo de la muestra ({VERSION_MUESTRA})", "",
          f"Fecha: {FECHA} · Sitios: {len(muestra)} · Semilla: {SEMILLA}", "",
          f"**Criterio de origen:** {MARCO['criterio_origen_colombiano']}", ""]
for sector, g in muestra.groupby("sector", sort=False):
    lineas += [f"## {sector} ({len(g)} sitios)", ""]
    for sub, gg in g.groupby("subsector", sort=False):
        fuentes = "; ".join(sorted(gg["fuente"].unique()))
        lineas += [f"### {sub} ({len(gg)})", f"*Fuente:* {fuentes}", ""]
        lineas += [f"- {r.nombre} — {r.url_auditada or r.url}" for r in gg.itertuples()] + [""]
with open(os.path.join(RUTA_VERIFICACION, "catalogo_muestra.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lineas))
print(f"\n💾 Resultados en: {RUTA_VERIFICACION}")

# ======================================================================
# CELDA 19
# ======================================================================
from scipy.stats import spearmanr
RUTA_ESTABILIDAD = os.path.join(RUTA_VERIFICACION, "estabilidad")

def metricas(h, d):
    if h == "pa11y":
        return {"pa11y_total_issues": len(d)}
    if h == "lighthouse":
        s = (d["categories"].get("accessibility") or {}).get("score")
        return {"lighthouse_accesibilidad": None if s is None else s * 100}
    return {"ibm_violaciones": d.get("conteos", {}).get("violation", 0),
            "ibm_potenciales": d.get("conteos", {}).get("potentialviolation", 0)}

if not PRUEBA_ESTABILIDAD:
    print("Prueba de estabilidad desactivada (PRUEBA_ESTABILIDAD = False).")
elif not MUESTRA_COMPLETA and not MODO_PILOTO:
    print("La prueba de estabilidad se ejecuta cuando la muestra esté completa.")
else:
    n = max(3, int(round(len(muestra) * PORCENTAJE_ESTABILIDAD)))
    sub = muestra.sample(n=min(n, len(muestra)), random_state=SEMILLA)
    filas = []
    for r in sub.itertuples():
        c = dict(CANDIDATO_POR_ID[r.id]); c["url_auditada"] = r.url_auditada or r.url
        fila = {"id": r.id, "sector": r.sector}
        for h in HERRAMIENTAS:
            with open(ruta_reporte(h, c), encoding="utf-8") as f:
                fila.update({k + "_1": v for k, v in metricas(h, json.load(f)).items()})
            ruta2 = os.path.join(RUTA_ESTABILIDAD, CARPETA_HERRAMIENTA[h], f"obtencion_{r.id}_{h}.json")
            try:
                if not os.path.exists(ruta2):
                    AUDITORES[h](c, ruta2, 1)
                with open(ruta2, encoding="utf-8") as f:
                    fila.update({k + "_2": v for k, v in metricas(h, json.load(f)).items()})
            except DetenerVerificacion as e:
                print(f"⛔ {e}"); break
            except Exception as e:
                fila[f"{h}_error"] = str(e)[:200]
        filas.append(fila)
    est = pd.DataFrame(filas)
    est.to_csv(os.path.join(RUTA_VERIFICACION, "estabilidad_mediciones.csv"), index=False, encoding="utf-8-sig")
    resumen_est = []
    for m in ["pa11y_total_issues", "lighthouse_accesibilidad", "ibm_violaciones", "ibm_potenciales"]:
        if f"{m}_1" not in est or f"{m}_2" not in est:
            continue
        par = est[[f"{m}_1", f"{m}_2"]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(par) < 3:
            continue
        a, b2 = par.iloc[:, 0], par.iloc[:, 1]
        rel = (b2 - a).abs() / a.abs().clip(lower=1)
        rho = spearmanr(a, b2).correlation
        resumen_est.append({"metrica": m, "sitios": len(par), "spearman": round(rho, 3),
                            "dif_relativa_mediana": round(rel.median(), 3),
                            "pct_cambio_menor_10": round((rel < 0.10).mean() * 100, 1)})
    resumen_est = pd.DataFrame(resumen_est)
    resumen_est.to_csv(os.path.join(RUTA_VERIFICACION, "estabilidad_resumen.csv"), index=False, encoding="utf-8-sig")
    display(resumen_est)

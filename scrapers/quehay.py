"""Qué Hay (quehaylp.com) — agenda colaborativa de La Plata.

Se sumó el 16/12/2026 tras comparar con Planomato: de lo que Planomato tenía y
MoVeTe no, casi todo venía de Qué Hay (fiestas, bares, ferias, Navidad y Año
Nuevo, lugares chicos).

El sitio es una SPA: el cuerpo de la página no trae nada sin JavaScript, pero
cada /evento/<slug> publica un schema.org/Event en el HTML del servidor. Se
listan por /sitemap.xml (robots.txt permite /evento/ y prohíbe /api/, que no
se usa). El slug termina en la fecha (…-2026-12-19), así que se filtra por
fecha ANTES de pedir la página y no se golpean las ~400 fichas.

Ojo con la hora: startDate viene en UTC ('2026-12-16T13:00:00.000Z' son las
10:00 de La Plata). core.sitemap._fechas_iso ignora la zona, por eso acá se
convierte a hora argentina antes de armar el evento.

Cine afuera: las funciones de los Cinema (Rocha, San Martín, City...) las
cubre movete-cine.
"""
import json
import os
import re
from datetime import date, datetime, timedelta, timezone

from core.normalizar import detectar_categoria, es_titulo_de_feria, es_futuro, es_la_plata, evento
from core.sitemap import (_objetos_jsonld, _es_evento, datos_extra,
                          evento_jsonld, recorrer, urls_de_sitemap)

BASE = "https://www.quehaylp.com/"
ART = timezone(timedelta(hours=-3))
DIAS_ADELANTE = 90
RE_FECHA_SLUG = re.compile(r"(\d{4}-\d{2}-\d{2})(?:-\d+)?/?$")
RE_SALA_CINE = re.compile(r"^\s*cine(ma)?\b", re.I)


def _url_vigente(url: str, hoy: date | None = None) -> bool:
    """Evento con fecha en el slug dentro de [hoy-1, hoy+90]. Sin fecha: pasa."""
    if "/evento/" not in url:
        return False
    m = RE_FECHA_SLUG.search(url)
    if not m:
        return True
    hoy = hoy or date.today()
    try:
        f = date.fromisoformat(m.group(1))
    except ValueError:
        return True
    return hoy - timedelta(days=1) <= f <= hoy + timedelta(days=DIAS_ADELANTE)


def hora_local(valor: str) -> str:
    """'2026-12-16T13:00:00.000Z' -> '2026-12-16 10:00:00' (hora de La Plata).

    Si no trae zona se toma tal cual. Si trae solo fecha, 21:00 como el resto
    de las fuentes. '' si no se entiende.
    """
    if not isinstance(valor, str) or len(valor) < 10:
        return ""
    v = valor.strip()
    if len(v) == 10:
        return f"{v} 21:00:00" if re.match(r"\d{4}-\d{2}-\d{2}$", v) else ""
    v = re.sub(r"\.\d+", "", v).replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(v)
    except ValueError:
        return ""
    if dt.tzinfo:
        dt = dt.astimezone(ART)
    return dt.strftime("%Y-%m-%d %H:%M:00")


def _fechas_crudas(html_pagina: str) -> list:
    for obj in _objetos_jsonld(html_pagina):
        if _es_evento(obj):
            sd = obj.get("startDate")
            return sd if isinstance(sd, list) else [sd]
    return []


def parsear(html_pagina: str, url: str = "") -> list:
    datos = evento_jsonld(html_pagina)
    if not datos:
        return []
    sala = datos["lugar"] or ""
    if RE_SALA_CINE.search(sala):
        return []
    contexto = f"{sala} {datos['direccion']}"
    if not es_la_plata(contexto):
        return []

    categoria = detectar_categoria(datos["titulo"], default="")
    if not categoria and es_titulo_de_feria(datos["titulo"]):
        categoria = "ferias"
    if not categoria:
        categoria = detectar_categoria(
            f"{datos['titulo']} {datos['descripcion']}", default="otros")
    if categoria == "cine":
        return []

    eventos, vistas = [], set()
    for crudo in _fechas_crudas(html_pagina):
        fecha = hora_local(crudo)
        if not fecha or fecha in vistas or not es_futuro(fecha):
            continue
        vistas.add(fecha)
        eventos.append(evento(
            datos["titulo"], fecha, sala or "La Plata",
            categoria=categoria, direccion=datos["direccion"],
            url=datos["url"] or url, fuente="quehay",
            imagen=datos["imagen"], extra=datos_extra(datos)))
    return eventos


def sin_hora_de_hoy(hoy: date | None = None) -> list:
    """Fichas de hoy a las 00:00 (= sin hora anunciada) de la corrida anterior.

    Apenas empieza el día, Qué Hay las da por pasadas y las saca del sitemap,
    aunque el show sea a la noche. El 02/01/2027 se cayeron así seis de ese día.
    Se vuelve a pedir su página: si la dieron de baja, no entran.
    """
    carpeta = os.environ.get("MOVETE_CACHE_DIR", "")
    if not carpeta:
        return []
    try:
        with open(os.path.join(carpeta, "quehay.json"), encoding="utf-8") as f:
            previos = json.load(f)
    except (OSError, ValueError):
        return []
    inicio = f"{(hoy or date.today()).isoformat()} 00:00"
    return [ev["url"] for ev in previos
            if str(ev.get("fecha") or "").startswith(inicio)
            and str(ev.get("url") or "").startswith(BASE + "evento/")]


def scrape() -> list:
    urls = urls_de_sitemap(BASE, filtro=_url_vigente, limite=400,
                           etiqueta="quehay")
    if not urls:
        print("  quehay: el sitemap no respondio")
        return []
    faltan = [u for u in dict.fromkeys(sin_hora_de_hoy()) if u not in urls]
    if faltan:
        print(f"  quehay: {len(faltan)} de hoy sin hora que ya no estan en el sitemap")
        urls = urls + faltan
    eventos = recorrer(urls, parsear, etiqueta="quehay", pausa=0.4)
    print(f"  quehay: {len(eventos)} eventos en La Plata")
    return eventos

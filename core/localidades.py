"""Localidad verdadera de los eventos que una fuente carga como "La Plata".

Qué Hay le pone "La Plata" a todo: entraron así salas de Berisso, de Ensenada
y hasta una de la Ciudad de Buenos Aires (Nempla, 31/12/2026).
"""
from __future__ import annotations

import re
from pathlib import Path

from core.correcciones import RUTA, _norm, leer_lugares

RUTA_LOCALIDADES = RUTA.parent / "correcciones_localidades.txt"

_RE_CIUDAD = re.compile(r"(?:(?:^|,)\s*(?:La Plata|Berisso|Ensenada|Punta Lara))+\s*$", re.I)
_RE_CRUCE = re.compile(r"\b(\d{1,3})\s*(?:entre|e/|y|esquina|esq\.?)\s*(\d{1,3})\b")
_RE_DE_LA_PLATA = re.compile(
    r"\b(?:calle|av|avda|avenida|diag|diagonal|blvd|boulevard|bv|camino|plaza|parque|paseo|"
    r"colonia|casco|ruta|autopista)\b|\d+\s*(?:y|e/|entre|esq|n)")


def leer_localidades(ruta: Path = RUTA_LOCALIDADES) -> list[tuple[str, str]]:
    """[(sala, localidad o 'excluir')], mismo formato que los lugares."""
    return leer_lugares(ruta)


def _es_cruce_de_berisso(direccion: str) -> bool:
    """Calle 1 a 31 con 143 a 180: en La Plata son paralelas y no se cruzan."""
    m = _RE_CRUCE.search(direccion)
    if not m:
        return False
    a, b = sorted(int(x) for x in m.groups())
    return 1 <= a <= 31 and 143 <= b <= 180


def _detectar(ev: dict) -> str:
    direccion = _norm(ev.get('direccion', ''))
    if 'ensenada' in direccion or 'berisso' in direccion:
        return ''
    if 'punta lara' in f"{_norm(ev.get('lugar', ''))} {direccion}":
        return 'Punta Lara, Ensenada'
    return 'Berisso' if _es_cruce_de_berisso(direccion) else ''


def aplicar_localidades(eventos: list[dict], reglas=None) -> tuple[list[dict], list[dict]]:
    """Devuelve (eventos, corregidos). Una regla escrita gana sobre lo detectado."""
    if reglas is None:
        reglas = leer_localidades()
    salida, corregidos = [], []
    for ev in eventos:
        sala = f" {_norm(ev.get('lugar', ''))} "
        regla = next((l for t, l in reglas if f" {t} " in sala), '')
        localidad = regla or _detectar(ev)
        if not localidad:
            salida.append(ev)
            continue
        antes = ev.get('direccion') or ''
        caso = {'titulo': ev.get('titulo', ''), 'lugar': ev.get('lugar', ''), 'antes': antes}
        if _norm(localidad) == 'excluir':
            corregidos.append({**caso, 'ahora': 'excluir'})
            continue
        calle = _RE_CIUDAD.sub('', antes).strip(' ,') or ev.get('lugar', '')
        ahora = f"{calle}, {localidad}"
        if ahora != antes:
            corregidos.append({**caso, 'ahora': ahora})
        salida.append({**ev, 'direccion': ahora})
    return salida, corregidos


def direcciones_dudosas(eventos: list[dict]) -> list[dict]:
    """Direcciones "La Plata" sin calle numerada ("Guevara 402, La Plata"): en
    La Plata las calles llevan número, así que pueden ser de otra ciudad."""
    vistas, dudosas = set(), []
    for ev in eventos:
        direccion = _norm(ev.get('direccion', ''))
        calle = re.sub(r"(?:(?:^|,)\s*la plata)+$", "", direccion).strip(' ,')
        if 'berisso' in calle or 'ensenada' in calle:
            continue
        if (calle and calle != direccion and not _RE_DE_LA_PLATA.search(calle)
                and (ev.get('lugar'), direccion) not in vistas):
            vistas.add((ev.get('lugar'), direccion))
            dudosas.append({k: ev.get(k, '') for k in ('titulo', 'lugar', 'direccion', 'fuente', 'url')})
    return dudosas

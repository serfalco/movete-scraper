"""Correcciones manuales de rubro y casos dudosos para revisar.

Las correcciones viven en data/correcciones_categorias.txt y se aplican a
todas las fuentes en cada corrida: lo que se corrige una vez no vuelve a
aparecer mal en la importación siguiente.
"""
from __future__ import annotations

from pathlib import Path

from core.normalizar import _sin_acentos, detectar_categoria

RUTA = Path(__file__).resolve().parent.parent / "data" / "correcciones_categorias.txt"

RUBROS = {'stand-up', 'impro', 'taller', 'infantil', 'danza', 'a-plasticas', 'cine',
          'musica', 'humor', 'teatro', 'charlas', 'ferias', 'otros', 'excluir'}


def _norm(texto: str) -> str:
    return ' '.join(_sin_acentos((texto or '').lower()).split())


def leer_correcciones(ruta: Path = RUTA) -> list[tuple[str, bool, str]]:
    """[(termino, incluye_sala, rubro)]. Las líneas mal escritas se avisan y se saltean."""
    reglas = []
    try:
        lineas = ruta.read_text(encoding='utf-8').splitlines()
    except OSError:
        return reglas
    for n, linea in enumerate(lineas, 1):
        linea = linea.strip()
        if not linea or linea.startswith('#'):
            continue
        termino, sep, rubro = linea.rpartition('|')
        rubro = _norm(rubro)
        con_sala = termino.strip().startswith('@')
        termino = _norm(termino.strip().lstrip('@'))
        if not sep or not termino or rubro not in RUBROS:
            print(f" [AVISO] {ruta.name}:{n} no se entiende: {linea!r}")
            continue
        reglas.append((termino, con_sala, rubro))
    return reglas


def aplicar_correcciones(eventos: list[dict], reglas=None) -> tuple[list[dict], list[dict]]:
    """Devuelve (eventos, aplicadas). Gana la primera regla que coincide."""
    if reglas is None:
        reglas = leer_correcciones()
    if not reglas:
        return eventos, []
    salida, aplicadas = [], []
    for ev in eventos:
        titulo = _norm(ev.get('titulo', ''))
        con_sala = f"{titulo} {_norm(ev.get('lugar', ''))}"
        regla = next((r for r in reglas if r[0] in (con_sala if r[1] else titulo)), None)
        if not regla:
            salida.append(ev)
            continue
        aplicadas.append({'titulo': ev.get('titulo', ''), 'lugar': ev.get('lugar', ''),
                          'antes': ev.get('categoria', ''), 'ahora': regla[2]})
        if regla[2] == 'excluir':
            continue
        salida.append({**ev, 'categoria': regla[2]})
    return salida, aplicadas


def categorias_dudosas(eventos: list[dict]) -> list[dict]:
    """Eventos cuyo título apunta a otro rubro que el asignado, más los que
    quedaron en 'otros'. No se cambia nada: es la lista para mirar."""
    casos, vistos = [], set()
    for ev in eventos:
        clave = (ev.get('titulo', ''), ev.get('lugar', ''))
        if clave in vistos:
            continue
        actual = ev.get('categoria') or 'otros'
        por_titulo = detectar_categoria(ev.get('titulo', ''), default='')
        if actual == 'otros' or (por_titulo and por_titulo != actual):
            vistos.add(clave)
            casos.append({'titulo': clave[0], 'lugar': clave[1], 'fuente': ev.get('fuente', ''),
                          'rubro': actual, 'el_titulo_sugiere': por_titulo or ''})
    return casos


RUTA_LUGARES = RUTA.parent / "correcciones_lugares.txt"
LUGARES_GENERICOS = {'', 'la plata'}


def leer_lugares(ruta: Path = RUTA_LUGARES) -> list[tuple[str, str]]:
    """[(termino, lugar)] de data/correcciones_lugares.txt."""
    reglas = []
    try:
        lineas = ruta.read_text(encoding='utf-8').splitlines()
    except OSError:
        return reglas
    for n, linea in enumerate(lineas, 1):
        linea = linea.strip()
        if not linea or linea.startswith('#'):
            continue
        termino, sep, lugar = linea.rpartition('|')
        termino, lugar = _norm(termino), lugar.strip()
        if not sep or not termino or not lugar:
            print(f" [AVISO] {ruta.name}:{n} no se entiende: {linea!r}")
            continue
        reglas.append((termino, lugar))
    return reglas


def aplicar_lugares(eventos: list[dict], reglas=None) -> list[dict]:
    """Pone la sala a los eventos que llegan sin sala ("La Plata") si su
    título coincide con una regla. Los que ya traen sala no se tocan."""
    if reglas is None:
        reglas = leer_lugares()
    if not reglas:
        return eventos
    salida = []
    for ev in eventos:
        if _norm(ev.get('lugar', '')) in LUGARES_GENERICOS:
            titulo = _norm(ev.get('titulo', ''))
            lugar = next((l for t, l in reglas if t in titulo), None)
            if lugar:
                ev = {**ev, 'lugar': lugar}
        salida.append(ev)
    return salida

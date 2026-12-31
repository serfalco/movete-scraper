"""Correcciones manuales de rubro y casos dudosos para revisar.

Las correcciones viven en data/correcciones_categorias.txt y se aplican a
todas las fuentes en cada corrida: lo que se corrige una vez no vuelve a
aparecer mal en la importación siguiente.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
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


# Decisión editorial (31/12/2026): el tarot no se lista. Una obra, una banda o
# una charla que solo usa la palabra se queda.
_RE_TAROT = re.compile(r'\btarot')
_RUBROS_ESCENA = {'teatro', 'musica', 'humor', 'stand-up', 'impro', 'danza', 'infantil', 'cine'}


def sacar_tarot(eventos: list[dict]) -> list[dict]:
    """Saca los encuentros, talleres y consultas de tarot.

    Con la palabra en el título, cualquier rubro que no sea de escena. Solo en
    la descripción, nada más que "otros" y "taller": una feria o una charla
    puede nombrarlo al pasar.
    """
    salida = []
    for ev in eventos:
        rubro = ev.get('categoria') or 'otros'
        en_titulo = _RE_TAROT.search(_norm(ev.get('titulo', '')))
        en_texto = _RE_TAROT.search(_norm(ev.get('sinopsis') or ''))
        if (en_titulo and rubro not in _RUBROS_ESCENA) or (en_texto and rubro in ('otros', 'taller')):
            print(f" [TAROT] fuera: {ev.get('titulo')} ({ev.get('lugar')})")
            continue
        salida.append(ev)
    return salida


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


# Ferias de puestos (emprendedores, ropa, artesanías, regalos): Tres decidió el
# 26/12/2026 que MoVeTe no las lista más. Se quedan las que tienen algo para ir
# a ver: shows, música en vivo, Carnaval, feria del libro. Rige desde la edición
# del 31/12/2026, para no sacar lo que ya estaba publicado.
FERIAS_DESDE = '2026-12-31'
# "Navidad en Feria 71" es algo que pasa en una feria, y en "Yacu Yacta, Daro
# Valz, feria y más" lo principal es lo que va antes: esas quedan.
_RE_FERIA = re.compile(r'^[^,+]*(?<!\ben )(?<!\ben la )\b(?:retro)?ferias?\b(?!.*\blibros?\b)')
# "Música" a secas no alcanza: casi todas las ferias de puestos ponen música.
_RE_CULTURAL = re.compile(
    r'\bshows?\b|\ben vivo\b|\brecital|\bconcierto|\bbandas?\b|\borquesta|\bcoros?\b'
    r'|\bfol[ck]lor|\bpena\b|\bmilonga|\btocan?\b|\bdanzas?\b|\bballet\b|\bcirco\b|\btiteres\b'
    r'|\bobras? de teatro\b|\bstand[ -]?up\b|\bartistas invitad|\bpesebre viviente\b'
    r'|\bcarnaval|\bcorsos?\b|\bmurgas?\b|\bcomparsas?\b')
# Lo que la fuente ya da como función no se toca (una obra puede llamarse "La
# feria"), ni lo que se carga a mano en la planilla.
_RUBROS_FUNCION = {'teatro', 'danza', 'stand-up', 'impro', 'humor', 'cine', 'infantil'}
_FUENTES_AGENDA = {'genda', 'quehay', 'eventbrite', 'comunidad'}


def es_feria_de_puestos(ev: dict) -> bool:
    titulo = _norm(ev.get('titulo', ''))
    if (ev.get('fuente') not in _FUENTES_AGENDA or ev.get('categoria') in _RUBROS_FUNCION
            or not _RE_FERIA.search(titulo)):
        return False
    return not _RE_CULTURAL.search(f"{titulo} {_norm(ev.get('sinopsis') or '')}")


RUTA_FIESTAS = RUTA.parent / "fiestas_populares.txt"
# Criterio de Tres (27/12/2026): además de las ferias de puestos, tampoco van
# las bicicleteadas ni las fiestas, cenas y brindis que no tienen adentro algo
# cultural (banda, show). Rige después de la ventana que ya estaba publicada:
# lo cargado vence solo.
SIN_SHOW_DESDE = '2027-01-03'
_RE_SALIDA_SIN_SHOW = re.compile(
    r'\bferias?\b|\bfiestas?\b|\bparty\b|\bcenas?\b|\bcatas?\b|\bdegustacion|\bpaseo de emprendedores\b')
# Palabras que solo cuentan si ya es rubro ferias: "Ribelatto: Último brindis"
# es una banda que cierra el año.
_RE_FESTEJO = re.compile(
    r'\bbrindis\b|\bano nuevo\b|\bnavidad\b|\bnavidenas?\b|\bfin de ano\b|\baniversario\b'
    r'|\bcumple|\bjuntada\b|\bcopas\b|\bcaravana\b|\bmoteada\b')
_RE_BICI = re.compile(r'\bbici|\bpedale|\bciclis|\bcicloturismo\b|\brodada\b|\bbmx\b|\bbest trick\b'
                      r'|\bcarrera (?:nocturna|\d+ ?k)\b|\bmaraton\b|\brunning\b')
_RE_DJ = re.compile(r'\bdjs?\b|\bline ?up\b|\bdress code\b')
# "DJs en vivo" no es un show, y "Show en X. Entradas por Alpogo" lo escribe la
# fuente para todo lo que se vende ahí.
_RE_RELLENO = re.compile(r'\b(?:djs?|sets?)(?: sets?)? en vivo\b|\bshow en [^.]*\. entradas por \w+')
_RE_ARTISTA = re.compile(r'\btributo\b|\bhomenaje a\b|\bfestival\b|\bmusicos\b|\bsinfonia\b|\bcantantes?\b|\bguitarreada\b')


def leer_fiestas(ruta: Path = RUTA_FIESTAS) -> list[str]:
    try:
        lineas = ruta.read_text(encoding='utf-8').splitlines()
    except OSError:
        return []
    return [_norm(l) for l in lineas if l.strip() and not l.strip().startswith('#')]


def es_salida_sin_show(ev: dict) -> bool:
    """Bicicleteada, fiesta, cena o brindis sin nada cultural anunciado. Ante la
    duda (el título no dice qué es) se queda."""
    if ev.get('fuente') not in _FUENTES_AGENDA:
        return False
    titulo, rubro = _norm(ev.get('titulo', '')), ev.get('categoria') or 'otros'
    texto = f"{titulo} {_norm(ev.get('sinopsis') or '')}"
    if rubro in ('ferias', 'otros'):
        candidata = (_RE_SALIDA_SIN_SHOW.search(titulo)
                     or (rubro == 'ferias' and _RE_FESTEJO.search(titulo))
                     or _RE_BICI.search(texto) or _RE_DJ.search(texto))
    elif rubro == 'musica':  # los bailes con DJ salen como música
        candidata = re.search(r'\bfiestas?\b|\bparty\b', titulo) and _RE_DJ.search(texto)
    else:
        return False
    limpio = _RE_RELLENO.sub(' ', texto)
    return bool(candidata) and not (_RE_CULTURAL.search(limpio) or _RE_ARTISTA.search(limpio))


# Bandas que llegan sin rubro: el título es solo el nombre. Se reconocen por lo
# que cuenta la descripción o por la sala. Importa porque "otros" va en segundo
# plano en la web y ahí casi no se ven.
_RE_BANDA = re.compile(
    r'\bbandas?\b|\ben vivo\b|\brecital|\bconcierto|\btributo\b|\bcancion(?:es|ero)\b|\bacustic'
    r'|\bguitarras?\b|\bpiano\b|\bpresentacion de disco\b|\bdisco nuevo\b|\bshow de\b|\bhomenaje a\b|\bsolista\b'
    r'|\b(?:reggae|metal|punk|grunge|rock|blues|funk|soul|samba|folk)\b')
_SALAS_DE_MUSICA = re.compile(
    r'\b(pura vida|ciudad de gatos|casa unclan|blondie|la maga|puerta b|comunidad ferroviaria'
    r'|garage 46|desafinado|sala aurea|la macacha|esquina america|salas volta)\b')
_RE_NO_ES_MUSICA = re.compile(
    r'\btaller|\bclases?\b|\bkaraoke\b|\bnavegacion\b|\bvisita\b|\bcaminata\b|\brecorrid|\bproyeccion'
    r'|\bperformatic|\bmuestra\b|\bbienal\b|\bbano sonoro\b|\bsanacion\b|\bk ?-?pop\b|\bpapa noel\b')


def rescatar_musica(eventos: list[dict]) -> list[dict]:
    """Pasa a 'musica' lo que es claramente un show de música: lo que llegó sin
    rubro, y lo que cayó en ferias por "aniversario" o "despedida de año"."""
    salida, siempre = [], leer_fiestas()
    for ev in eventos:
        rubro = ev.get('categoria') or 'otros'
        popular = any(f in _norm(ev.get('titulo', '')) for f in siempre)
        if not popular and ev.get('fuente') in _FUENTES_AGENDA and (rubro == 'otros' or (
                rubro == 'ferias' and not _RE_SALIDA_SIN_SHOW.search(_norm(ev.get('titulo', ''))))):
            texto = f"{_norm(ev.get('titulo', ''))} {_norm(ev.get('sinopsis') or '')}"
            limpio = _RE_RELLENO.sub(' ', texto)
            if not (_RE_NO_ES_MUSICA.search(texto) or _RE_BICI.search(texto)) and (
                    _RE_BANDA.search(limpio)
                    or (_SALAS_DE_MUSICA.search(_norm(ev.get('lugar', ''))) and not _RE_DJ.search(texto))):
                ev = {**ev, 'categoria': 'musica'}
        salida.append(ev)
    return salida


def sacar_ferias(eventos: list[dict]) -> tuple[list[dict], list[dict]]:
    """Devuelve (eventos, ferias descartadas). Las descartadas quedan en
    _revisar.json: Genda no trae descripción y ahí solo se juzga el título."""
    quedan, afuera = [], []
    siempre = leer_fiestas()
    for ev in eventos:
        dia = str(ev.get('fecha') or '')[:10]
        titulo = _norm(ev.get('titulo', ''))
        if any(f in titulo for f in siempre):
            quedan.append(ev)
        elif ((dia >= FERIAS_DESDE and es_feria_de_puestos(ev))
              or (dia >= SIN_SHOW_DESDE and es_salida_sin_show(ev))):
            afuera.append({k: ev.get(k, '') for k in ('titulo', 'lugar', 'fecha', 'fuente', 'url')})
        else:
            quedan.append(ev)
    return quedan, afuera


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


RUTA_FECHAS = RUTA.parent / "correcciones_fechas.txt"
# Fiestas de Nochebuena y Fin de Año que la fuente carga con el día del afiche
# ("jueves 24/12, desde la 1 AM") pero que son después del brindis: en el
# calendario ya es 25/12 o 1/1.
_RE_NAVIDAD = re.compile(r'navid|crismas|christmas|xmas|nochebuena|post ?brindis|despues del brindis')
_RE_ANIO_NUEVO = re.compile(r'ano nuevo|new year|fin de ano|post ?brindis|despues del brindis')


def _leer_fecha_correcta(texto: str) -> tuple[datetime, bool]:
    """(fecha, tiene_hora). Solo el día = la hora no está anunciada."""
    if len(texto) == 10:
        return datetime.strptime(texto, '%Y-%m-%d'), False
    return datetime.strptime(texto, '%Y-%m-%d %H:%M'), True


def leer_fechas(ruta: Path = RUTA_FECHAS) -> list[tuple[str, str, str]]:
    """[(termino, fecha_publicada, fecha_correcta)] de data/correcciones_fechas.txt."""
    reglas = []
    try:
        lineas = ruta.read_text(encoding='utf-8').splitlines()
    except OSError:
        return reglas
    for n, linea in enumerate(lineas, 1):
        linea = linea.strip()
        if not linea or linea.startswith('#'):
            continue
        partes = [p.strip() for p in linea.split('|')]
        try:
            termino, antes, ahora = partes
            datetime.strptime(antes, '%Y-%m-%d %H:%M')
            _leer_fecha_correcta(ahora)
            if not _norm(termino):
                raise ValueError
        except ValueError:
            print(f" [AVISO] {ruta.name}:{n} no se entiende: {linea!r}")
            continue
        reglas.append((_norm(termino), antes, ahora))
    return reglas


def _es_post_brindis(ev: dict, f: datetime) -> bool:
    if f.hour >= 6 or (f.month, f.day) not in {(12, 24), (12, 31)}:
        return False
    texto = _norm(f"{ev.get('titulo', '')} {ev.get('sinopsis') or ''}")
    patron = _RE_NAVIDAD if f.day == 24 else _RE_ANIO_NUEVO
    return bool(patron.search(texto))


def aplicar_fechas(eventos: list[dict], reglas=None) -> list[dict]:
    """Corrige el día de las funciones que la fuente publica corridas: las de
    data/correcciones_fechas.txt y las fiestas de después del brindis. Va
    antes de descartar lo pasado y de juntar repetidos."""
    if reglas is None:
        reglas = leer_fechas()
    salida = []
    for ev in eventos:
        crudo = str(ev.get('fecha') or '') if isinstance(ev, dict) else ''
        try:
            f = datetime.strptime(crudo[:19], '%Y-%m-%d %H:%M:%S')
        except ValueError:
            salida.append(ev)
            continue
        titulo = _norm(ev.get('titulo', ''))
        nueva, con_hora = next((_leer_fecha_correcta(ahora) for t, antes, ahora in reglas
                      if t in titulo and crudo[:16] == antes), (None, True))
        if nueva is None and _es_post_brindis(ev, f):
            nueva = f + timedelta(days=1)
        if nueva:
            fecha = nueva.strftime('%Y-%m-%d %H:%M:%S' if con_hora else '%Y-%m-%d')
            print(f" [FECHA] {ev.get('titulo')}: {crudo[:16]} -> {fecha}")
            ev = {**ev, 'fecha': fecha}
        salida.append(ev)
    return salida


RUTA_PRECIOS = RUTA.parent / "correcciones_precios.txt"


def leer_precios(ruta: Path = RUTA_PRECIOS) -> list[tuple[str, int]]:
    """[(termino, precio)] de data/correcciones_precios.txt."""
    reglas = []
    try:
        lineas = ruta.read_text(encoding='utf-8').splitlines()
    except OSError:
        return reglas
    for n, linea in enumerate(lineas, 1):
        linea = linea.strip()
        if not linea or linea.startswith('#'):
            continue
        termino, _, precio = linea.rpartition('|')
        termino, precio = _norm(termino), precio.strip()
        if not termino or not precio.isdigit():
            print(f" [AVISO] {ruta.name}:{n} no se entiende: {linea!r}")
            continue
        reglas.append((termino, int(precio)))
    return reglas


def aplicar_precios(eventos: list[dict], reglas=None) -> list[dict]:
    """Completa el precio que la fuente no trae. El que ya viene no se toca."""
    if reglas is None:
        reglas = leer_precios()
    salida = []
    for ev in eventos:
        if ev.get('precio') is None and not ev.get('precio_texto'):
            titulo = _norm(ev.get('titulo', ''))
            precio = next((p for t, p in reglas if t in titulo), None)
            if precio is not None:
                ev = {**ev, 'precio': precio, 'moneda': 'ARS'}
        salida.append(ev)
    return salida


RUTA_TITULOS = RUTA.parent / "correcciones_titulos.txt"


def aplicar_titulos(eventos: list[dict], reglas=None) -> list[dict]:
    """Un solo nombre para lo que cada fuente titula distinto
    (data/correcciones_titulos.txt, mismo formato que los lugares): así
    todas las fechas caen en una misma ficha."""
    if reglas is None:
        reglas = leer_lugares(RUTA_TITULOS)
    salida = []
    for ev in eventos:
        titulo = _norm(ev.get('titulo', ''))
        nuevo = next((n for t, n in reglas if t in titulo), None)
        salida.append({**ev, 'titulo': nuevo} if nuevo else ev)
    return salida


RUTA_TEXTOS = RUTA.parent / "correcciones_textos.txt"


def aplicar_textos(eventos: list[dict], reglas=None) -> list[dict]:
    """Descripción para eventos que la fuente publica sin texto
    (data/correcciones_textos.txt). La que ya viene no se toca."""
    if reglas is None:
        reglas = leer_lugares(RUTA_TEXTOS)
    salida = []
    for ev in eventos:
        if not str(ev.get('sinopsis') or '').strip():
            titulo = _norm(ev.get('titulo', ''))
            texto = next((x for t, x in reglas if t in titulo), None)
            if texto:
                ev = {**ev, 'sinopsis': texto}
        salida.append(ev)
    return salida


# Días en que las 00:00 sí son la hora: las fiestas de después del brindis.
_DIAS_POST_BRINDIS = ('12-25', '01-01')


def quitar_hora_falsa(eventos: list[dict]) -> list[dict]:
    """Qué Hay publica a las 00:00 lo que no tiene hora anunciada.

    Tomarlo como medianoche corre el show a la noche anterior: el 31/12/2026,
    diez fichas de enero salían un día antes, contra lo
    que dicen sus afiches (siete lo confirman). Queda la hora de otra fuente si alguna la trae; si
    no, la fecha va sin hora y la web dice "Horario a confirmar". Va después de
    juntar repetidos, que anotan la hora de la otra fuente en 'horario_en_duda'.
    """
    salida = []
    for ev in eventos:
        ev = dict(ev)
        dudas = [d for d in ev.get('horario_en_duda', [])
                 if not (d.get('fuente') == 'quehay' and d.get('hora') == '00:00')]
        fecha = str(ev.get('fecha') or '')
        if (ev.get('fuente') == 'quehay' and fecha[11:16] == '00:00'
                and fecha[5:10] not in _DIAS_POST_BRINDIS):
            ev['fecha'] = fecha[:10]
            if dudas:
                ev['fecha'] += f" {dudas.pop(0)['hora']}:00"
            print(f" [HORA] {ev.get('titulo')}: {fecha[:16]} -> {ev['fecha']}")
        if dudas:
            ev['horario_en_duda'] = dudas
        else:
            ev.pop('horario_en_duda', None)
        salida.append(ev)
    return salida

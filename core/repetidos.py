"""Último filtro de repetidos: el mismo evento contado con otras palabras.

deduplicar() compara letras y pide la misma sala. Se le escapan los que cada
fuente (o quien los carga en movete.info/sumar/) nombra a su manera:

    Quema de Momos 2027 (entrada libre)      La Plata             (planilla)
    Quema de Muñecos Fin de Año 2027         Varios barrios de…   (comunidad)

    Bon Odori                                La Plata             (genda)
    Bon Odori La Plata                       Colonia Urquiza (…)  (quehay)

Acá se comparan las palabras que dicen QUÉ es el evento, sin el relleno
(años, "entrada libre", "festival", "en La Plata"). La misma idea, más
sensible porque ahí se le pregunta a la persona, está en
Movete-info/src/repetidos.js: si se toca una lista de palabras, tocar la otra.

Vale más un repetido, que se ve, que un show que desaparece: por eso solo
junta fuentes distintas, y pide el mismo lugar o la misma hora con un lugar
sin precisar.
"""
import re

from core.normalizar import (_completar, _es_secuela, _misma_hora, _misma_sala,
                             _palabras_sala, _sin_acentos)

# Palabras que no distinguen un evento de otro.
RELLENO = set("""
a al ante bajo con de del desde e el en entre es la las lo los mas o para por
que se sin su sus un una y the and vs feat ft
plata city bell gonnet berisso ensenada tolosa hornos ringuelet villa elisa
argentina argentino buenos aires platense
entrada entradas libre gratis gratuita gratuito gorra evento eventos show shows
vivo funcion funciones gran grande presenta presentan presentacion edicion
festival festejo fiesta celebracion encuentro jornada ciclo especial noche
tarde dia feria paseo muestra exposicion taller clase curso seminario charla
teatro musica musical danza circo cine obra comedia concierto recital banda
bandas tributo homenaje stand up standup impro humor folklore folclore rock
jazz tango cumbia pena milonga navidad navidena navideno verano
infantil infantiles ninos ninas adultos familia familiar
lunes martes miercoles jueves viernes sabado domingo
""".split())

# Dos nombres para lo mismo. En La Plata los muñecos de fin de año son momos.
SINONIMOS = {"muneco": "momo", "munecos": "momo", "momos": "momo"}

# "Fin de Año" o "Año Nuevo" solos no son un nombre: esa noche hay veinte.
FESTEJO = {"fin", "cierre", "ano", "nuevo", "brindis", "cena"}

# Lugares que no dicen dónde: "La Plata", "Varios barrios de La Plata".
_LUGAR_VAGO = {"varios", "varias", "barrios", "barrio", "ciudad", "lugares",
               "distintos", "distintas", "sedes", "puntos", "otros", "confirmar",
               "circunvalacion", "region", "buenos", "aires"}


def palabras_clave(titulo: str) -> set:
    salida = set()
    for p in re.findall(r"[a-z0-9]+", _sin_acentos(titulo.lower())):
        p = SINONIMOS.get(p, p)
        if p in RELLENO or (len(p) < 2 and not p.isdigit()) or re.fullmatch(r"(19|20)\d\d", p):
            continue
        salida.add(p)
    return salida


def mismo_nombre(t1: str, t2: str) -> bool:
    """Todas las palabras clave de un título están en el otro, y son al menos
    dos: con una sola ("Play") alcanza cualquier coincidencia."""
    a, b = palabras_clave(t1), palabras_clave(t2)
    chico, grande = (a, b) if len(a) <= len(b) else (b, a)
    if len(chico) < 2 or not chico <= grande:
        return False
    # "Los juegos del hambre" y "Los juegos del hambre 2" son dos.
    return not any(_es_secuela(p) for p in grande - chico)


def _lugar_vago(lugar: str) -> bool:
    return not (_palabras_sala(lugar) - _LUGAR_VAGO)


def _numeros(ev: dict) -> set:
    return set(re.findall(r"\d{1,4}", f"{ev.get('lugar', '')} {ev.get('direccion', '')}"))


def _mismo_lugar(uno: dict, otro: dict) -> bool:
    if _misma_sala(uno["lugar"], otro["lugar"]):
        return not (_lugar_vago(uno["lugar"]) and _lugar_vago(otro["lugar"]))
    # "Colonia Urquiza (Calle 186 y 482)" y "Calle 186 y 482, Colonia Urquiza".
    return len(_numeros(uno) & _numeros(otro)) >= 2


def es_repetido(uno: dict, otro: dict) -> bool:
    if uno["fecha"][:10] != otro["fecha"][:10]:
        return False
    if not uno.get("fuente") or uno.get("fuente") == otro.get("fuente"):
        return False
    if not mismo_nombre(uno["titulo"], otro["titulo"]):
        return False
    if _mismo_lugar(uno, otro):
        return True
    if palabras_clave(uno["titulo"]) & palabras_clave(otro["titulo"]) <= FESTEJO:
        return False
    return _misma_hora(uno, otro) and (_lugar_vago(uno["lugar"]) or _lugar_vago(otro["lugar"]))


def juntar_repetidos(eventos: list) -> tuple[list, list]:
    """Devuelve (eventos sin los repetidos, casos juntados para revisar).

    Queda el que entró primero, con los datos que le falten. Si las horas no
    coinciden se anota en 'horario_en_duda', igual que horarios_en_conflicto(),
    y no se junta si alguna de las dos fuentes trae otra función ese día.
    """
    por_dia: dict = {}
    for ev in eventos:
        por_dia.setdefault(ev["fecha"][:10], []).append(ev)

    afuera = set()
    casos = []
    for del_dia in por_dia.values():
        for i, uno in enumerate(del_dia):
            if id(uno) in afuera:
                continue
            for otro in del_dia[i + 1:]:
                if id(otro) in afuera or not es_repetido(uno, otro):
                    continue
                misma_hora = _misma_hora(uno, otro)
                if not misma_hora and any(
                        e is not uno and e is not otro and id(e) not in afuera
                        and e.get("fuente") in (uno["fuente"], otro["fuente"])
                        and mismo_nombre(e["titulo"], uno["titulo"]) for e in del_dia):
                    continue
                casos.append({
                    "dia": uno["fecha"][:10],
                    "queda": f"{uno['fecha'][11:16]} {uno['titulo']} ({uno['lugar']}, {uno['fuente']})",
                    "sale": f"{otro['fecha'][11:16]} {otro['titulo']} ({otro['lugar']}, {otro['fuente']})",
                })
                hora_uno, hora_otro = uno["fecha"][11:16], otro["fecha"][11:16]
                titulo = uno["titulo"]
                _completar(uno, otro)
                uno["titulo"] = titulo
                if _lugar_vago(uno["lugar"]) and not _lugar_vago(otro["lugar"]):
                    uno["lugar"] = otro["lugar"]
                    uno["direccion"] = otro.get("direccion") or uno.get("direccion", "")
                if not misma_hora:
                    # 00:00 suele ser "la fuente no sabe la hora".
                    if hora_uno == "00:00":
                        uno["fecha"], hora_otro = otro["fecha"], hora_uno
                    if hora_otro != "00:00":
                        uno.setdefault("horario_en_duda", []).append(
                            {"hora": hora_otro, "fuente": otro["fuente"]})
                afuera.add(id(otro))
    return [ev for ev in eventos if id(ev) not in afuera], casos

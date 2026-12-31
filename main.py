"""MoVeTe Scraper — orquestador principal.

Junta eventos de todas las fuentes, normaliza, deduplica, filtra futuros
y escribe un archivo estático eventos.json que consume movete-espectaculos.

Modelo estático:
- NO sube a WordPress.
- NO usa FTP.
- El JSON es la única salida.
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from datetime import date, datetime

from core.correcciones import aplicar_correcciones, aplicar_fechas, quitar_hora_falsa, aplicar_lugares, aplicar_precios, aplicar_textos, aplicar_titulos, categorias_dudosas, rescatar_musica, sacar_ferias, sacar_tarot
from core.localidades import aplicar_localidades, direcciones_dudosas
from core.normalizar import (agrupar_recorridos, deduplicar, es_futuro, en_sala_cerrada,
                             horarios_en_conflicto)
from core.repetidos import juntar_repetidos

from scrapers import (
    livepass,
    teatro_metro,
    coliseo,
    opera,
    eldia,
    _0221,
    genda,
    alternativa,
    comunidad,
    planilla,
    plateauno,
    passline,
    quehay,
    teatrocerca,
)

# Dónde se escribe el JSON. Configurable por env para CI/CD.
SALIDA = os.environ.get("SALIDA_JSON", "eventos.json")
CACHE_DIR = os.environ.get("MOVETE_CACHE_DIR", "")

# Fuentes troncales: las que sostienen el grueso de la cartelera. Si una de
# estas no scrapea en vivo, la edición sale a medias aunque el respaldo la
# tape. En las corridas del 27/08 y 03/09 de 2026 genda dio 0 dos semanas
# seguidas y nadie se enteró: el ::warning:: queda en la pestaña Actions, la
# corrida termina en verde y GitHub solo manda mail cuando algo FALLA.
FUENTES_TRONCALES = ("genda", "livepass", "alternativa")

# Archivo de alerta. main.py NO corta la corrida (si cortara, no se publicaría
# la edición): deja el aviso acá y el workflow, ya publicado el sitio, falla
# en el último paso para que salga el mail.
ALERTA = os.environ.get("MOVETE_ALERTA", "_alerta.txt")

# Fuentes que en esta corrida NO se scrapean: se publican desde su respaldo.
# Separadas por coma. La pasada del domingo pausa passline para no pegarle
# más de lo que ya le pegamos (martes y jueves). Una fuente en pausa no
# dispara alarmas y no cambia el estado que se compara la corrida siguiente.
# Pasada del domingo: compara contra la corrida anterior pero no guarda su
# salud. Asi la pasada del martes se sigue comparando contra el jueves y una
# fuente que se cayo el domingo (sin mail) igual avisa el martes.
SALUD_SOLO_LECTURA = os.environ.get("MOVETE_SALUD_SOLO_LECTURA") == "1"

EN_PAUSA = {n.strip() for n in os.environ.get("MOVETE_FUENTES_EN_PAUSA", "").split(",") if n.strip()}


def _cache_fuente(nombre: str) -> str:
    return os.path.join(CACHE_DIR, f"{nombre}.json")


def _cargar_cache(nombre: str) -> tuple[list[dict], str]:
    """Devuelve (eventos futuros del respaldo, fecha del evento mas nuevo).

    La fecha sirve para distinguir un respaldo util de uno vencido: si la fuente
    cae y nadie mira, el respaldo se va vaciando solo y la cartelera se achica
    en silencio. Eso fue exactamente lo que paso con genda en agosto de 2026.
    """
    if not CACHE_DIR:
        return [], ""
    try:
        with open(_cache_fuente(nombre), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError, TypeError):
        return [], ""
    if not isinstance(data, list):
        return [], ""
    fechas = [str(ev.get("fecha", "")) for ev in data if isinstance(ev, dict)]
    mas_nueva = max(fechas)[:10] if fechas else ""
    futuros = [ev for ev in data if isinstance(ev, dict) and es_futuro(ev.get("fecha", ""))]
    return futuros, mas_nueva


def _guardar_cache(nombre: str, eventos: list[dict]) -> None:
    if not CACHE_DIR or not eventos:
        return
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(_cache_fuente(nombre), "w", encoding="utf-8") as f:
            json.dump(eventos, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f" [AVISO] {nombre}: no se pudo guardar respaldo - {e}")


SALUD_PATH = "_salud.json"
# Si una corrida trae menos de este porcentaje de la anterior, algo se rompio.
UMBRAL_CAIDA = 0.65


def _leer_salud() -> dict:
    if not CACHE_DIR:
        return {}
    try:
        with open(os.path.join(CACHE_DIR, SALUD_PATH), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError, TypeError):
        return {}


# Fuentes que pueden dar 0 sin que nada esté roto: comunidad depende de que
# alguien cargue algo en movete.info/sumar/.
SIN_ALARMA_POR_CERO = ("comunidad", "planilla")

# Una sala chica que se cae no es motivo para poner la corrida en rojo: el
# 01 y el 02/12/2026 Coliseo y Ópera (1 evento cada una) cayeron al respaldo
# y la pre-edición salió en rojo dos días seguidos por 2 tarjetas. Debajo de
# este piso (eventos en la corrida anterior) la fuente no dispara la alarma.
# Las troncales y la caída del total siguen avisando como siempre.
MIN_EVENTOS_ALARMA = 3


def fuentes_que_se_cayeron(salud_previa: dict, estado_fuente: dict[str, str]) -> list[str]:
    """Fuentes no troncales que en la corrida anterior scrapeaban en vivo y hoy no.

    Solo avisa el cambio (ok -> caída), una vez: las que ya venían en cero
    (teatrobar, eventbrite al 15/10/2026) no hacen ruido semana tras semana.
    Si la salud anterior es de antes de guardar el estado, se usa la cantidad.
    """
    estado_previo = salud_previa.get("estado") or {}
    por_fuente_previo = salud_previa.get("por_fuente") or {}
    caidas = []
    for nombre, estado in estado_fuente.items():
        if (nombre in FUENTES_TRONCALES or nombre in SIN_ALARMA_POR_CERO
                or estado in ("ok", "pausa")):
            continue
        if (nombre in por_fuente_previo
                and int(por_fuente_previo.get(nombre) or 0) < MIN_EVENTOS_ALARMA):
            continue
        if estado_previo:
            antes_ok = estado_previo.get(nombre) == "ok"
        else:
            antes_ok = int(por_fuente_previo.get(nombre) or 0) > 0
        if antes_ok:
            caidas.append(nombre)
    return caidas


def contar_por_dia(eventos: list[dict]) -> dict[str, int]:
    """Eventos por fecha (YYYY-MM-DD), para comparar corridas sobre los mismos días."""
    return dict(sorted(Counter(str(e.get("fecha", ""))[:10] for e in eventos
                               if e.get("fecha")).items()))


# Debajo de este piso (eventos de la corrida anterior en los días que se
# comparan) la caída del total no avisa: con pocos eventos el porcentaje es ruido.
MIN_EVENTOS_COMPARABLES = 40


def caida_del_total(salud_previa: dict, por_dia_hoy: dict[str, int],
                    hoy: str) -> tuple[int, int, int] | None:
    """(caída %, eventos antes, eventos hoy) si la cartelera cayó, o None.

    Se comparan solo los días que cubren las dos corridas: desde hoy hasta el
    último día que tenía la anterior. Comparar el total a secas mezclaba
    ventanas distintas: el martes 22/12/2026 dio "cayó 60%" (425 -> 170)
    porque el jueves contaba su finde largo del 17 al 20/12, que el martes ya
    no tiene. Para los días que compartían, el martes traía más que el jueves.
    Si la salud anterior es de antes de guardar por_dia, se usa el total.
    """
    por_dia_previo = salud_previa.get("por_dia") or {}
    if por_dia_previo:
        hasta = max(por_dia_previo)
        previo = sum(n for d, n in por_dia_previo.items() if d >= hoy)
        actual = sum(n for d, n in por_dia_hoy.items() if hoy <= d <= hasta)
        if previo < MIN_EVENTOS_COMPARABLES:
            return None
    else:
        previo = int(salud_previa.get("total") or 0)
        actual = sum(por_dia_hoy.values())
    if previo and actual < previo * UMBRAL_CAIDA:
        return 100 - round(actual / previo * 100), previo, actual
    return None


def _guardar_salud(total: int, por_fuente: dict[str, int],
                   estado: dict[str, str] | None = None,
                   por_dia: dict[str, int] | None = None) -> None:
    if not CACHE_DIR or SALUD_SOLO_LECTURA:
        return
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(os.path.join(CACHE_DIR, SALUD_PATH), "w", encoding="utf-8") as f:
            json.dump(
                {"fecha": date.today().isoformat(), "total": total,
                 "por_fuente": por_fuente, "estado": estado or {},
                 "por_dia": por_dia or {}},
                f, ensure_ascii=False, indent=2,
            )
    except OSError as e:
        print(f" [AVISO] no se pudo guardar {SALUD_PATH} - {e}")


REVISAR_PATH = "_revisar.json"


def _guardar_revisar(conflictos: list[dict], correcciones: list[dict] = (),
                     dudosas: list[dict] = (),
                     ferias: list[dict] = (),
                     repetidos: list[dict] = (),
                     localidades: list[dict] = (),
                     direcciones: list[dict] = ()) -> None:
    """Casos para que una persona mire: horarios que no coinciden entre
    fuentes (se publica uno y la tarjeta dice "confirmá el horario"), las
    correcciones manuales de rubro que se aplicaron y los rubros dudosos.
    Lo lee el chequeo de los martes."""
    print(f"\n--- Horarios que no coinciden entre fuentes: {len(conflictos)} ---")
    for c in conflictos:
        print(f" {c['dia']} {c['titulo']} ({c['lugar']}): se publica {c['se_publica']}, "
              f"otra fuente dice {c['otra_fuente']}")
    print(f"--- Correcciones manuales de rubro aplicadas: {len(correcciones)} ---")
    for c in correcciones:
        print(f" {c['titulo']} ({c['lugar']}): {c['antes']} -> {c['ahora']}")
    print(f"--- Rubros dudosos para revisar: {len(dudosas)} ---")
    for c in dudosas:
        sug = f", el título sugiere {c['el_titulo_sugiere']}" if c['el_titulo_sugiere'] else ""
        print(f" {c['titulo']} ({c['lugar']}): {c['rubro']}{sug}")
    print(f"--- Ferias de puestos que no se publican: {len(ferias)} ---")
    for c in ferias:
        print(f" {c['fecha'][:16]} {c['titulo']} ({c['lugar']}, {c['fuente']})")
    print(f"--- Repetidos con otro nombre, juntados: {len(repetidos)} ---")
    for c in repetidos:
        print(f" {c['dia']} queda {c['queda']}, sale {c['sale']}")
    print(f"--- Localidades corregidas: {len(localidades)} ---")
    for c in localidades:
        print(f" {c['titulo']} ({c['lugar']}): {c['antes']!r} -> {c['ahora']}")
    print(f"--- Direcciones que quizás no son de La Plata: {len(direcciones)} ---")
    for c in direcciones:
        print(f" {c['titulo']} ({c['lugar']}): {c['direccion']}")
    if not CACHE_DIR:
        return
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(os.path.join(CACHE_DIR, REVISAR_PATH), "w", encoding="utf-8") as f:
            json.dump({"generado": datetime.now().isoformat(timespec="seconds"),
                       "horarios_en_conflicto": conflictos,
                       "correcciones_de_rubro": list(correcciones),
                       "rubros_dudosos": list(dudosas),
                       "ferias_descartadas": list(ferias),
                       "repetidos_juntados": list(repetidos),
                       "localidades_corregidas": list(localidades),
                       "direcciones_dudosas": list(direcciones)}, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f" [AVISO] no se pudo guardar {REVISAR_PATH}: {e}")


AGENDA_PATH = "_agenda.json"


def _guardar_agenda(eventos: list[dict]) -> None:
    """Lista corta de lo que ya está en la agenda. La usa el Worker de
    movete.info para avisar en /sumar/ que un evento ya está cargado. Van
    solo los de otras fuentes: los de la comunidad el Worker los tiene en su
    base, al día."""
    if not CACHE_DIR:
        return
    lista = [{"titulo": e["titulo"], "fecha": e["fecha"][:10], "hora": e["fecha"][11:16],
              "lugar": e.get("lugar", ""), "direccion": e.get("direccion", "")}
             for e in eventos if e.get("fuente") != "comunidad"]
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(os.path.join(CACHE_DIR, AGENDA_PATH), "w", encoding="utf-8") as f:
            json.dump(lista, f, ensure_ascii=False, indent=1)
    except OSError as e:
        print(f" [AVISO] no se pudo guardar {AGENDA_PATH}: {e}")


def main() -> int:
    print("======= MoVeTe Scraper =======")
    print(f"Fecha: {date.today().isoformat()}")

    # El Dia y 0221 solo publican los viernes. Corren si es viernes o si el
    # workflow lo fuerza con FORZAR_PERIODISTICAS=1 (util para pruebas manuales).
    correr_periodisticas = (
        date.today().weekday() == 4
        or os.environ.get("FORZAR_PERIODISTICAS") == "1"
    )
    print("\n--- Scrapeando fuentes ---")

    todos: list[dict] = []

    # Fuentes base. Una fuente caída no debe frenar al resto.
    fuentes = [
        genda,
        livepass,
        alternativa,
        teatro_metro,
        coliseo,
        opera,
        # eventbrite: afuera desde el 12/11/2026. Daba 0 eventos de La Plata al
        # menos desde el 15/10. El scraper queda en scrapers/eventbrite.py por
        # si vuelve a servir.
        plateauno,
        passline,
        # teatrobar: afuera desde el 20/11/2026. elteatrobar.com.ar bloquea a
        # los servidores (403) y daba 0 desde octubre; Teatro Bar entra igual
        # por alternativa (sala 1140). El scraper queda en scrapers/teatrobar.py.
        teatrocerca,
        # Qué Hay (quehaylp.com): fiestas, bares y ferias que no estaban en
        # ninguna otra fuente. Sumada el 16/12/2026.
        quehay,
    ]

    # Eventos cargados por la comunidad desde movete.info/sumar/.
    fuentes.append(comunidad)
    # Eventos de lugares chicos que releva GPT en una Google Sheet.
    fuentes.append(planilla)

    # Fuentes más periodísticas: se pueden correr menos seguido.
    if correr_periodisticas:
        fuentes += [eldia, _0221]

    conteo_fuente: dict[str, int] = {}
    # ok = la fuente respondio con eventos | cache = se uso el respaldo |
    # vencida = la fuente no trajo nada y el respaldo ya no tiene futuros
    estado_fuente: dict[str, str] = {}

    def _usar_respaldo(nombre: str) -> list[dict]:
        respaldo, mas_nueva = _cargar_cache(nombre)
        if respaldo:
            estado_fuente[nombre] = "cache"
            print(f" [CACHE] {nombre}: se usan {len(respaldo)} eventos del último respaldo "
                  f"(el más nuevo es del {mas_nueva})")
            return respaldo
        estado_fuente[nombre] = "vencida"
        if mas_nueva:
            print(f" [VENCIDA] {nombre}: el respaldo existe pero su último evento es del "
                  f"{mas_nueva}; ya no aporta nada")
        return []

    for fuente in fuentes:
        nombre = fuente.__name__.split(".")[-1]
        if nombre in EN_PAUSA:
            res, _ = _cargar_cache(nombre)
            estado_fuente[nombre] = "pausa"
            todos.extend(res)
            conteo_fuente[nombre] = len(res)
            print(f" [PAUSA] {nombre}: no se scrapea hoy, {len(res)} eventos del respaldo")
            continue
        try:
            res = fuente.scrape()
            if not isinstance(res, list):
                print(f" [AVISO] {nombre}: devolvió {type(res).__name__}, se ignora")
                res = []
            if res:
                estado_fuente[nombre] = "ok"
                _guardar_cache(nombre, res)
            else:
                res = _usar_respaldo(nombre)
            todos.extend(res)
            conteo_fuente[nombre] = len(res)
            print(f" [OK] {nombre}: {len(res)} eventos")
        except Exception as e:  # noqa: BLE001
            print(f" [AVISO] {nombre}: falló - {e}")
            res = _usar_respaldo(nombre)
            todos.extend(res)
            conteo_fuente[nombre] = len(res)

    print(f"\nTotal bruto: {len(todos)}")

    todos = aplicar_fechas(todos)  # data/correcciones_fechas.txt y post brindis

    eventos = []
    for evento in todos:
        if not isinstance(evento, dict):
            continue
        if not es_futuro(evento.get("fecha", "")):
            continue
        if not evento.get("titulo") or not evento.get("fecha"):
            continue
        if en_sala_cerrada(evento):
            continue
        eventos.append(evento)

    eventos = aplicar_titulos(eventos)  # data/correcciones_titulos.txt
    eventos = aplicar_textos(eventos)  # data/correcciones_textos.txt
    eventos = aplicar_precios(eventos)  # data/correcciones_precios.txt
    eventos = aplicar_lugares(eventos)  # data/correcciones_lugares.txt
    eventos, localidades = aplicar_localidades(eventos)  # data/correcciones_localidades.txt
    eventos = deduplicar(eventos)
    eventos, conflictos = horarios_en_conflicto(eventos)
    eventos, repetidos = juntar_repetidos(eventos)  # mismo evento, otras palabras
    eventos = quitar_hora_falsa(eventos)  # las 00:00 de Qué Hay = sin hora
    eventos, correcciones = aplicar_correcciones(eventos)
    eventos = rescatar_musica(eventos)
    eventos = sacar_tarot(eventos)
    eventos, ferias = sacar_ferias(eventos)
    _guardar_revisar(conflictos, correcciones, categorias_dudosas(eventos), ferias, repetidos,
                     localidades, direcciones_dudosas(eventos))
    _guardar_agenda(eventos)

    def _nombrar_recorrido(grupo):
        if grupo[0].get("fuente") == "genda":
            return genda.nombre_de_recorrido(grupo)
        return ""

    eventos = agrupar_recorridos(eventos, nombrar=_nombrar_recorrido)
    eventos.sort(key=lambda e: e.get("fecha", ""))

    print(f"Futuros y únicos: {len(eventos)}")

    salida = {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "total": len(eventos),
        "por_fuente": conteo_fuente,
        "por_categoria": dict(Counter(e.get("categoria", "otros") for e in eventos)),
        "eventos": eventos,
    }

    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)

    print("\n======= RESULTADO =======")
    print(f"Escrito: {SALIDA} ({len(eventos)} eventos)")
    print(f"Por fuente: {conteo_fuente}")
    print(f'Por categoría: {salida["por_categoria"]}')

    # ---- Salud de la corrida -------------------------------------------
    # El modo de falla que importa no es que una fuente se caiga: es que se
    # caiga y el respaldo lo tape hasta vaciarse. Por eso se avisa en tres
    # niveles y se compara el total contra la corrida anterior.
    print("\n--- Salud de fuentes ---")
    etiquetas = {"ok": "OK", "cache": "RESPALDO", "vencida": "SIN DATOS", "pausa": "EN PAUSA"}
    for nombre, cantidad in conteo_fuente.items():
        estado = estado_fuente.get(nombre, "vencida")
        print(f" {nombre:14} {cantidad:4} eventos   {etiquetas[estado]}")

    vencidas = [n for n, e in estado_fuente.items() if e == "vencida"]
    con_respaldo = [n for n, e in estado_fuente.items() if e == "cache"]

    if vencidas:
        print(f"::warning::Fuentes sin eventos ni respaldo válido (revisar scraper): "
              f"{', '.join(vencidas)}")
    if con_respaldo:
        print(f"::warning::Fuentes que hoy dependen del respaldo (se van a vaciar solas "
              f"si no se arreglan): {', '.join(con_respaldo)}")

    # ---- Alertas que tienen que salir del repo --------------------------
    alertas: list[str] = []

    troncales_caidas = [n for n in FUENTES_TRONCALES
                        if estado_fuente.get(n, "vencida") not in ("ok", "pausa")]
    if troncales_caidas:
        como = {"cache": "usando respaldo", "vencida": "sin datos"}
        detalle = ", ".join(
            f"{n} ({conteo_fuente.get(n, 0)} eventos, "
            f"{como.get(estado_fuente.get(n), 'sin datos')})"
            for n in troncales_caidas)
        alertas.append(f"Fuente troncal sin scrapear en vivo: {detalle}")

    salud_previa = _leer_salud()
    por_dia = contar_por_dia(eventos)
    caida_total = caida_del_total(salud_previa, por_dia, date.today().isoformat())
    if caida_total:
        caida, previo, actual = caida_total
        msg = (f"La cartelera cayó {caida}% respecto de la corrida del "
               f"{salud_previa.get('fecha', '?')} en los mismos días "
               f"({previo} → {actual} eventos)")
        print(f"::warning::{msg}")
        alertas.append(msg)

    caidas = fuentes_que_se_cayeron(salud_previa, estado_fuente)
    if caidas:
        msg = ("Fuente que la corrida anterior scrapeaba y hoy no: "
               + ", ".join(f"{n} ({conteo_fuente.get(n, 0)} eventos, "
                           f"{'usando respaldo' if estado_fuente.get(n) == 'cache' else 'sin datos'})"
                           for n in caidas))
        print(f"::warning::{msg}")
        alertas.append(msg)

    # El estado de cada fuente se guarda con la corrida: es lo que permite
    # avisar solo el cambio y no repetir la alarma todas las semanas.
    # Una fuente en pausa conserva el estado de la corrida anterior: si no,
    # la corrida siguiente la vería pasar de "pausa" a "ok" o al revés.
    estado_previo = salud_previa.get("estado") or {}
    _guardar_salud(len(eventos), conteo_fuente, {
        n: (estado_previo.get(n, "ok") if estado_fuente.get(n) == "pausa"
            else estado_fuente.get(n, "vencida"))
        for n in conteo_fuente}, por_dia)

    if alertas:
        texto = ("La cartelera de MoVeTe salió incompleta:\n\n"
                 + "\n".join(f"  - {a}" for a in alertas)
                 + f"\n\nTotal publicado: {len(eventos)} eventos."
                 + "\nPor fuente: "
                 + ", ".join(f"{n}={c}" for n, c in conteo_fuente.items())
                 + "\n")
        try:
            with open(ALERTA, "w", encoding="utf-8") as f:
                f.write(texto)
            print(f"\n[ALERTA] escrita en {ALERTA}; el workflow va a fallar "
                  f"al final para que llegue el mail.")
        except OSError as e:
            print(f" [AVISO] no se pudo escribir {ALERTA} - {e}")
    else:
        # Si quedó una alerta de la corrida anterior en el runner, se limpia.
        try:
            os.remove(ALERTA)
        except OSError:
            pass

    return 0


if __name__ == "__main__":
    sys.exit(main())

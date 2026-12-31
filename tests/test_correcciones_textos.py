from core.correcciones import aplicar_fechas, aplicar_textos, aplicar_titulos
from core.normalizar import deduplicar


def test_no_pisa_la_descripcion_de_la_fuente():
    r = [('quema', 'texto')]
    assert aplicar_textos([{'titulo': 'Quema'}], r)[0]['sinopsis'] == 'texto'
    assert aplicar_textos([{'titulo': 'Quema', 'sinopsis': 'x'}], r)[0]['sinopsis'] == 'x'


def test_la_quema_queda_en_una_sola_ficha():
    evs = [{'titulo': 'Quema de muñecos de fin de año', 'fecha': '2026-12-31 23:55:00', 'lugar': 'La Plata', 'fuente': 'genda'},
           {'titulo': 'Quema de Momos 2027 (entrada libre)', 'fecha': '2027-01-01 00:01:00', 'lugar': 'La Plata', 'fuente': 'planilla'}]
    evs = deduplicar(aplicar_textos(aplicar_titulos(aplicar_fechas(evs))))
    assert len(evs) == 1
    assert evs[0]['fecha'] == '2027-01-01 00:01:00' and '72 y 13' in evs[0]['sinopsis']

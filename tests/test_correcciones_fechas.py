from core.correcciones import aplicar_fechas, leer_fechas


def _fecha(titulo, fecha, reglas=(), **k):
    return aplicar_fechas([{'titulo': titulo, 'fecha': fecha, **k}], list(reglas))[0]['fecha']


def test_fiesta_de_navidad_de_madrugada_es_la_noche_del_24():
    assert _fecha('Perry Crismas', '2026-12-24 01:00:00') == '2026-12-25 01:00:00'
    assert _fecha('Zafary Navidad', '2026-12-24 00:00:00') == '2026-12-25 00:00:00'
    assert _fecha('Fiesta X', '2026-12-24 02:00:00', sinopsis='Fiesta de Navidad') == '2026-12-25 02:00:00'
    assert _fecha('Año Nuevo en el club', '2026-12-31 02:00:00') == '2027-01-01 02:00:00'


def test_lo_demas_no_se_toca():
    # Miércoles 23 a la medianoche: es de verdad la madrugada del 24.
    assert _fecha('Fiesta Incógnita', '2026-12-24 00:00:00') == '2026-12-24 00:00:00'
    assert _fecha('Cena de Navidad', '2026-12-24 21:00:00') == '2026-12-24 21:00:00'
    assert _fecha('Navidad by Park', '2026-12-25 00:30:00') == '2026-12-25 00:30:00'
    assert _fecha('Sin fecha de Navidad', '') == ''


def test_correccion_anotada_solo_si_coincide_la_fecha():
    r = [('jesica', '2026-12-24 02:00', '2026-12-25 02:00')]
    assert _fecha('Jesica b2b', '2026-12-24 02:00:00', r) == '2026-12-25 02:00:00'
    assert _fecha('Jesica b2b', '2026-12-26 02:00:00', r) == '2026-12-26 02:00:00'


def test_archivo_real_se_lee():
    assert any(t.startswith('jesica falaschi') for t, _, _ in leer_fechas())

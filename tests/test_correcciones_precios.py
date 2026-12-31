from core.correcciones import aplicar_fechas, aplicar_precios, aplicar_titulos, leer_precios


def test_completa_solo_lo_que_falta():
    r = [('bon odori', 25000)]
    assert aplicar_precios([{'titulo': 'Bon Odori La Plata'}], r)[0]['precio'] == 25000
    assert aplicar_precios([{'titulo': 'Bon Odori', 'precio': 10}], r)[0]['precio'] == 10
    assert aplicar_precios([{'titulo': 'Bon Odori', 'precio_texto': 'Gratis'}], r)[0].get('precio') is None
    assert 'precio' not in aplicar_precios([{'titulo': 'Otro'}], r)[0]


def test_archivo_real_se_lee():
    assert ('bon odori', 25000) in leer_precios()


def test_fecha_sin_hora_anunciada():
    ev = aplicar_fechas([{'titulo': 'Año Nuevo Chino en La Plata', 'fecha': '2027-02-13 00:00:00'}])[0]
    assert ev['fecha'] == '2027-02-13'


def test_un_solo_titulo():
    ev = aplicar_titulos([{'titulo': 'Año Nuevo Chino 2027 (entrada libre)'}, {'titulo': 'Otro'}])
    assert [e['titulo'] for e in ev] == ['Año Nuevo Chino en La Plata', 'Otro']

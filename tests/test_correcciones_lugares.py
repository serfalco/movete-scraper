from core.correcciones import aplicar_lugares, leer_lugares


def test_pone_sala_solo_si_falta():
    reglas = [('club de lectura silenciosa', 'Cuarto Propio Libros')]
    evs = [{'titulo': 'Club de Lectura Silenciosa', 'lugar': 'La Plata'},
           {'titulo': 'Club de lectura silenciosa', 'lugar': 'Otra Sala'},
           {'titulo': 'Otra cosa', 'lugar': 'La Plata'}]
    out = aplicar_lugares(evs, reglas)
    assert [e['lugar'] for e in out] == ['Cuarto Propio Libros', 'Otra Sala', 'La Plata']


def test_archivo_real_se_lee():
    assert ('club de lectura silenciosa', 'Cuarto Propio Libros') in leer_lugares()

from core.localidades import aplicar_localidades, direcciones_dudosas


def _dir(lugar, direccion):
    out, _ = aplicar_localidades([{'titulo': 'x', 'lugar': lugar, 'direccion': direccion}])
    return out[0]['direccion'] if out else None


def test_nempla_no_entra():
    out, casos = aplicar_localidades([{'titulo': 'x', 'lugar': 'Nempla', 'direccion': 'Guevara 402, La Plata'}])
    assert out == [] and casos[0]['ahora'] == 'excluir'


def test_reglas_escritas():
    assert _dir('Sauce espacio verde', 'Calle 9 entre 165 y 166, La Plata') == 'Calle 9 entre 165 y 166, Berisso'
    assert _dir('Lovemo Birra y Playa', 'Av. Costanera Almirante Brown 72, La Plata') == \
        'Av. Costanera Almirante Brown 72, Punta Lara, Ensenada'
    assert _dir('Club Villa España', '') == 'Club Villa España, Berisso'


def test_se_detecta_solo():
    assert _dir('Otro', 'Calle 14 e/ 155 y 156, La Plata') == 'Calle 14 e/ 155 y 156, Berisso'
    assert _dir('Zeta', 'Almirante Brown y Diagonal 74, Punta Lara, La Plata') == \
        'Almirante Brown y Diagonal 74, Punta Lara, Ensenada'


def test_lo_que_esta_bien_no_se_toca():
    for d in ('Calle 32 y 151, La Plata', 'Calle 44 y 151, La Plata', 'Calle 3 y 528', 'Calle 60 esquina 26, La Plata',
              'Calle 135 entre 69 y 70, La Plata, La Plata', 'Calle 14 y 171, Berisso, La Plata', '',
              'Calle 12 entre 157 y 158, Berisso, La Plata', 'Calle 1 entre 115 y 116, La Plata'):
        assert _dir('Sala', d) == d


def test_direcciones_dudosas():
    evs = [{'titulo': 'a', 'lugar': 'X', 'direccion': 'Thames 100, La Plata'},
           {'titulo': 'b', 'lugar': 'Y', 'direccion': 'Calle 5 N° 1512, La Plata'},
           {'titulo': 'e', 'lugar': 'V', 'direccion': 'Perito Moreno N° 118, Ensenada, La Plata'},
           {'titulo': 'c', 'lugar': 'Z', 'direccion': 'La Plata, La Plata'},
           {'titulo': 'd', 'lugar': 'W', 'direccion': '5 entre 54 y 55, La Plata, La Plata'}]
    assert [d['lugar'] for d in direcciones_dudosas(evs)] == ['X']

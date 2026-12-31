import unittest

from core.correcciones import quitar_hora_falsa


def ev(fecha, fuente='quehay', **k):
    return {'titulo': 'X', 'fecha': fecha, 'fuente': fuente, **k}


class HoraFalsa(unittest.TestCase):
    def test_sin_hora_queda_en_su_dia(self):
        self.assertEqual(quitar_hora_falsa([ev('2027-01-02 00:00:00')])[0]['fecha'], '2027-01-02')

    def test_usa_la_hora_de_otra_fuente(self):
        e = quitar_hora_falsa([ev('2027-01-02 00:00:00', horario_en_duda=[
            {'hora': '21:00', 'fuente': 'genda'}])])[0]
        self.assertEqual(e['fecha'], '2027-01-02 21:00:00')
        self.assertNotIn('horario_en_duda', e)

    def test_no_pone_en_duda_la_hora_de_otra_fuente(self):
        e = quitar_hora_falsa([ev('2027-01-02 21:00:00', 'genda', horario_en_duda=[
            {'hora': '00:00', 'fuente': 'quehay'}])])[0]
        self.assertEqual(e['fecha'], '2027-01-02 21:00:00')
        self.assertNotIn('horario_en_duda', e)

    def test_no_toca_lo_que_tiene_hora(self):
        for e in (ev('2027-01-01 00:00:00'), ev('2027-01-02 01:00:00'),
                  ev('2027-01-02 00:00:00', 'genda')):
            self.assertEqual(quitar_hora_falsa([e]), [e])


if __name__ == '__main__':
    unittest.main()

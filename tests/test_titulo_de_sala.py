import unittest

from core.normalizar import deduplicar


def ev(titulo, fecha, lugar, fuente):
    return {'titulo': titulo, 'fecha': fecha, 'lugar': lugar, 'fuente': fuente}


class TituloDeSalaTests(unittest.TestCase):
    """'Feria en Jardín Primitivo' (quehaylp) y 'Feria para navidad' (Genda),
    misma sala y hora el 22/12/2026, salían dos veces."""

    def test_junta_el_titulo_que_solo_nombra_la_sala(self):
        r = deduplicar([ev('Feria para navidad', '2026-12-22 18:00:00', 'Jardín Primitivo', 'genda'),
                        ev('Feria en Jardín Primitivo', '2026-12-22 18:00:00', 'Jardín Primitivo', 'quehay')])
        self.assertEqual([e['titulo'] for e in r], ['Feria para navidad'])

    def test_no_junta_si_el_otro_es_otra_cosa(self):
        r = deduplicar([ev('Taller de cerámica', '2026-12-22 18:00:00', 'Jardín Primitivo', 'genda'),
                        ev('Feria en Jardín Primitivo', '2026-12-22 18:00:00', 'Jardín Primitivo', 'quehay')])
        self.assertEqual(len(r), 2)

    def test_no_junta_a_distinta_hora(self):
        r = deduplicar([ev('Feria para navidad', '2026-12-22 18:00:00', 'Jardín Primitivo', 'genda'),
                        ev('Feria en Jardín Primitivo', '2026-12-22 21:00:00', 'Jardín Primitivo', 'quehay')])
        self.assertEqual(len(r), 2)

    def test_no_junta_dentro_de_la_misma_fuente(self):
        r = deduplicar([ev('Feria para navidad', '2026-12-22 18:00:00', 'Jardín Primitivo', 'quehay'),
                        ev('Feria en Jardín Primitivo', '2026-12-22 18:00:00', 'Jardín Primitivo', 'quehay')])
        self.assertEqual(len(r), 2)

    def test_dos_shows_distintos_en_la_misma_sala(self):
        r = deduplicar([ev('Inauguración muestra de Laura Lara', '2026-12-23 20:00:00', 'Entre Pueblos City Bell', 'quehay'),
                        ev('Lúmina en vivo', '2026-12-23 20:00:00', 'Entre Pueblos City Bell', 'genda')])
        self.assertEqual(len(r), 2)


if __name__ == '__main__':
    unittest.main()

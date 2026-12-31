"""El mismo evento contado con otras palabras (casos reales de 12/2026)."""
import unittest

from core.repetidos import juntar_repetidos


def ev(titulo, lugar, fuente, hora='21:00', fecha='2027-01-09', direccion=''):
    return {'titulo': titulo, 'fecha': f'{fecha} {hora}:00', 'lugar': lugar,
            'direccion': direccion, 'url': '', 'fuente': fuente, 'imagen': ''}


class RepetidosTests(unittest.TestCase):
    def quedan(self, *eventos):
        return juntar_repetidos(list(eventos))[0]

    def test_munecos_y_momos_son_lo_mismo(self):
        q = self.quedan(
            ev('Quema de Muñecos Fin de Año 2027',
               'Varios barrios de La Plata (Circunvalación y otros)', 'comunidad', '00:01'),
            ev('Quema de Momos 2027 (entrada libre)', 'La Plata', 'planilla', '00:01'))
        self.assertEqual(len(q), 1)

    def test_bon_odori_en_tres_fuentes(self):
        q = self.quedan(
            ev('Bon Odori', 'La Plata', 'genda', '17:00'),
            ev('Bon Odori La Plata', 'Colonia Urquiza (Calle 186 y 482)', 'quehay', '17:00'),
            ev('Bon Odori 2027 - Festival Japonés', 'Asociación Japonesa de La Plata',
               'comunidad', '17:00', direccion='Calle 186 y 482, Colonia Urquiza'))
        self.assertEqual(len(q), 1)
        self.assertEqual(q[0]['lugar'], 'Colonia Urquiza (Calle 186 y 482)')

    def test_ano_nuevo_chino_con_horas_distintas(self):
        q = self.quedan(
            ev('Año Nuevo Chino en La Plata', 'Paseo del Bosque', 'quehay', '00:00'),
            ev('Año Nuevo Chino 2027 - El más grande de América', 'Paseo del Bosque',
               'comunidad', '12:00'),
            ev('Año Nuevo Chino 2027 (entrada libre)', 'Paseo del Bosque', 'planilla', '21:00'))
        self.assertEqual(len(q), 1)
        self.assertEqual(q[0]['fecha'][11:16], '12:00')
        self.assertEqual([h['hora'] for h in q[0]['horario_en_duda']], ['21:00'])

    def test_no_junta_lo_que_es_distinto(self):
        pares = [
            # Otro nombre propio, misma noche.
            (ev('Ropa Sucia - Muñecos Fin de Año 2026', 'La Plata', 'genda', '22:00'),
             ev('Quema de Momos 2027', 'La Plata', 'planilla', '22:00')),
            # Mismo tipo de evento, dos salas.
            (ev('Taller de teatro para adultos', 'El Escape', 'genda'),
             ev('Taller de teatro', 'La Nonna', 'comunidad')),
            # Mismo show, salas y horas distintas.
            (ev('Fiesta Bresh Kermesse', 'Estadio Uno', 'genda', '18:00'),
             ev('Bresh Kermesse', 'Teatro Ópera', 'comunidad', '23:00')),
            # Una sola palabra en común no alcanza.
            (ev('Play', 'Dynamo', 'genda'), ev('Play y pausa', 'Dynamo', 'comunidad')),
            # "Fin de Año" no es un nombre propio.
            (ev('Fiesta de Fin de Año', 'La Plata', 'genda', '23:59'),
             ev('INTRA - Fin de Año', 'Ciudad de Gatos', 'comunidad', '23:59')),
            # Segunda parte.
            (ev('Juegos del hambre', 'Dynamo', 'genda'),
             ev('Juegos del hambre 2', 'Dynamo', 'comunidad')),
            # Misma fuente: son dos funciones.
            (ev('Bon Odori', 'Dynamo', 'genda', '18:00'), ev('Bon Odori', 'Dynamo', 'genda', '21:00')),
        ]
        for uno, otro in pares:
            with self.subTest(uno['titulo']):
                self.assertEqual(len(self.quedan(uno, otro)), 2)

    def test_no_toca_dos_funciones_de_una_fuente(self):
        q = self.quedan(ev('Circo Rodas Lunar', 'Estadio Uno', 'genda', '18:00'),
                        ev('Circo Rodas Lunar', 'Estadio Uno', 'genda', '21:00'),
                        ev('Rodas Lunar', 'Estadio Uno', 'comunidad', '15:00'))
        self.assertEqual(len(q), 3)


if __name__ == '__main__':
    unittest.main()

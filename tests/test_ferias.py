import unittest

from core.correcciones import rescatar_musica, sacar_ferias


def ev(titulo, sinopsis='', categoria='ferias', fecha='2027-01-09 17:00:00', fuente='quehay'):
    return {'titulo': titulo, 'sinopsis': sinopsis, 'categoria': categoria,
            'fecha': fecha, 'fuente': fuente, 'lugar': 'Sala'}


def quedan(*eventos):
    return [e['titulo'] for e in sacar_ferias(list(eventos))[0]]


class FeriasTests(unittest.TestCase):
    def test_las_de_puestos_no_salen(self):
        self.assertEqual(quedan(
            ev('Feria - Club de la comedia', fuente='genda'),
            ev('Expo Feria Las Pepis', 'Emprendimientos y sorteos', 'a-plasticas'),
            ev('Feria en Jardín Primitivo', 'Comprar regalos, escuchar música y tomar algo', 'musica'),
            ev('Re-Wear: Última Feria del Año', 'Moda circular'),
        ), [])

    def test_las_culturales_quedan(self):
        eventos = [
            ev('Feria Flor de Barrio', 'Con música en vivo de Manantiales', 'musica'),
            ev('Feria de Artesanos', 'Con el grupo de folklore Latidos del Corazón'),
            ev('Feria de Carnaval'),
            ev('Feria del Libro', categoria='charlas'),
            ev('Yacu Yacta, Daro Valz, feria y más.', categoria='musica', fuente='genda'),
        ]
        self.assertEqual(quedan(*eventos), [e['titulo'] for e in eventos])

    def test_no_toca_obras_ni_planilla(self):
        eventos = [ev('La feria', categoria='teatro', fuente='genda'),
                   ev('La feria', categoria='musica', fuente='livepass'),
                   ev('Feria de verano', fuente='planilla')]
        self.assertEqual(len(quedan(*eventos)), 3)

    def test_lo_ya_publicado_no_se_saca(self):
        self.assertEqual(quedan(ev('Feria Elisa', fecha='2026-12-30 17:00:00')), ['Feria Elisa'])
        self.assertEqual(quedan(ev('Feria Elisa', fecha='2026-12-31 17:00:00')), [])

    def test_salidas_sin_show_afuera(self):
        self.assertEqual(quedan(
            ev('Especial Navidad en Feria 71'),
            ev('Despedida Sunset', 'Salida de cicloturismo a Punta Lara', 'otros'),
            ev('Cena de Reyes', 'Menú de 4 pasos'),
            ev('Fiesta del Bosque', 'DJs en vivo y pista al aire libre'),
            ev('Fiesta Remix', 'Line up: DJ Uno', 'musica'),
        ), [])

    def test_con_show_adentro_quedan(self):
        eventos = [ev('Cena Show: Gastón Obregón', 'Con la presentación en vivo del cantante'),
                   ev('Fiesta de Verano', 'Dos shows en vivo y DJ'),
                   ev('Luna llena en el río', 'Fogón y guitarreada', 'otros'),
                   ev('Winona Riders', categoria='otros')]
        self.assertEqual(quedan(*eventos), [e['titulo'] for e in eventos])

    def test_fiestas_populares_entran_con_solo_el_titulo(self):
        eventos = [ev('Fiesta del Tomate Platense', fuente='genda'), ev('10° Fiesta del Alcaucil'),
                   ev('Fiesta Provincial del Vino de la Costa', fuente='genda')]
        self.assertEqual(quedan(*eventos), [e['titulo'] for e in eventos])

    def test_bandas_sin_rubro_pasan_a_musica(self):
        def rubro(e):
            return rescatar_musica([e])[0]['categoria']
        self.assertEqual(rubro({**ev('999', categoria='otros'), 'lugar': 'Pura Vida'}), 'musica')
        self.assertEqual(rubro(ev('Oscar Belondi', 'Show de Oscar Belondi', 'otros')), 'musica')
        self.assertEqual(rubro(ev('Calcos - Aniversario 17', 'Tributo a Pappo')), 'musica')
        self.assertEqual(rubro(ev('Fiesta de Verano', 'Banda en vivo')), 'ferias')
        self.assertEqual(rubro(ev('Año Nuevo Chino en La Plata', '60 shows, escenario en vivo')), 'ferias')
        self.assertEqual(rubro(ev('Visita guiada', 'Con guitarra', 'otros')), 'otros')


if __name__ == "__main__":
    unittest.main()

import unittest

from core.correcciones import sacar_ferias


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
            ev('Especial Navidad en Feria 71'),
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


if __name__ == "__main__":
    unittest.main()

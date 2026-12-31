import unittest

from core.correcciones import sacar_tarot


def ev(titulo, categoria, sinopsis=''):
    return {'titulo': titulo, 'lugar': 'X', 'categoria': categoria, 'sinopsis': sinopsis}


class Tarot(unittest.TestCase):
    def test_afuera(self):
        self.assertEqual(sacar_tarot([
            ev('Café y Tarot - Café con Desconocidos', 'otros'), ev('Taller de TAROT', 'taller'),
            ev('Tarot y vino', 'charlas'), ev('Feria de tarot', 'ferias'),
            ev('Encuentro', 'otros', 'Café, tarotistas y conexiones')]), [])

    def test_la_escena_y_las_menciones_se_quedan(self):
        quedan = [ev('El tarot de Marsella', 'teatro'), ev('Banda Tarot en vivo', 'musica'),
                  ev('La vecina', 'teatro', 'Una tarotista recibe una visita'),
                  ev('Feria del libro', 'ferias', 'Con bandas, libros y tarot'), ev('Café literario', 'charlas')]
        self.assertEqual(sacar_tarot(quedan), quedan)


if __name__ == '__main__':
    unittest.main()

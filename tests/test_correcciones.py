import tempfile
import unittest
from pathlib import Path

from core.correcciones import aplicar_correcciones, categorias_dudosas, leer_correcciones
from core.normalizar import detectar_categoria


def ev(titulo, categoria, lugar='Sala', fuente='genda'):
    return {'titulo': titulo, 'categoria': categoria, 'lugar': lugar, 'fuente': fuente}


class RubrosTests(unittest.TestCase):
    def test_cine_teatro_es_tipo_de_sala_no_rubro(self):
        texto = 'MUESTRA ANUAL DE CANTO Brandsen Cine Teatro Municipal'
        self.assertEqual(detectar_categoria(texto), 'musica')
        self.assertEqual(detectar_categoria('Ciclo de cine en el Cine-Teatro'), 'cine')

    def test_muestra_de_danzas_es_danza(self):
        self.assertEqual(detectar_categoria('4.ª Muestra de Danzas del Club'), 'danza')

    def test_muestra_de_arte_sigue_en_plasticas(self):
        self.assertEqual(detectar_categoria('Muestra de fotografía'), 'a-plasticas')


class CorreccionesTests(unittest.TestCase):
    def _leer(self, texto):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'c.txt'
            p.write_text(texto, encoding='utf-8')
            return leer_correcciones(p)

    def test_lee_reglas_y_saltea_las_mal_escritas(self):
        reglas = self._leer('# comentario\nMuestra Anual de Canto | música\n'
                            '@Cine Select | cine\nsin barra\nalgo | rubro-inventado\n')
        self.assertEqual(reglas, [('muestra anual de canto', False, 'musica'),
                                  ('cine select', True, 'cine')])

    def test_aplica_cambio_y_excluir(self):
        reglas = [('canto', False, 'musica'), ('yoga', False, 'excluir'),
                  ('cine select', True, 'cine')]
        eventos = [ev('Muestra anual de CANTO', 'cine'), ev('Clase de yoga', 'otros'),
                   ev('Perfume', 'otros', lugar='Cine Select (Espacio INCAA)'),
                   ev('Otra cosa', 'teatro')]
        salida, aplicadas = aplicar_correcciones(eventos, reglas)
        self.assertEqual([(e['titulo'], e['categoria']) for e in salida],
                         [('Muestra anual de CANTO', 'musica'), ('Perfume', 'cine'),
                          ('Otra cosa', 'teatro')])
        self.assertEqual(len(aplicadas), 3)

    def test_sin_sala_no_mira_el_lugar(self):
        salida, aplicadas = aplicar_correcciones([ev('Perfume', 'otros', lugar='Cine Select')],
                                                 [('cine select', False, 'cine')])
        self.assertEqual(salida[0]['categoria'], 'otros')
        self.assertEqual(aplicadas, [])

    def test_archivo_real_se_lee_sin_avisos(self):
        for termino, _, rubro in leer_correcciones():
            self.assertTrue(termino and rubro)


class DudosasTests(unittest.TestCase):
    def test_marca_otros_y_titulo_que_contradice(self):
        eventos = [ev('Expo bar Cortez', 'infantil'), ev('Expo bar Cortez', 'infantil'),
                   ev('Destino circular', 'otros'), ev('Recital de rock', 'musica'),
                   ev('La cantante calva', 'teatro')]
        casos = categorias_dudosas(eventos)
        self.assertEqual([(c['titulo'], c['el_titulo_sugiere']) for c in casos],
                         [('Expo bar Cortez', 'a-plasticas'), ('Destino circular', '')])


if __name__ == '__main__':
    unittest.main()

import unittest
from datetime import date

from core.normalizar import detectar_categoria
from scrapers.genda import _mapear_categoria, _parsear_dia


class DetectarCategoriaTests(unittest.TestCase):
    def test_casos_reales_que_no_son_teatro(self):
        casos = {
            "Observación astronómica": "otros",
            "Encuentro ajedrecístico": "otros",
            "Actividad recreativa - Torneo de rompecabezas": "otros",
            "Curso de magia": "taller",
            "Sociedad Platense de Stand Up": "stand-up",
            "Muestra del taller del match de improvisación": "impro",
            "Jam de dibujo con modelo vivo": "a-plasticas",
            "Argentina en pantalla grande": "cine",
            "Memoria, rock y resistencia": "musica",
        }
        for titulo, categoria in casos.items():
            with self.subTest(titulo=titulo):
                self.assertEqual(detectar_categoria(titulo), categoria)

    def test_ferias_y_charlas(self):
        casos = {
            "Feria de Vinilos Platense": "ferias",
            "14° degustación de cervezas platenses": "ferias",
            "Buendia - Cumplimos 10 años": "ferias",
            "11 Años de Baigón 58": "ferias",
            "Panchita está de festejo": "ferias",
            "Litertulia - Charla con Sergio Pujol": "charlas",
            "Presentación de libros": "charlas",
            "Fiesta de poesía": "charlas",
            "Eve Vega - Conversatorio, festivales y ciclos": "charlas",
            # Fiestas que son bailes: siguen en música.
            "Fiesta Bresh": "musica",
            "Fiesta Bizarra": "musica",
            # Un show con "teatro" en el título no se va a ferias.
            "Fiesta en el teatro de títeres": "infantil",
            "Muestra de fotografía": "a-plasticas",
        }
        for titulo, categoria in casos.items():
            with self.subTest(titulo=titulo):
                self.assertEqual(detectar_categoria(titulo), categoria)

    def test_fuente_de_teatro_no_manda_obras_a_ferias(self):
        self.assertEqual(detectar_categoria("La fiesta del chivo", default="teatro"), "teatro")
        self.assertEqual(detectar_categoria("Fiesta Bresh", default="musica"), "musica")

    def test_desconocido_va_a_otros(self):
        self.assertEqual(detectar_categoria("Destino circular"), "otros")

    def test_una_fuente_puede_aportar_un_default(self):
        self.assertEqual(
            detectar_categoria("La cantante calva", default="teatro"),
            "teatro",
        )

    def test_categoria_de_genda_tiene_prioridad_sobre_el_descarte(self):
        self.assertEqual(_mapear_categoria("Teatro", "La Nona"), "teatro")
        self.assertEqual(
            _mapear_categoria("Actividades", "Observación astronómica", "Planetario"),
            "otros",
        )
        self.assertEqual(_mapear_categoria("", "Centro de Arte UNLP"), "otros")
        self.assertEqual(_mapear_categoria("", "Un solo latido", "Cine Select"), "cine")

    def test_genda_lee_la_etiqueta_de_cada_tarjeta(self):
        html = """
        <div class="card card-custom">
          <div class="evento-tabs"><span class="badge">Infantil</span></div>
          <span>16:00 hs</span>
          <a data-title="Aladdín y el hechizo de la lámpara"
             data-sitio="Escenario 40"
             onclick="compartirLugar(event, 'https://agendalaplata.ar/evento/aladdin', 'Aladdín')">
          </a>
        </div>
        """
        eventos = _parsear_dia(html, date(2026, 6, 28))
        self.assertEqual(len(eventos), 1)
        self.assertEqual(eventos[0]["categoria"], "infantil")
        self.assertEqual(eventos[0]["url"], "https://agendalaplata.ar/evento/aladdin")


class RubrosDeFiestasTests(unittest.TestCase):
    def test_titulo_de_feria(self):
        from core.normalizar import es_titulo_de_feria
        for t in ("Feria Cruce", "Expo Feria Alas de Sueños", "Safaera: Fiesta de Navidad"):
            self.assertTrue(es_titulo_de_feria(t), t)
        for t in ("Feria del Libro", "Los Amados festejan Carnaval", "Pesebre Viviente"):
            self.assertFalse(es_titulo_de_feria(t), t)

    def test_feria_manda_sobre_el_nombre_del_lugar(self):
        from core.normalizar import detectar_categoria
        from scrapers.genda import _mapear_categoria
        titulo = "Feria - Club de la comedia"
        self.assertEqual(detectar_categoria(titulo), "ferias")
        self.assertEqual(detectar_categoria(titulo, default=""), "ferias")
        self.assertEqual(_mapear_categoria("Feria Gastronomía", titulo, "Meridiano V"), "ferias")
        self.assertEqual(_mapear_categoria("", titulo, "Meridiano V"), "ferias")
        # Las obras y la feria del libro no cambian.
        self.assertEqual(detectar_categoria("Feria de ilusiones", default="teatro"), "teatro")
        self.assertEqual(_mapear_categoria("Teatro", "Feria de ilusiones"), "teatro")
        self.assertEqual(detectar_categoria("Feria del Libro"), "charlas")

    def test_navidad_y_papa_noel(self):
        from core.normalizar import detectar_categoria
        self.assertEqual(detectar_categoria("Zafary Navidad"), "ferias")
        self.assertEqual(detectar_categoria("Llegada de Papá Noel en 29 y 54"), "infantil")
        self.assertEqual(detectar_categoria("Cena de Navidad con Papá Noel"), "ferias")


if __name__ == "__main__":
    unittest.main()


def test_muestras_de_taller_van_como_show():
    from core.normalizar import detectar_categoria as d
    assert d('Muestra compañía Zafarrancho', default='teatro') == 'teatro'
    assert d('El Gran Showman - Muestra Taller de montaje', default='teatro') == 'teatro'
    assert d('Muestra de danza Estudio Ballet') == 'danza'


def test_muestras_de_arte_siguen_en_plasticas():
    from core.normalizar import detectar_categoria as d
    assert d('Muestra de fotografía en el Dardo Rocha') == 'a-plasticas'
    assert d('Muestra colectiva de pintores platenses') == 'a-plasticas'
    assert d('Taller de cerámica') == 'taller'


def test_bandas_por_estilo_solo_desde_otros():
    from core.normalizar import detectar_categoria as d
    assert d('Mr. Collins - Tributo a Phil Collins + Genesis') == 'musica'
    assert d('La Jam de Blues La Plata') == 'musica'
    assert d('Lúmina - Funk, Soul & R&B') == 'musica'
    assert d('Tributo a Tini - danza') == 'danza'
    assert d('Tributo a Lorca', default='teatro') == 'teatro'

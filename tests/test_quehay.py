"""Pruebas del scraper de Qué Hay. Offline: HTML armado como el del sitio."""
import json
import os
import tempfile
import unittest
from datetime import date
from unittest import mock

from scrapers.quehay import _url_vigente, hora_local, parsear, sin_hora_de_hoy


def ficha(nombre='Safaera: Fiesta de Navidad', sala='Club San Luis',
          inicio='2999-12-25T02:59:00.000Z', desc='Fiesta de reggaeton.'):
    return f'''<html><head>
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"WebSite","name":"Qué Hay"}}</script>
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Event",
"name":"{nombre}","description":"{desc}","startDate":"{inicio}",
"url":"https://www.quehaylp.com/evento/x-2999-12-24",
"image":["https://img.quehaylp.com/f/a/1080.webp"],
"location":{{"@type":"Place","name":"{sala}","address":{{"@type":"PostalAddress",
"streetAddress":"Calle 8 N°367","addressLocality":"La Plata","addressRegion":"Buenos Aires"}}}},
"offers":{{"@type":"Offer","price":15000,"priceCurrency":"ARS"}}}}</script>
</head><body>Qué Hay necesita JavaScript</body></html>'''


class QueHayTests(unittest.TestCase):
    def test_recupera_los_de_hoy_sin_hora(self):
        u = 'https://www.quehaylp.com/evento/'
        previos = [{'url': u + 'a', 'fecha': '2027-01-02 00:00:00'},
                   {'url': u + 'b', 'fecha': '2027-01-02 21:00:00'},
                   {'url': u + 'c', 'fecha': '2027-01-03 00:00:00'},
                   {'url': 'https://otro.com/evento/d', 'fecha': '2027-01-02 00:00:00'}]
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, 'quehay.json'), 'w', encoding='utf-8') as f:
                json.dump(previos, f)
            with mock.patch.dict(os.environ, {'MOVETE_CACHE_DIR': tmp}):
                self.assertEqual(sin_hora_de_hoy(date(2027, 1, 2)), [u + 'a'])
        with mock.patch.dict(os.environ, {'MOVETE_CACHE_DIR': '/no/existe'}):
            self.assertEqual(sin_hora_de_hoy(date(2027, 1, 2)), [])

    def test_hora_utc_a_la_plata(self):
        self.assertEqual(hora_local('2026-12-16T13:00:00.000Z'), '2026-12-16 10:00:00')
        # 00:30 UTC del 20 son las 21:30 del 19 en La Plata
        self.assertEqual(hora_local('2026-12-20T00:30:00.000Z'), '2026-12-19 21:30:00')
        self.assertEqual(hora_local('2026-12-19T21:00:00-03:00'), '2026-12-19 21:00:00')
        self.assertEqual(hora_local('2026-12-19'), '2026-12-19 21:00:00')
        self.assertEqual(hora_local('cualquiera'), '')

    def test_url_filtrada_por_fecha_del_slug(self):
        hoy = date(2026, 12, 16)
        self.assertTrue(_url_vigente('https://quehaylp.com/evento/a-2026-12-19', hoy))
        self.assertTrue(_url_vigente('https://quehaylp.com/evento/avengers-2026-12-16-9', hoy))
        self.assertFalse(_url_vigente('https://quehaylp.com/evento/b-2026-11-01', hoy))
        self.assertFalse(_url_vigente('https://quehaylp.com/evento/c-2027-12-01', hoy))
        self.assertTrue(_url_vigente('https://quehaylp.com/evento/sin-fecha', hoy))
        self.assertFalse(_url_vigente('https://quehaylp.com/venue/club-san-luis', hoy))

    def test_evento_completo(self):
        ev = parsear(ficha())
        self.assertEqual(len(ev), 1)
        e = ev[0]
        self.assertEqual(e['fecha'], '2999-12-24 23:59:00')
        self.assertEqual(e['lugar'], 'Club San Luis')
        self.assertEqual(e['fuente'], 'quehay')
        self.assertEqual(e['precio'], 15000)
        self.assertTrue(e['imagen'].endswith('1080.webp'))

    def test_cine_afuera(self):
        self.assertEqual(parsear(ficha('Avengers: Doomsday', 'Cinema Rocha')), [])
        self.assertEqual(parsear(ficha('Ciclo', 'Cine Select (Espacio INCAA)')), [])

    def test_pasado_afuera(self):
        self.assertEqual(parsear(ficha(inicio='2001-01-01T23:00:00.000Z')), [])

    def test_sin_evento(self):
        self.assertEqual(parsear('<html></html>'), [])


if __name__ == '__main__':
    unittest.main()

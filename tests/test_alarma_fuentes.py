"""Alarma por fuentes chicas que se caen.

Las troncales (genda, livepass, alternativa) ya avisan siempre. Las otras
caían a 0 en silencio. Ahora avisan, pero una sola vez: cuando pasan de
scrapear en vivo a no hacerlo.
"""
import unittest

from main import fuentes_que_se_cayeron


class FuentesQueSeCayeronTests(unittest.TestCase):
    def test_avisa_la_que_paso_de_ok_a_caida(self):
        previa = {"estado": {"passline": "ok", "coliseo": "ok"}}
        hoy = {"passline": "cache", "coliseo": "ok"}
        self.assertEqual(fuentes_que_se_cayeron(previa, hoy), ["passline"])

    def test_no_repite_si_ya_venia_caida(self):
        previa = {"estado": {"teatrobar": "vencida", "passline": "cache"}}
        hoy = {"teatrobar": "vencida", "passline": "vencida"}
        self.assertEqual(fuentes_que_se_cayeron(previa, hoy), [])

    def test_ignora_troncales_y_comunidad(self):
        previa = {"estado": {"genda": "ok", "comunidad": "ok"}}
        hoy = {"genda": "cache", "comunidad": "vencida"}
        self.assertEqual(fuentes_que_se_cayeron(previa, hoy), [])

    def test_sala_chica_no_avisa(self):
        # Caso real 01-02/12/2026: coliseo y opera con 1 evento cada una.
        previa = {"estado": {"coliseo": "ok", "opera": "ok", "teatrocerca": "ok"},
                  "por_fuente": {"coliseo": 1, "opera": 2, "teatrocerca": 11}}
        hoy = {"coliseo": "cache", "opera": "cache", "teatrocerca": "cache"}
        self.assertEqual(fuentes_que_se_cayeron(previa, hoy), ["teatrocerca"])

    def test_fuente_en_pausa_no_avisa(self):
        # Pasada del domingo: passline no se scrapea, sale de su respaldo.
        previa = {"estado": {"passline": "ok"}}
        hoy = {"passline": "pausa"}
        self.assertEqual(fuentes_que_se_cayeron(previa, hoy), [])

    def test_salud_vieja_sin_estado_usa_cantidades(self):
        # Formato del _salud.json anterior a este cambio.
        previa = {"por_fuente": {"passline": 6, "teatrobar": 0, "eventbrite": 0}}
        hoy = {"passline": "vencida", "teatrobar": "vencida", "eventbrite": "vencida"}
        self.assertEqual(fuentes_que_se_cayeron(previa, hoy), ["passline"])

    def test_fuente_que_no_corrio_antes_no_avisa(self):
        # eldia y 0221 solo corren los viernes.
        previa = {"estado": {"passline": "ok"}}
        hoy = {"passline": "ok", "eldia": "vencida"}
        self.assertEqual(fuentes_que_se_cayeron(previa, hoy), [])

    def test_sin_salud_previa_no_avisa(self):
        self.assertEqual(fuentes_que_se_cayeron({}, {"passline": "vencida"}), [])


if __name__ == "__main__":
    unittest.main()


class CaidaDelTotalTests(unittest.TestCase):
    def test_martes_22_12_no_es_caida(self):
        # Caso real: el jueves 17/12 contaba su finde largo; el martes no.
        from main import caida_del_total
        previa = {"total": 425, "por_dia": {"2026-12-19": 330, "2026-12-22": 40,
                                            "2026-12-23": 30, "2026-12-24": 25}}
        hoy = {"2026-12-22": 60, "2026-12-23": 50, "2026-12-24": 40, "2026-12-27": 20}
        self.assertIsNone(caida_del_total(previa, hoy, "2026-12-22"))

    def test_caida_real_en_los_mismos_dias_avisa(self):
        from main import caida_del_total
        previa = {"por_dia": {"2026-12-22": 60, "2026-12-23": 60}}
        hoy = {"2026-12-22": 20, "2026-12-23": 10, "2027-01-10": 200}
        self.assertEqual(caida_del_total(previa, hoy, "2026-12-22"), (75, 120, 30))

    def test_pocos_eventos_comparables_no_avisa(self):
        from main import caida_del_total
        previa = {"por_dia": {"2026-12-20": 400, "2026-12-22": 10}}
        self.assertIsNone(caida_del_total(previa, {"2026-12-22": 2}, "2026-12-22"))

    def test_salud_vieja_sin_por_dia_usa_el_total(self):
        from main import caida_del_total
        previa = {"total": 425}
        self.assertEqual(caida_del_total(previa, {"2026-12-22": 170}, "2026-12-22"),
                         (60, 425, 170))

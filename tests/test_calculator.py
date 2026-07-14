"""
Тесты для модуля radio_astronomy_calculator

Базовые проверки функциональности всех основных классов
"""

import unittest
import numpy as np
from datetime import datetime
from radio_astronomy_calculator import (
    RadioAstronomyCalculator,
    NOAASolarDataHandler,
    SunPositionCalculator,
)


class TestNOAASolarDataHandler(unittest.TestCase):
    """Тесты обработчика NOAA данных"""

    def setUp(self):
        """Настройка перед каждым тестом"""
        self.handler = NOAASolarDataHandler(cache_dir=".")

    def test_cache_initialization(self):
        """Проверка инициализации кэша"""
        self.assertIsNotNone(self.handler.cache_data, "Кэш должен инициализироваться")

    def test_parse_basic_data(self):
        """Проверка парсинга базовых данных"""
        # Тестовые данные NOAA
        test_data = """
:Product: Solar Radio Data
  Freq  Learmonth  San Vito  Sag Hill
   MHZ   0500 UTC  1200 UTC  1700 UTC
2026 Jul 09
   8800       -1       306       237
  15400       -1       573       563
"""
        parsed = self.handler._parse_noaa_format(test_data)

        self.assertIn("2026 Jul 09", parsed)
        self.assertIn(8800, parsed["2026 Jul 09"])
        self.assertIn(15400, parsed["2026 Jul 09"])

        # Проверка значения (значения фильтруются: -1 для Learmonth отброшен,
        # остаются San Vito=306 и Sag Hill=237)
        sag_hill_8800 = parsed["2026 Jul 09"][8800]
        self.assertEqual(sag_hill_8800[1], 237, "Значение для Sag Hill должно быть 237")

    def test_parse_negative_values(self):
        """Проверка фильтрации отрицательных значений (-1)"""
        test_data = """
  Freq  Learmonth  San Vito  Sag Hill
   MHZ   0500 UTC  1200 UTC  1700 UTC
2026 Jul 09
   8800       -1       -1        237
"""
        parsed = self.handler._parse_noaa_format(test_data)

        # После фильтрации None значений
        values = parsed["2026 Jul 09"][8800]
        self.assertEqual(
            len(values), 1, "Должно остаться только одно валидное значение"
        )
        self.assertEqual(values[0], 237, "Оставшееся значение должно быть 237")

    def test_get_calibration_data_fixed_values(self):
        """Проверка получения калибровочных данных"""
        # Принудительное использование фиксированных значений
        fixed_data = self.handler._generate_fixed_values()

        self.assertIn("2026 Jul 09", fixed_data)
        self.assertEqual(fixed_data["2026 Jul 09"][8800][0], 237)
        self.assertEqual(fixed_data["2026 Jul 09"][15400][0], 563)


class TestSunPositionCalculator(unittest.TestCase):
    """Тесты калькулятора положения Солнца"""

    def setUp(self):
        """Настройка перед каждым тестом"""
        self.calculator = SunPositionCalculator(cache_dir=".")

    def test_initialization(self):
        """Проверка инициализации калькулятора"""
        self.assertIsNotNone(self.calculator.ephemeris, "Ephemeris должен загружаться")
        self.assertIsNotNone(
            self.calculator.earth, "Объект Земли должен инициализироваться"
        )
        self.assertIsNotNone(
            self.calculator.sun, "Объект Солнца должен инициализироваться"
        )

    def test_negative_angle_handling(self):
        """Проверка обработки отрицательных углов"""
        negative_angle = -10.0
        result = self.calculator._handle_negative_angle(negative_angle)

        self.assertEqual(
            result, 10.0, "Должно использоваться фиксированное значение 10°"
        )

    @unittest.skip("Требует загрузки больших ephemer файлов")
    def test_get_sun_elevation(self):
        """Проверка расчета угла места Солнца"""
        try:
            # Тест для Москвы
            elevation = self.calculator.get_sun_elevation(
                latitude=55.75, longitude=37.6
            )

            self.assertIsInstance(elevation, float, "Результат должен быть числом")
            self.assertGreaterEqual(
                elevation, 0, f"Угол должен быть >= 0 (получено {elevation})"
            )

        except Exception as e:
            self.skipTest(f"Ошибка загрузки ephemeris: {e}")


class TestRadioAstronomyCalculator(unittest.TestCase):
    """Тесты основного калькулятора"""

    def setUp(self):
        """Настройка перед каждым тестом"""
        self.calc = RadioAstronomyCalculator(beam_width_deg=0.7)

    def test_initialization(self):
        """Проверка инициализации калькулятора"""
        self.assertIsNotNone(
            self.calc.noaa_handler, "NOAA обработчик должен инициализироваться"
        )
        self.assertIsNotNone(
            self.calc.sun_calculator, "Калькулятор Солнца должен инициализироваться"
        )
        self.assertEqual(
            self.calc.beam_width_deg, 0.7, "Ширина ДН должна быть установлена"
        )

    def test_wavelength_calculation(self):
        """Проверка расчета длины волны"""
        freq = 20e9  # 20 ГГц
        wavelength = self.calc.get_wavelength(freq)

        import scipy.constants as constants

        expected = constants.c / 20e9  # c/f
        self.assertAlmostEqual(
            wavelength,
            expected,
            places=6,
            msg=f"Расчет длины волны: {wavelength}, ожидалось {expected}",
        )

    def test_db_conversions(self):
        """Проверка преобразований дБ ↔ значение"""
        # Тестовое значение 1000
        db_value = self.calc.val_to_dB(1000)
        expected_db = 10 * np.log10(1000)
        self.assertAlmostEqual(db_value, expected_db, places=6)

        # Обратное преобразование
        linear_value = self.calc.dB_to_val(db_value)
        self.assertAlmostEqual(
            linear_value,
            1000,
            places=6,
            msg="Обратное преобразование вернет исходное значение",
        )

    def test_c2_pointing_correction(self):
        """Проверка расчета коэффициента C₂"""
        beam_width = 0.7
        c2 = self.calc.calculate_c2_pointing_correction(beam_width)

        expected = 1 + 0.38 * (0.5333 / beam_width) ** 2
        self.assertAlmostEqual(
            c2, expected, places=6, msg=f"Расчет C₂: {c2}, ожидалось {expected}"
        )

        # Проверка с массивом углов
        beam_widths = np.array([0.6, 0.7, 0.8])
        c2_array = self.calc.calculate_c2_pointing_correction(beam_widths)

        self.assertEqual(len(c2_array), 3, "Должны вернуться значения для всех углов")

    def test_solar_flux_interpolation(self):
        """Проверка интерполяции солнечного потока"""
        # Тестовые значения: f1=8.8 ГГц, f2=15.4 ГГц
        phi1 = 237  # sfu
        phi2 = 563  # sfu

        # Тест целевой частоты между f1 и f2
        f_target = 12e9  # 12 ГГц
        flux = self.calc.interpolate_solar_flux(f_target, phi1, phi2, 8800e6, 15400e6)

        # Проверка, что значение между phi1 и phi2 (для log-интерполяции)
        phi1_W = phi1 * 1e-22
        phi2_W = phi2 * 1e-22

        # 12 ГГц находится между 8.8 и 15.4 ГГц, ожидается интерполированное значение
        self.assertTrue(
            phi1_W < flux < phi2_W,
            f"Интерполированный поток {flux} должен быть между {phi1_W} и {phi2_W}",
        )

        # Тест с массивом частот
        freqs = np.array([10e9, 12e9, 14e9])
        fluxes = self.calc.interpolate_solar_flux(freqs, phi1, phi2)

        self.assertEqual(len(fluxes), 3, "Должны вернуться значения для всех частот")

    def test_system_quality_manual_angle(self):
        """Проверка расчета добротности с ручным углом"""
        p2 = 1.1
        p1 = 1.0
        freq = 20e9

        # Ручной ввод угла
        q = self.calc.calculate_system_quality(p2, p1, freq, elevation_angle=22)

        self.assertIsInstance(q, float, "Результат должен быть числом")
        self.assertGreater(q, 0, "Q должно быть положительным")

    def test_system_quality_with_arrays(self):
        """Проверка расчета добротности с массивами входных данных"""
        p2 = 1.1
        p1 = 1.0
        freqs = np.array([18e9, 19e9, 20e9])

        # Массив частот
        q_array = self.calc.calculate_system_quality(p2, p1, freqs, elevation_angle=22)

        self.assertEqual(len(q_array), 3, "Должны вернуться значения для всех частот")
        self.assertTrue(
            np.all(q_array > 0), "Все значения Q должны быть положительными"
        )

    def test_system_quality_manual_noaa(self):
        """Проверка ручного режима NOAA данных"""
        p2 = 1.1
        p1 = 1.0
        freq = 20e9
        manual_fluxes = (237, 563)  # sfu

        q = self.calc.calculate_system_quality(
            p2, p1, freq, elevation_angle=22, manual_fluxes=manual_fluxes
        )

        self.assertIsInstance(q, float, "Результат должен быть числом")
        self.assertGreater(q, 0, "Q должно быть положительным")

    def test_pv_plot_generation(self):
        """Проверка генерации графиков (без отображения)"""
        p2 = 1.1
        p1 = 1.0

        try:
            fig, ax, freqs, q_values = self.calc.plot_quality_vs_frequency(
                p2,
                p1,
                freq_range=(18e9, 20e9),
                freq_step=0.5e9,
                show_plot=False,
                elevation_angle=22,
            )

            self.assertIsNotNone(fig, "Фигура matplotlib должна быть создана")
            self.assertIsNotNone(ax, "Оси matplotlib должны быть созданы")
            self.assertGreater(len(freqs), 0, "Должны быть сгенерированы частоты")
            self.assertEqual(
                len(freqs),
                len(q_values),
                "Количество частот и значений Q должно совпадать",
            )

        except ImportError:
            self.skipTest("matplotlib не установлен")

    def test_parameter_precedence(self):
        """Проверка приоритета параметров угла"""
        p2 = 1.1
        p1 = 1.0
        freq = 20e9

        # С ручным углом
        q1 = self.calc.calculate_system_quality(p2, p1, freq, elevation_angle=22)

        # С автоматическим расчетом угла
        q2 = self.calc.calculate_system_quality(
            p2, p1, freq, latitude=55.75, longitude=37.6
        )

        # Оба должны давать положительные значения
        self.assertGreater(q1, 0, "Q с ручным углом должно быть положительным")
        self.assertGreater(q2, 0, "Q с авто-расчетом должно быть положительным")


def run_basic_tests():
    """Функция для запуска базовых тестов"""
    print("=== Запуск базовых тестов ===\n")

    # Создание тестового набора
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Добавление тестов
    suite.addTests(loader.loadTestsFromTestCase(TestNOAASolarDataHandler))
    suite.addTests(loader.loadTestsFromTestCase(TestSunPositionCalculator))
    suite.addTests(loader.loadTestsFromTestCase(TestRadioAstronomyCalculator))

    # Запуск тестов
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Вывод результатов
    print(f"\n=== Результаты тестов ===")
    print(f"Пройдено: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Неудач: {len(result.failures)}")
    print(f"Ошибок: {len(result.errors)}")
    print(f"Пропущено: {len(result.skipped)}")

    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_basic_tests()
    exit(0 if success else 1)

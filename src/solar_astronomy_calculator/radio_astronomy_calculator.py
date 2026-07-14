"""
Radio Astronomy Calculator Module

Модуль для расчета параметров радиоастрономической системы с поддержкой:
- Расчета шумовой добротности Q
- Интерполяции солнечных данных NOAA
- Автоматического расчета положения Солнца
- Атмосферного затухания по модели ITU-R P.676-11
"""

import numpy as np
import scipy.constants
import requests
import re
import json
import os
import warnings
from datetime import datetime, timedelta
from typing import Optional, Tuple, Dict, List, Union
from pathlib import Path


class NOAASolarDataHandler:
    """
    Обработчик данных NOAA солнечного радиопотока с кэшированием

    Загружает и парсит данные с https://services.swpc.noaa.gov/text/solar_radio_flux.txt
    с автоматическим кэшированием для повышения производительности.

    Attributes:
        BASE_URL (str): URL данных NOAA
        CACHE_FILE (str): Имя файла кэша
        CACHE_TIMEOUT (timedelta): Время жизни кэша
        cache_data (Optional[Dict]): Данные из кэша
        cache_timestamp (Optional[datetime]): Время создания кэша
    """

    BASE_URL = "https://services.swpc.noaa.gov/text/solar_radio_flux.txt"
    CACHE_FILE = "noaa_solar_data_cache.json"
    DEFAULT_CACHE_TIMEOUT = timedelta(minutes=60)

    def __init__(self, cache_timeout_minutes: int = 60, cache_dir: str = "."):
        """
        Инициализация обработчика данных NOAA

        Args:
            cache_timeout_minutes: Время жизни кэша в минутах
            cache_dir: Директория для хранения кэша
        """
        self.cache_timeout = timedelta(minutes=cache_timeout_minutes)
        self.cache_dir = cache_dir
        self.cache_data = None
        self.cache_timestamp = None
        self._load_cache()

    def _get_cache_path(self) -> Path:
        """Получение полного пути к файлу кэша"""
        return Path(self.cache_dir) / self.CACHE_FILE

    def _load_cache(self) -> Optional[Dict]:
        """
        Загрузка кэша из файла

        Returns:
            Данные из кэша или None если кэш недействителен
        """
        try:
            cache_path = self._get_cache_path()
            if cache_path.exists():
                with open(cache_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                if "timestamp" in data:
                    cache_time = datetime.fromisoformat(data["timestamp"])
                    if datetime.now() - cache_time < self.cache_timeout:
                        self.cache_data = data.get("data", {})
                        self.cache_timestamp = cache_time
                        return self.cache_data
                    else:
                        warnings.warn(f"Кэш данных NOAA устарел ({cache_time})")
        except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
            warnings.warn(f"Ошибка загрузки кэша: {e}")

        self.cache_data = None
        self.cache_timestamp = None
        return None

    def _save_cache(self, data: Dict) -> None:
        """
        Сохранение данных в кэш

        Args:
            data: Данные для сохранения в кэш
        """
        try:
            cache_path = self._get_cache_path()
            cache_path.parent.mkdir(parents=True, exist_ok=True)

            cache_entry = {"timestamp": datetime.now().isoformat(), "data": data}

            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache_entry, f, indent=2, ensure_ascii=False)

        except Exception as e:
            warnings.warn(f"Ошибка сохранения кэша данных NOAA: {e}")

    def fetch_data(self, force_refresh: bool = False) -> Dict:
        """
        Загрузка данных NOAA с кэшированием и обработкой ошибок

        Args:
            force_refresh: Принудительное обновление данных

        Returns:
            Словарь с parsed данными NOAA

        Raises:
            requests.RequestException: При ошибке сети
        """
        # Попытка использовать кэш если не требуется обновление
        if not force_refresh and self.cache_data is not None:
            return self.cache_data

        try:
            response = requests.get(self.BASE_URL, timeout=10)
            response.raise_for_status()

            parsed_data = self._parse_noaa_format(response.text)
            self._save_cache(parsed_data)
            self.cache_data = parsed_data
            self.cache_timestamp = datetime.now()

            return parsed_data

        except requests.RequestException as e:
            warnings.warn(f"Ошибка загрузки NOAA данных: {e}")

            # Если есть кэш, использовать его при принудительном обновлении
            if force_refresh and self.cache_data is not None:
                warnings.warn("Использование закэшированных данных")
                return self.cache_data

            # При обычном запросе попытаться загрузить кэш
            if not force_refresh:
                cached_data = self._load_cache()
                if cached_data is not None:
                    warnings.warn(
                        "Использование закэшированных данных из-за ошибки сети"
                    )
                    return cached_data

            # Если нет кэша и ошибка сети - использовать фиксированные значения
            warnings.warn("Использование фиксированных значений для NOAA данных")
            return self._generate_fixed_values()

    def _generate_fixed_values(self) -> Dict:
        """
        Генерация фиксированных значений при недоступности NOAA данных

        Returns:
            Словарь с фиксированными данными (средние значения)
        """
        # Фиксированные значения на основе средних последних измерений
        return {
            "2026 Jul 09": {
                8800: [237],
                15400: [563],
                245: [34],
                410: [34],
                610: [68],
                1415: [70],
                2695: [114],
                4995: [167],
                2800: [110],
            }
        }

    def _parse_noaa_format(self, raw_data: str) -> Dict:
        """
        Парсинг формата solar_radio_flux.txt

        Формат файла:
        - Заголовки с метаданными (строки начинающиеся с :)
        - Даты в формате "YYYY Mon D"
        - Частоты: "   XXXX    v1    v2    v3    ..."
        - Обсерватории: Learmonth, San Vito, Sag Hill, Penttonton, Palehua
        - Значение -1: отсутствие данных

        Args:
            raw_data: Сырой текст данных NOAA

        Returns:
            Словарь {дата: {частота: [значения_обсерватории]}}
        """
        lines = raw_data.strip().split("\n")
        data = {}
        current_date = None
        current_data = {}

        # Регулярное выражение для парсинга строк с частотами
        freq_pattern = re.compile(r"\s*(\d+)\s+(.*)")

        for line in lines:
            # Пропуск комментариев и пустых строк
            if not line.strip() or line.startswith("#") or line.startswith(":"):
                continue

            # Проверка на дату
            date_match = re.search(r"(\d{4})\s+(\w+)\s+(\d+)", line)
            if date_match:
                year, month, day = date_match.groups()
                current_date = f"{year} {month} {day}"
                current_data = {}
                data[current_date] = current_data
                continue

            # Проверка на частоту
            freq_match = freq_pattern.match(line)
            if freq_match and current_date:
                freq_mhz = int(freq_match.group(1))
                values_str = freq_match.group(2)

                # Парсинг значений с фильтрацией -1
                values = [
                    int(v) if v.strip() != "-1" else None for v in values_str.split()
                ]

                # Фильтрация None значений
                valid_values = [v for v in values if v is not None]

                if valid_values:
                    current_data[freq_mhz] = valid_values

        return data

    def get_latest_calibration_data(
        self, f1_mhz: float = 8800, f2_mhz: float = 15400
    ) -> Tuple[Optional[float], Optional[float]]:
        """
        Получение последних доступных данных для интерполяции

        Стратегия:
        - Последние доступные измерения на требуемых частотах
        - Предпочтение обсерваторий с полным набором частот
        - Обработка отсутствия данных одной из частот

        Args:
            f1_mhz: Первая частота в МГц
            f2_mhz: Вторая частота в МГц

        Returns:
            Кортеж (phi1_sf1, phi2_sf2) в sfu (10⁻²² Вт/м²·Гц)
            None для отсутствующих данных
        """
        data = self.fetch_data()

        # Перебор дат от последней к первой
        dates = sorted(data.keys(), reverse=True)

        phi1 = None
        phi2 = None

        for date_str in dates:
            date_data = data[date_str]

            # Поиск значений на требуемых частотах
            if f1_mhz in date_data:
                values = date_data[f1_mhz]
                if values:  # Проверка на пустой список
                    phi1 = values[-1]  # Последнее доступное значение

            if f2_mhz in date_data:
                values = date_data[f2_mhz]
                if values:
                    phi2 = values[-1]

            # Если найдены обе частоты - возвращаем пару
            if phi1 is not None and phi2 is not None:
                return phi1, phi2

            # Если найдена только одна - ищем в предыдущих датах
            if phi1 is not None or phi2 is not None:
                continue  # Продолжаем поиск для второй частоты

        # Если не найдены оба значения - возвращаем что есть
        if phi1 is None:
            warnings.warn(f"Данные для частоты {f1_mhz} МГц не найдены")
        if phi2 is None:
            warnings.warn(f"Данные для частоты {f2_mhz} МГц не найдены")

        return phi1, phi2


class SunPositionCalculator:
    """
    Калькулятор положения Солнца на основе библиотеки Skyfield

    Использует эфемериду DE421 для высокоточного расчета положения Солнца
    с автоматическим кэшированием для улучшения производительности.

    Attributes:
        ephemeris: Эфемерид данные JPL
        earth: Объект Земли
        sun: Объект Солнца
        timescale: Шкала времени Skyfield
    """

    def __init__(self, cache_dir: str = "."):
        """
        Инициализация калькулятора положения Солнца

        Args:
            cache_dir: Директория для кэширования эфемерид
        """
        from skyfield.api import Loader, Topos
        from skyfield import almanac
        import datetime as dt_module

        # Настройка кэш-директории для Skyfield
        self._skyfield_cache_dir = Path(cache_dir) / ".skyfield_cache"
        self._skyfield_cache_dir.mkdir(parents=True, exist_ok=True)

        # Загрузка эфемериды с кэшированием (Loader сам скачивает файл в cache_dir при отсутствии)
        loader = Loader(str(self._skyfield_cache_dir))
        self.ephemeris = loader("de421.bsp")
        self.earth = self.ephemeris["earth"]
        self.sun = self.ephemeris["sun"]
        self.timescale = loader.timescale()

    def _get_system_time_utc(self) -> datetime:
        """Получение текущего системного времени в формате UTC"""
        return datetime.utcnow()

    def get_sun_elevation(
        self, latitude: float, longitude: float, manual_time: Optional[datetime] = None
    ) -> float:
        """
        Расчет угла места Солнца

        Args:
            latitude: Широта в градусах
            longitude: Долгота в градусах
            manual_time: Время для расчета (None = текущее системное время)

        Returns:
            Угол места Солнца в градусах
        """
        from skyfield.api import Topos

        # Определение времени для расчета
        if manual_time is None:
            observer_time = self._get_system_time_utc()
        else:
            # Перевод локального времени в UTC
            observer_time = manual_time

        # Создание наблюдателя
        observer = self.earth + Topos(
            latitude_degrees=latitude, longitude_degrees=longitude
        )

        # Создание времени Skyfield
        t = self.timescale.utc(
            observer_time.year,
            observer_time.month,
            observer_time.day,
            observer_time.hour,
            observer_time.minute,
            observer_time.second,
        )

        # Вычисление положения Солнца
        astrometric = observer.at(t).observe(self.sun)
        apparent = astrometric.apparent()

        # Получение высоты/азимута
        alt, az, distance = apparent.altaz()

        # Обработка отрицательных углов
        elevation_angle = self._handle_negative_angle(alt.degrees)

        return elevation_angle

    def _handle_negative_angle(self, angle: float) -> float:
        """
        Обработка отрицательных углов (Солнце за горизонтом)

        При отрицательном угле используется фиксированное значение 10°
        с выводом предупреждения.

        Args:
            angle: Рассчитанный угол в градусах

        Returns:
            Обработанный угол (10° для отрицательных значений)
        """
        if angle < 0:
            warnings.warn(
                f"Угол места Солнца отрицателен ({angle:.2f}°, Солнце за горизонтом). "
                f"Используется фиксированное значение 10°."
            )
            return 10.0
        return angle


class RadioAstronomyCalculator:
    """
    Калькулятор для расчета параметров радиоастрономической системы

    Основной класс для расчета шумовой добротности системы Q по методике:
    - Интерполяция солнечных данных NOAA
    - Расчет положения Солнца по координатам/времени
    - Атмосферное затухание (ITU-R P.676-11)
    - Поправки на углы и наведение

    Attributes:
        noaa_handler: Обработчик данных NOAA
        sun_calculator: Калькулятор положения Солнца
        beam_width_deg: Ширина ДН по половинной мощности (фиксированная, если
            antenna_diameter не задан)
        antenna_diameter: Диаметр зеркала антенны, м (если задан, ширина ДН
            рассчитывается по частоте, а не берётся фиксированной)
        pressure: Атмосферное давление (гПа)
        water_vapor_density: Плотность водяного пара (г/м³)
        temperature: Температура (K)
    """

    SUN_DIAMETER = 0.5333  # 32' в градусах
    # Коэффициент в формуле ширины ДН зеркальной антенны θ = K·λ/D (тот же,
    # что используется для угловой поправки космических источников в cosmic_sources.py)
    BEAM_WIDTH_COEFFICIENT = 62.0

    def __init__(
        self,
        beam_width_deg: float = None,
        antenna_diameter: float = None,
        pressure: float = 1013.15,
        water_vapor_density: float = 7.5,
        temperature: float = 288.15,
        cache_dir: str = ".",
    ):
        """
        Инициализация калькулятора

        Ширину ДН можно задать напрямую (beam_width_deg) либо через диаметр
        зеркала антенны (antenna_diameter) — в этом случае она рассчитывается
        по формуле θ = K·λ/D индивидуально для каждой частоты расчёта.
        Если не задано ни то, ни другое, используется значение по умолчанию
        beam_width_deg=0.7°.

        Args:
            beam_width_deg: Ширина ДН по половинной мощности в градусах (фиксированная)
            antenna_diameter: Диаметр зеркала антенны в метрах
            pressure: Атмосферное давление в гПа
            water_vapor_density: Плотность водяного пара в г/м³
            temperature: Температура в Кельвинах
            cache_dir: Директория для кэширования
        """
        if beam_width_deg is None and antenna_diameter is None:
            beam_width_deg = 0.7

        self.beam_width_deg = beam_width_deg
        self.antenna_diameter = antenna_diameter
        self.pressure = pressure
        self.water_vapor_density = water_vapor_density
        self.temperature = temperature
        self.cache_dir = cache_dir

        # Инициализация вспомогательных классов
        self.noaa_handler = NOAASolarDataHandler(cache_dir=cache_dir)
        self.sun_calculator = SunPositionCalculator(cache_dir=cache_dir)

        # Атмосферные параметры
        self.e = water_vapor_density * temperature / 216.7  # Парциальное давление воды
        self.theta = 300.0 / temperature

    def get_wavelength(
        self, freq: Union[float, np.ndarray]
    ) -> Union[float, np.ndarray]:
        """
        Расчет длины волны

        λ = c / f

        Args:
            freq: Частота в Гц (скаляр или массив)

        Returns:
            Длина волны в метрах (того же типа, что freq)
        """
        return scipy.constants.c / freq

    @staticmethod
    def val_to_dB(val: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
        """
        Преобразование значения в децибелы

        Args:
            val: Значение (скаляр или массив)

        Returns:
            Значение в дБ
        """
        return 10 * np.log10(val)

    @staticmethod
    def dB_to_val(dB: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
        """
        Преобразование децибел в значение

        Args:
            dB: Значение в дБ (скаляр или массив)

        Returns:
            Линейное значение
        """
        return 10 ** (0.1 * dB)

    def calculate_beam_width(
        self,
        freq: Union[float, np.ndarray],
        antenna_diameter: float,
    ) -> Union[float, np.ndarray]:
        """
        Ширина ДН зеркальной антенны по половинной мощности

        θ₀ = K • λ / D

        где K - эмпирический коэффициент (по умолчанию 62, как для угловой
        поправки космических источников в cosmic_sources.py), λ - длина волны,
        D - диаметр зеркала антенны

        Args:
            freq: Частота в Гц (скаляр или массив)
            antenna_diameter: Диаметр зеркала антенны в метрах

        Returns:
            Ширина ДН в градусах (того же типа, что freq)
        """
        wavelength = self.get_wavelength(freq)
        return self.BEAM_WIDTH_COEFFICIENT * wavelength / antenna_diameter

    def calculate_c2_pointing_correction(
        self,
        beam_width: Union[float, np.ndarray] = None,
        freq: Union[float, np.ndarray] = None,
        antenna_diameter: float = None,
    ) -> Union[float, np.ndarray]:
        """
        Поправочный коэффициент C₂ на неточность наведения (формула 6 методики)

        C₂ = 1 + 0.38 • (d/θ₀)²

        где d = 32' = 0.5333° (диаметр Солнца), θ₀ - ширина ДН по половинной мощности

        Приоритет определения θ₀: явный beam_width > расчёт по antenna_diameter
        (свой или из __init__) и freq > фиксированный beam_width_deg из __init__.

        Args:
            beam_width: Ширина ДН в градусах, если известна напрямую
            freq: Частота в Гц - нужна для расчёта θ₀ по диаметру антенны
            antenna_diameter: Диаметр зеркала антенны в метрах (None = значение из __init__)

        Returns:
            Коэффициент C₂ (того же типа, что beam_width/freq)
        """
        if beam_width is None:
            diameter = (
                antenna_diameter if antenna_diameter is not None else self.antenna_diameter
            )
            if diameter is not None:
                if freq is None:
                    raise ValueError(
                        "Для расчёта ширины ДН по диаметру антенны нужна частота (freq)"
                    )
                beam_width = self.calculate_beam_width(freq, diameter)
            else:
                beam_width = self.beam_width_deg

        return 1 + 0.38 * (self.SUN_DIAMETER / beam_width) ** 2

    def _get_specific_attenuation(
        self, freq: Union[float, np.ndarray]
    ) -> Union[float, np.ndarray]:
        """
        Удельное атмосферное затухание по модели ITU-R P.676-11

        Адаптация алгоритма из Attenuation.ipynb для вычисления удельного
        затухания воздуха (специфическое затухание в дБ/км).

        Args:
            freq: Частота в Гц (скаляр или массив)

        Returns:
            Удельное затухание в дБ/км (того же типа, что freq)
        """
        # Коэффициенты для кислорода
        f_oxygen = np.array(
            [
                50.474214,
                50.987745,
                51.503360,
                52.021429,
                52.542418,
                53.066934,
                53.595775,
                54.130025,
                54.671180,
                55.221384,
                55.783815,
                56.264774,
                56.363399,
                56.968211,
                57.612486,
                58.323877,
                58.446588,
                59.164204,
                59.590983,
                60.306056,
                60.434778,
                61.150562,
                61.800158,
                62.411220,
                62.486253,
                62.997984,
                63.568526,
                64.127775,
                64.678910,
                65.224078,
                65.764779,
                66.302096,
                66.836834,
                67.369601,
                67.900868,
                68.431006,
                68.960312,
                118.750334,
                368.498246,
                424.763020,
                487.249273,
                715.392902,
                773.839490,
                834.145546,
            ]
        )

        a1_oxygen = np.array(
            [
                0.975,
                2.529,
                6.193,
                14.320,
                31.240,
                64.290,
                124.600,
                227.300,
                389.700,
                627.100,
                945.300,
                543.400,
                1331.800,
                1746.600,
                2120.100,
                2363.700,
                1442.100,
                2379.900,
                2090.700,
                2103.400,
                2438.000,
                2479.500,
                2275.900,
                1915.400,
                1503.000,
                1490.200,
                1078.000,
                728.700,
                461.300,
                274.000,
                153.000,
                80.400,
                39.800,
                18.560,
                8.172,
                3.397,
                1.334,
                940.300,
                67.400,
                637.700,
                237.400,
                98.100,
                572.300,
                183.100,
            ]
        )

        a2_oxygen = np.array(
            [
                9.651,
                8.653,
                7.709,
                6.819,
                5.983,
                5.201,
                4.474,
                3.800,
                3.182,
                2.618,
                2.109,
                0.014,
                1.654,
                1.255,
                0.910,
                0.621,
                0.083,
                0.387,
                0.207,
                0.207,
                0.386,
                0.621,
                0.910,
                1.255,
                0.083,
                1.654,
                2.108,
                2.617,
                3.181,
                3.800,
                4.473,
                5.200,
                5.982,
                6.818,
                7.708,
                8.652,
                9.650,
                0.010,
                0.048,
                0.044,
                0.049,
                0.145,
                0.141,
                0.145,
            ]
        )

        a3_oxygen = np.array(
            [
                6.690,
                7.170,
                7.640,
                8.110,
                8.580,
                9.060,
                9.550,
                9.960,
                10.370,
                10.890,
                11.340,
                17.030,
                11.890,
                12.230,
                12.620,
                12.950,
                14.910,
                13.530,
                14.080,
                14.150,
                13.390,
                12.920,
                12.630,
                12.170,
                15.130,
                11.740,
                11.340,
                10.880,
                10.380,
                9.960,
                9.550,
                9.060,
                8.580,
                8.110,
                7.640,
                7.170,
                6.690,
                16.640,
                16.400,
                16.400,
                16.000,
                16.000,
                16.200,
                14.700,
            ]
        )

        a4_oxygen = np.array(
            [
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
            ]
        )

        a5_oxygen = np.array(
            [
                2.566,
                2.246,
                1.947,
                1.667,
                1.388,
                1.349,
                2.227,
                3.170,
                3.558,
                2.560,
                -1.172,
                3.525,
                -2.378,
                -3.545,
                -5.416,
                -1.932,
                6.768,
                -6.561,
                6.957,
                -6.395,
                6.342,
                1.014,
                5.014,
                3.029,
                -4.499,
                1.856,
                0.658,
                -3.036,
                -3.968,
                -3.528,
                -2.548,
                -1.660,
                -1.680,
                -1.956,
                -2.216,
                -2.492,
                -2.773,
                -0.439,
                0.000,
                0.000,
                0.000,
                0.000,
                0.000,
                0.000,
            ]
        )

        a6_oxygen = np.array(
            [
                6.850,
                6.800,
                6.729,
                6.640,
                6.526,
                6.206,
                5.085,
                3.750,
                2.654,
                2.952,
                6.135,
                -0.978,
                6.547,
                6.451,
                6.056,
                0.436,
                -1.273,
                2.309,
                -0.776,
                0.699,
                -2.825,
                -0.584,
                -6.619,
                -6.759,
                0.844,
                -6.675,
                -6.139,
                -2.895,
                -2.590,
                -3.680,
                -5.002,
                -6.091,
                -6.393,
                -6.475,
                -6.545,
                -6.600,
                -6.650,
                0.079,
                0.000,
                0.000,
                0.000,
                0.000,
                0.000,
                0.000,
            ]
        )

        # Коэффициенты для водяного пара
        f_water_vapour = np.array(
            [
                22.235080,
                67.803960,
                119.995940,
                183.310087,
                321.225630,
                325.152888,
                336.227764,
                380.197353,
                390.134508,
                437.346667,
                439.150807,
                443.018343,
                448.001085,
                470.888999,
                474.689092,
                488.490108,
                503.568532,
                504.482692,
                547.676440,
                552.020960,
                556.935985,
                620.700807,
                645.766085,
                658.005280,
                752.033113,
                841.051732,
                859.965698,
                899.303175,
                902.611085,
                906.205957,
                916.171582,
                923.112692,
                970.315022,
                987.926764,
                1780.000000,
            ]
        )

        b1_water_vapour = np.array(
            [
                0.1079,
                0.0011,
                0.0007,
                2.273,
                0.0470,
                1.514,
                0.0010,
                11.67,
                0.0045,
                0.0632,
                0.9098,
                0.1920,
                10.41,
                0.3254,
                1.260,
                0.2529,
                0.0372,
                0.0124,
                0.9785,
                0.1840,
                497.0,
                5.015,
                0.0067,
                0.2732,
                243.4,
                0.0134,
                0.1325,
                0.0547,
                0.0386,
                0.1836,
                8.400,
                0.0079,
                9.009,
                134.6,
                17506.0,
            ]
        )

        b2_water_vapour = np.array(
            [
                2.144,
                8.732,
                8.353,
                0.668,
                6.179,
                1.541,
                9.825,
                1.048,
                7.347,
                5.048,
                3.595,
                5.048,
                1.405,
                3.597,
                2.379,
                2.852,
                6.731,
                6.731,
                0.158,
                0.158,
                0.159,
                2.391,
                8.633,
                7.816,
                0.396,
                8.177,
                8.055,
                7.914,
                8.429,
                5.110,
                1.441,
                10.293,
                1.919,
                0.257,
                0.952,
            ]
        )

        b3_water_vapour = np.array(
            [
                26.38,
                28.58,
                29.48,
                29.06,
                24.04,
                28.23,
                26.93,
                28.11,
                21.52,
                18.45,
                20.07,
                15.55,
                25.64,
                21.34,
                23.20,
                25.86,
                16.12,
                16.12,
                26.00,
                26.00,
                30.86,
                24.38,
                18.00,
                32.10,
                30.86,
                15.90,
                30.60,
                29.85,
                28.65,
                24.08,
                26.73,
                29.00,
                25.50,
                29.85,
                196.3,
            ]
        )

        b4_water_vapour = np.array(
            [
                0.76,
                0.69,
                0.70,
                0.77,
                0.67,
                0.64,
                0.69,
                0.54,
                0.63,
                0.60,
                0.63,
                0.60,
                0.66,
                0.66,
                0.65,
                0.69,
                0.61,
                0.61,
                0.70,
                0.70,
                0.69,
                0.71,
                0.60,
                0.69,
                0.68,
                0.33,
                0.68,
                0.68,
                0.70,
                0.70,
                0.70,
                0.70,
                0.64,
                0.68,
                2.00,
            ]
        )

        b5_water_vapour = np.array(
            [
                5.087,
                4.930,
                4.780,
                5.022,
                4.398,
                4.893,
                4.740,
                5.063,
                4.810,
                4.230,
                4.483,
                5.083,
                5.028,
                4.506,
                4.804,
                5.201,
                3.980,
                4.010,
                4.500,
                4.500,
                4.552,
                4.856,
                4.000,
                4.140,
                4.352,
                5.760,
                4.090,
                4.530,
                5.100,
                4.700,
                5.150,
                5.000,
                4.940,
                4.550,
                24.15,
            ]
        )

        b6_water_vapour = np.array(
            [
                1.00,
                0.82,
                0.79,
                0.85,
                0.54,
                0.74,
                0.61,
                0.89,
                0.55,
                0.48,
                0.52,
                0.50,
                0.67,
                0.65,
                0.64,
                0.72,
                0.43,
                0.45,
                1.00,
                1.00,
                1.00,
                0.68,
                0.50,
                1.00,
                0.84,
                0.45,
                0.84,
                0.90,
                0.95,
                0.53,
                0.78,
                0.80,
                0.67,
                0.90,
                5.00,
            ]
        )

        # Поддержка скалярных и массивных значений частоты
        freq_array = np.asarray(freq)
        original_shape = freq_array.shape

        if freq_array.ndim == 0:
            freq_input = np.array([freq])
        else:
            freq_input = freq_array

        # Инициализация результатов
        gamma_o = np.zeros_like(freq_input)
        gamma_w = np.zeros_like(freq_input)

        # Расчет затухания для каждой частоты
        for i, f in enumerate(freq_input):
            # Параметры атмосферы (в гГц для формул)
            f_ghz = f / 1e9

            # Расчет затухания кислорода
            d = 5.6e-4 * (self.pressure + self.e) * self.theta**0.8
            Nd = (
                f_ghz
                * self.pressure
                * self.theta**2
                * (
                    6.14e-5 / (d * (1 + (f_ghz / d) ** 2))
                    + (1.4e-12 * self.pressure * self.theta**1.5)
                    / (1 + 1.9e-5 * f_ghz**1.5)
                )
            )
            gamma_o_i = Nd

            # Сумма вкладов всех резонансных линий кислорода
            for a1, a2, a3, a4, a5, a6, fi in zip(
                a1_oxygen,
                a2_oxygen,
                a3_oxygen,
                a4_oxygen,
                a5_oxygen,
                a6_oxygen,
                f_oxygen,
            ):
                Si = (
                    a1
                    * 1e-7
                    * self.pressure
                    * self.theta**3
                    * np.exp(a2 * (1 - self.theta))
                )
                sigma_f = (
                    (a5 + a6 * self.theta)
                    * 1e-4
                    * (self.pressure + self.e)
                    * self.theta**0.8
                )
                delta_f = (
                    a3
                    * 1e-4
                    * (
                        self.pressure * self.theta ** (0.8 - a4)
                        + 1.1 * self.e * self.theta
                    )
                )

                Fi = (
                    f_ghz
                    / fi
                    * (
                        (delta_f - sigma_f * (fi - f_ghz))
                        / ((fi - f_ghz) ** 2 + delta_f**2)
                        + (delta_f - sigma_f * (fi + f_ghz))
                        / ((fi + f_ghz) ** 2 + delta_f**2)
                    )
                )

                gamma_o_i += Fi * Si

            gamma_o[i] = 0.1820 * gamma_o_i * f_ghz

            # Расчет затухания водяного пара
            gamma_w_i = 0
            for b1, b2, b3, b4, b5, b6, fi in zip(
                b1_water_vapour,
                b2_water_vapour,
                b3_water_vapour,
                b4_water_vapour,
                b5_water_vapour,
                b6_water_vapour,
                f_water_vapour,
            ):
                Si = (
                    b1 * 1e-1 * self.e * self.theta**3.5 * np.exp(b2 * (1 - self.theta))
                )
                delta_f = (
                    b3
                    * 1e-4
                    * (self.pressure * self.theta**b4 + b5 * self.e * self.theta**b6)
                )

                Fi = (
                    f_ghz
                    / fi
                    * (
                        delta_f / ((fi - f_ghz) ** 2 + delta_f**2)
                        + delta_f / ((fi + f_ghz) ** 2 + delta_f**2)
                    )
                )

                gamma_w_i += Fi * Si

            gamma_w[i] = 0.1820 * gamma_w_i * f_ghz

        # Общее удельное затухание
        gamma_total = gamma_o + gamma_w

        # Возврат к исходному типу данных
        if len(original_shape) == 0:
            return gamma_total[0]
        else:
            return gamma_total.reshape(original_shape)

    def calculate_c1_atmospheric_correction(
        self, freq: Union[float, np.ndarray], elevation_angle: float = None
    ) -> Union[float, np.ndarray]:
        """
        Поправочный коэффициент C₁ на атмосферное затухание (формулы 4-5 методики)

        C₁ = S₁₀км / sin(φ) = S • 10 / sin(φ)

        где S - удельное затухание в дБ/км (из модели ITU-R P.676-11)

        Args:
            freq: Частота в Гц (скаляр или массив)
            elevation_angle: Угол места в градусах

        Returns:
            Коэффициент C₁ (того же типа, что freq)
        """
        # Получение удельного затухания
        s_specific = self._get_specific_attenuation(freq)

        # Расчет синуса угла места
        if elevation_angle is not None:
            sin_phi = np.sin(np.deg2rad(elevation_angle))
        else:
            warnings.warn("Угол места не указан для C₁, используем sin(22°) = 0.3746")
            sin_phi = np.sin(np.deg2rad(22))

        # Формула C₁ = S • 10 / sin(φ)
        c1 = (s_specific * 10) / sin_phi

        return c1

    def _get_elevation_angle(
        self,
        elevation_angle: Optional[float] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        manual_time: Optional[datetime] = None,
    ) -> float:
        """
        Получение угла места с приоритетом: ручной ввод > автоматический расчет

        Args:
            elevation_angle: Угол вручную (градусы) - ПРИОРИТЕТ
            latitude: Широта для авто-расчета (градусы)
            longitude: Долгота для авто-расчета (градусы)
            manual_time: Время для расчета (None = текущее системное)

        Returns:
            Угол места в градусах
        """
        # Приоритет: ручной ввод
        if elevation_angle is not None:
            return float(elevation_angle)

        # Автоматический расчет
        if latitude is not None and longitude is not None:
            return self.sun_calculator.get_sun_elevation(
                latitude, longitude, manual_time
            )

        raise ValueError("Не указан угол места или координаты для авто-расчета")

    def interpolate_solar_flux(
        self,
        f_target: Union[float, np.ndarray],
        phi1_sf1: float,
        phi2_sf2: float,
        f1: float = 8800e6,
        f2: float = 15400e6,
    ) -> Union[float, np.ndarray]:
        """
        Интерполяция спектральной плотности потока Солнца

        Формулы (2-3) из методики:
        Iₑ = log₁₀(f/f₂) / log₁₀(f₁/f₂)
        Φ = Φ_m₂ • (Φ_m₁/Φ_m₂)^{Iₑ}

        Args:
            f_target: Целевая частота в Гц (скаляр или массив)
            phi1_sf1: Поток на f1 в sfu (10⁻²² Вт/м²·Гц)
            phi2_sf2: Поток на f2 в sfu (10⁻²² Вт/м²·Гц)
            f1, f2: Калибровочные частоты в Гц

        Returns:
            Φ(f_target) в Вт/(м²·Гц) (того же типа, что f_target)
        """
        # Поддержка скалярных и массивных значений
        f_target_array = np.asarray(f_target)
        original_shape = f_target_array.shape

        if phi1_sf1 is None or phi2_sf2 is None:
            raise ValueError(
                f"Оба значения потока должны быть переданы: phi1_sf1={phi1_sf1}, phi2_sf2={phi2_sf2}"
            )

        # Конвертация sfu → Вт/(м²·Гц): 10⁻²²
        phi1_W = phi1_sf1 * 1e-22
        phi2_W = phi2_sf2 * 1e-22

        # Расчет коэффициента Iᵣ (формула 2 методики: Iₑ = log10(f_target/f2) / log10(f1/f2))
        Ir = np.log10(f_target_array / f2) / np.log10(f1 / f2)

        # Интерполяция потока: Φ = Φ₂ • (Φ₁/Φ₂)^{Iᵣ}
        phi_flux = phi2_W * (phi1_W / phi2_W) ** Ir

        # Возврат к исходному типу данных
        if len(original_shape) == 0:
            return phi_flux
        else:
            return phi_flux.reshape(original_shape)

    def calculate_system_quality(
        self,
        p2: float,
        p1: float,
        freq: Union[float, np.ndarray],
        beam_width: Union[float, np.ndarray] = None,
        antenna_diameter: float = None,
        elevation_angle: Optional[float] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        manual_time: Optional[datetime] = None,
        manual_fluxes: Optional[Tuple[float, float]] = None,
        force_online: Optional[bool] = None,
    ) -> Union[float, np.ndarray]:
        """
        Расчет шумовой добротности системы Q по методике (формула 1)

        Q = G/T = 8π • k • (r-1) • C₁ • C₂ / (λ² • Φ(f)), [K⁻¹]
        где r = P₂/P₁

        Args:
            p2: Мощность Солнца + шум
            p1: Мощность только шума
            freq: Частота в Гц (скаляр или массив)
            beam_width: Ширина ДН в градусах (опционально, приоритет над antenna_diameter)
            antenna_diameter: Диаметр зеркала антенны в метрах - если задан (или
                задан в __init__) и beam_width не указан, ширина ДН рассчитывается
                по формуле θ = K·λ/D для каждой частоты
            elevation_angle: Угол места в градусах (ручной ввод) - ПРИОРИТЕТ
            latitude: Широта для авто-расчета угла (градусы)
            longitude: Долгота для авто-расчета угла (градусы)
            manual_time: Время для расчета (None = текущее системное)
            manual_fluxes: (phi1, phi2) в sfu для ручного режима
            force_online: None=авто, True=online, False=offline

        Returns:
            Q (шумовая добротность) в К (того же типа, что freq)
        """
        # Поддержка скалярных и массивных значений
        freq_array = np.asarray(freq)
        original_shape = freq_array.shape

        # Расчет коэффициента r
        r = p2 / p1

        # Получение угла места с приоритетом
        elevation = self._get_elevation_angle(
            elevation_angle, latitude, longitude, manual_time
        )

        # Получение NOAA данных
        if manual_fluxes is not None:
            phi1_sf1, phi2_sf2 = manual_fluxes
        else:
            # Определение режима онлайн/офлайн
            use_noaa = True
            try:
                phi1_sf1, phi2_sf2 = self.noaa_handler.get_latest_calibration_data()

                # Обработка отсутствия данных одной из частот
                if phi1_sf1 is None or phi2_sf2 is None:
                    warnings.warn(
                        "Отсутствуют данные NOAA для одной из частот, "
                        "использованы фиксированные значения"
                    )
                    phi1_sf1 = phi1_sf1 or 237
                    phi2_sf2 = phi2_sf2 or 563

            except Exception as e:
                warnings.warn(
                    f"Ошибка получения NOAA данных: {e}. "
                    f"Использованы фиксированные значения"
                )
                phi1_sf1, phi2_sf2 = 237, 563

        # Интерполяция солнечной плотности потока
        phi_flux = self.interpolate_solar_flux(freq_array, phi1_sf1, phi2_sf2)

        # Расчет длины волны
        wavelength = self.get_wavelength(freq_array)

        # Расчет коэффициента C₂
        c2 = self.calculate_c2_pointing_correction(
            beam_width, freq=freq_array, antenna_diameter=antenna_diameter
        )

        # Расчет коэффициента C₁
        c1 = self.calculate_c1_atmospheric_correction(freq_array, elevation)

        # Основная формула добротности (формула 1 методики):
        # Q = G/T = 8π • k • (r-1) • C₁ • C₂ / (λ² • Φ(f)), [K⁻¹]
        # Постоянная Больцмана: scipy.constants.k = 1.380649e-23 Дж/K
        numerator = 8 * np.pi * scipy.constants.k * (r - 1) * c1 * c2
        denominator = wavelength**2 * phi_flux

        quality_factor = numerator / denominator

        # Возврат к исходному типу данных
        if len(original_shape) == 0:
            return quality_factor
        else:
            return quality_factor.reshape(original_shape)

    def plot_quality_vs_frequency(
        self,
        p2: float,
        p1: float,
        freq_range: Tuple[float, float] = (17.3e9, 20.2e9),
        freq_step: float = 0.01e9,
        show_plot: bool = True,
        ax=None,
        **quality_kwargs,
    ) -> Tuple:
        """
        Построение графика добротности Q от частоты

        Args:
            p2: P₂ (мощность Солнца + шум)
            p1: P₁ (только шум)
            freq_range: (начало, конец) диапазона частот в Гц
            freq_step: Швиг частоты в Гц
            show_plot: Показать график (matplotlib)
            ax: Оси matplotlib для встраивания в существующий график
            **quality_kwargs: Дополнительные параметры для calculate_system_quality

        Returns:
            (fig, ax, freqs, quality_values)
        """
        try:
            import matplotlib.pyplot as plt
        except ImportError:
            raise ImportError(
                "Для построения графиков требуется matplotlib: pip install matplotlib"
            )

        # Генерация частотного диапазона
        freqs = np.arange(freq_range[0], freq_range[1] + freq_step, freq_step)

        # Расчет добротности для всех частот
        quality_values = self.calculate_system_quality(p2, p1, freqs, **quality_kwargs)

        # Создание графика
        if ax is None:
            fig, ax = plt.subplots(figsize=(10, 6))
        else:
            fig = ax.figure

        # Построение кривой
        ax.plot(freqs / 1e9, quality_values, linewidth=2, color="blue")

        # Настройка графика
        ax.grid(True, alpha=0.3, linestyle="--")
        ax.set_xlabel("Частота (ГГц)", fontsize=12)
        ax.set_ylabel("Добротность системы Q (K)", fontsize=12)
        ax.set_title(
            "Зависимость добротности системы от частоты", fontsize=14, fontweight="bold"
        )
        ax.tick_params(axis="both", which="major", labelsize=10)

        # Добавление информации о параметрах
        info_text = f"P₂={p2}, P₁={p1}, r={p2 / p1:.2f}\n"
        if "elevation_angle" in quality_kwargs and quality_kwargs["elevation_angle"]:
            info_text += f"Угол места: {quality_kwargs['elevation_angle']}°\n"
        elif "latitude" in quality_kwargs and "longitude" in quality_kwargs:
            info_text += f"Координаты: ({quality_kwargs['latitude']}°N, {quality_kwargs['longitude']}°E)\n"
        else:
            info_text += f"Угол места: авто по системному времени\n"

        ax.text(
            0.02,
            0.98,
            info_text,
            transform=ax.transAxes,
            fontsize=9,
            verticalalignment="top",
            bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5),
        )

        plt.tight_layout()

        if show_plot:
            plt.show()

        return fig, ax, freqs, quality_values


# Примеры использования при запуске модуля напрямую
if __name__ == "__main__":
    # Инициализация калькулятора
    calc = RadioAstronomyCalculator(beam_width_deg=0.7)

    # Тестовые значения
    p2 = 1.1
    p1 = 1.0

    print("=== Радиоастрономический калькулятор ===")

    # Пример 1: Ручной ввод угла
    print("\n1. Ручной ввод угла места:")
    q1 = calc.calculate_system_quality(p2, p1, 20e9, elevation_angle=22)
    print(f"   Q(20 ГГц, φ=22°) = {float(q1):.2f} K")

    # Пример 2: Автоматический расчет угла по координатам
    print("\n2. Автоматический расчет угла (Москва):")
    try:
        q2 = calc.calculate_system_quality(p2, p1, 20e9, latitude=55.75, longitude=37.6)
        print(f"   Q(20 ГГц, 55.75°N, 37.6°E) = {float(q2):.2f} K")
    except Exception as e:
        print(f"   Ошибка: {e}")

    # Пример 3: Массив частот
    print("\n3. Массив частот:")
    freqs = np.array([17.3e9, 18.0e9, 19.0e9, 20.2e9])
    q_array = calc.calculate_system_quality(p2, p1, freqs, elevation_angle=22)
    for f, q in zip(freqs, q_array):
        print(f"   Q({f / 1e9:.1f} ГГц) = {float(q):.2f} K")

    # Пример 4: Построение графика
    print("\n4. Построение графика:")
    fig, ax, freq_plot, q_plot = calc.plot_quality_vs_frequency(
        p2, p1, elevation_angle=22, show_plot=False
    )
    print(f"   Граферический файл: {len(freq_plot)} точек")

    # Информация о кэшах
    print(f"\n=== Информация о кэшах ===")
    print(f"NOAA кэш: {calc.noaa_handler.cache_timestamp or 'Не загружен'}")
    print(f"Skyfield кэш: {calc.sun_calculator._skyfield_cache_dir}")

    print("\nГотово!")

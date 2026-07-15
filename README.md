# Solar Astronomy Calculator

Пакет на Python для расчёта шумовой добротности (G/T) антенной системы по естественным
радиоисточникам — Солнцу и космическим источникам (Кассиопея А, Телец А, Лебедь А,
Орион А, Дева А, Омега А), а также моделирования атмосферного затухания по
Рекомендации МСЭ-R P.676-11.

Расчёт добротности по Солнцу реализован в соответствии с методикой
«Программа и методики измерения шумовой добротности по радиоисточнику»
(задача NRRFFRONT-2590).

## Возможности

### Добротность по Солнцу
- Загрузка и кэширование данных о солнечном радиопотоке с сайта NOAA (services.swpc.noaa.gov)
- Расчёт положения Солнца (высота над горизонтом) по эфемеридам JPL DE421 через Skyfield
- Атмосферное затухание по полной модели ITU-R P.676-11
- Полный расчёт добротности Q по формуле методики (см. ниже)

### Космические источники
- 8 источников: Кассиопея А, Телец А, Лебедь А, Орион А, Дева А, Омега А, Солнце, Луна
- Модели спектральной плотности потока для каждого источника, с учётом векового спада
  потока Кассиопеи А
- Угловые поправки (соотношение размеров источника и ширины диаграммы направленности)
- Система конфигурации источников (JSON)

### Атмосферная модель
- Полная модель ITU-R P.676-11: 44 линии поглощения кислорода, 35 линий водяного пара
- Стандартная атмосфера: давление 1013.15 гПа, влажность 7.5 г/м³, температура 288.15 К
  (Рекомендация МСЭ-R P.835)

### Интерфейс командной строки
- `solar-q` — измерение добротности по Солнцу (в т.ч. ввод показаний анализатора спектра
  в дБм и усреднение серии измерений)
- `cosmic-q` — измерение мощности по космическим источникам

## Формула добротности (методика измерения по Солнцу)

```
Q = G/T = 8π·k·(r-1)·C₁·C₂ / (λ²·Φ(f))      [К⁻¹]
```

где:
- `r = P₂/P₁` — отношение мощности «Солнце + шум» к мощности «только шум»;
- `λ` — длина волны, м;
- `Φ(f)` — спектральная плотность потока мощности Солнца, Вт/(м²·Гц), интерполированная
  по данным NOAA;
- `k` — постоянная Больцмана;
- `C₁ = S·10/sin(φ)` — поправка на атмосферное затухание (S — удельное ослабление
  по ITU-R P.676-11, φ — угол места);
- `C₂ = 1 + 0.38·(d/θ₀)²` — поправка на неточность наведения (d = 32' — угловой диаметр
  Солнца, θ₀ — ширина ДН по половинной мощности).

Результат Q выражается в К⁻¹; для удобства CLI дополнительно выводит его в привычных дБ/К
(`10·log₁₀(Q)`).

## Установка

### Зависимости

```bash
pip install numpy scipy requests skyfield matplotlib pyyaml
```

Опционально для экспорта в PDF:

```bash
pip install reportlab
```

### Установка пакета

```bash
cd solar_astronomy_calculator
python setup.py develop
```

Либо без установки — просто указать `src/` в `PYTHONPATH`:

```bash
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"
```

## Быстрый старт

### Расчёт добротности по Солнцу

```python
from solar_astronomy_calculator import RadioAstronomyCalculator

calc = RadioAstronomyCalculator(
    antenna_diameter=2.4,     # диаметр зеркала антенны, м — ширина ДН считается
                              # автоматически по частоте (θ = 62·λ/D)
    pressure=1013.15,         # давление, гПа
    water_vapor_density=7.5,  # плотность водяного пара, г/м³
    temperature=288.15,       # температура, К
)
# Альтернатива - задать ширину ДН напрямую: RadioAstronomyCalculator(beam_width_deg=0.7)

p2 = 1.1   # мощность "Солнце + шум"
p1 = 1.0   # мощность "только шум"
freq = 20e9  # частота, Гц

q = calc.calculate_system_quality(p2=p2, p1=p1, freq=freq, elevation_angle=45.0)

import numpy as np
print(f"Q = {q:.4e} K^-1  ({10*np.log10(q):.2f} dB/K)")
```

### Расчёт мощности по космическому источнику

```python
from solar_astronomy_calculator import create_cosmic_source

source = create_cosmic_source("cassiopeia_a")

frequency = 637.5e6  # Гц
quality_dB = 16.92    # дБ/К

# По умолчанию атмосферная поправка считается автоматически (ITU-R P.676-11,
# угол места 22° — стандартное условие методики валидации)
power_db = source.get_power(quality_dB, frequency)
print(f"Принятая мощность: {power_db:.2f} дБ")
```

### Через командную строку

```bash
# Измерение по Солнцу: линейные значения мощности
# (диаметр антенны, координаты, атмосфера берутся из solar_q_config.yaml —
# см. раздел "Конфигурация" ниже; при необходимости их можно переопределить флагами)
solar-q measure --freq 20.0 --p1 1.0 --p2 1.1 --elevation 45.0 --save

# Измерение по Солнцу: показания маркера анализатора спектра в дБм
solar-q measure --freq 20.0 --p1 -42.3 --p2 -38.1 --dbm --elevation 45.0 --save

# Усреднение серии измерений (формула 7 методики, не менее 5 повторов)
solar-q average --last 5

# Интерактивный режим (пошаговый ввод, удобно "в поле")
solar-q interactive

# Измерение по Кассиопеи А
cosmic-q measure --source cassiopeia --freq 637.5 --quality 16.92

# Проверка эталонных значений Кассиопеи А
cosmic-q test cassiopeia
```

Подробности по каждому CLI — в `docs/CLI_README.md` (Солнце) и `docs/COSMIC_README.md`
(космические источники).

## Конфигурация (solar_q_config.yaml)

Параметры площадки/антенны/атмосферы, не меняющиеся от измерения к измерению,
задаются в `solar_q_config.yaml` (в корне проекта, либо в `~/.solar_q_config.yaml`
для персональной конфигурации — она имеет приоритет). Явные флаги команды
(`--diameter`, `--lat`/`--lon` и т.д.) всегда важнее значений из файла.

```yaml
antenna:
  diameter: 2.4        # м — ширина ДН считается автоматически по θ=62·λ/D
location:
  latitude: 55.75
  longitude: 37.6
atmosphere:
  pressure: 1013.15
  water_vapor_density: 7.5
  temperature: 288.15
measurement:
  power_unit: dbm       # "dbm" или "linear" - единицы P1/P2 по умолчанию
```

Подробнее — раздел «Файл конфигурации» в `docs/CLI_README.md`.

## Структура проекта

```
solar_astronomy_calculator/
├── README.md                       # этот файл
├── setup.py                        # установка пакета
├── requirements.txt                 # зависимости
├── MANIFEST.in
├── solar_q_config.yaml             # конфигурация площадки/антенны/атмосферы для solar-q
│
├── src/solar_astronomy_calculator/
│   ├── __init__.py                  # публичный API пакета
│   ├── radio_astronomy_calculator.py  # добротность по Солнцу, положение Солнца, NOAA
│   ├── cosmic_sources.py            # 8 космических источников
│   ├── atmospheric_models.py        # модель ITU-R P.676-11
│   ├── flux_calculator.py           # вспомогательные формулы потока/мощности
│   ├── configuration.py             # система конфигурации источников (cosmic-q)
│   ├── solar_q_config.py            # загрузка solar_q_config.yaml
│   ├── solar_q_cli.py               # CLI solar-q
│   └── cosmic_q_cli.py              # CLI cosmic-q
│
├── tests/                           # тесты (unittest/pytest)
│   ├── conftest.py                   # добавляет src/ в sys.path для тестов
│   ├── test_calculator.py
│   ├── test_functionality.py
│   ├── test_import.py
│   └── test_cosmic_validation.py     # эталонные значения Кассиопеи А (±0.01 дБ)
│
├── docs/
│   ├── CLI_README.md                # руководство по solar-q
│   ├── COSMIC_README.md             # руководство по cosmic-q и модулю источников
│   └── CHANGES.md
│
└── data/
    └── sources_config.json          # конфигурация источников
```

Данные эфемерид JPL (`de421.bsp`) не хранятся в репозитории — Skyfield скачивает их
самостоятельно при первом запуске в `<cache_dir>/.skyfield_cache/de421.bsp`.

## Основные классы

### `RadioAstronomyCalculator`

Расчёт добротности системы по Солнцу с учётом атмосферы и точности наведения.

**Ключевые методы:**
- `calculate_system_quality()` — итоговый расчёт Q по формуле методики
- `interpolate_solar_flux()` — интерполяция потока Солнца по данным NOAA (формулы 2-3)
- `calculate_c1_atmospheric_correction()` — поправка C₁ (формулы 4-5)
- `calculate_c2_pointing_correction()` — поправка C₂ (формула 6)
- `calculate_beam_width()` — ширина ДН зеркальной антенны по диаметру (θ = 62·λ/D)
- `plot_quality_vs_frequency()` — график Q(f)

### Космические источники (`create_cosmic_source`)

```python
from solar_astronomy_calculator import create_cosmic_source

sources = [
    "cassiopeia_a",  # Кассиопеи А (с вековым спадом потока)
    "taurus_a",       # Телец А (Крабовидная туманность)
    "cygnus_a",       # Лебедь А
    "orion_a",        # Орион А
    "virgo_a",        # Дева А
    "omega_a",        # Омега А
    "sun",            # Солнце (данные NOAA)
    "moon",           # Луна (тепловая модель)
]

for name in sources:
    source = create_cosmic_source(name)
    flux = source.get_flux_density(20e9)
    print(f"{name}: {flux:.2e} Вт/(м²·Гц)")
```

### `AtmosphericAttenuationModel`

Полная реализация ITU-R P.676-11.

```python
from solar_astronomy_calculator import AtmosphericAttenuationModel

model = AtmosphericAttenuationModel(
    pressure=1013.15, water_vapor_density=7.5, temperature=288.15
)

attenuation = model.get_path_attenuation(20e9, elevation_angle_deg=22.0)
print(f"Затухание в атмосфере: {attenuation:.4f} дБ")
```

## Тесты

```bash
python -m pytest tests/ -q --ignore=tests/development
```

Все расчётные формулы (Q, C₁, C₂, интерполяция потока Солнца, атмосферное затухание,
поток Кассиопеи А) сверены построчно с исходной методикой и контрольными
Jupyter-ноутбуками (`Flux.ipynb`, `Attenuation.ipynb`).

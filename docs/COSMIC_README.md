# Модуль космических источников (cosmic-q)

Расширение калькулятора добротности для расчёта принимаемой мощности по эталонным
космическим радиоисточникам — используется как альтернатива Солнцу для калибровки
антенной системы (см. Recommendation ITU-R S.733, Morgan M. «Determination of Earth
Station Antenna G/T Using the Sun or the Moon as an RF Source»).

Полностью совместим с CLI `solar-q` — команда `cosmic-q` не заменяет, а дополняет его.

## Источники и коэффициенты

| Источник | Псевдонимы | coeff1 | coeff2 | Описание |
|---|---|---|---|---|
| Кассиопея А | `cassiopeia`, `cassiopeia_a`, `casa` | 5.745 | 0.770 | Остаток сверхновой, поток убывает со временем (~1%/год) |
| Телец А | `taurus`, `taurus_a`, `taua` | 3.794 | 0.278 | Крабовидная туманность, поток стабилен |
| Лебедь А | `cygnus`, `cygnus_a`, `cyga` | 7.256 | 1.279 | Мощная радиогалактика |
| Орион А | `orion`, `orion_a`, `oria` | 3.317 | 0.204 | Область звездообразования |
| Дева А | `virgo`, `virgo_a`, `vira` | 6.541 | 1.289 | Радиогалактика в скоплении Девы |
| Омега А | `omega`, `omega_a`, `omea` | 4.056 | 0.378 | Остаток сверхновой |
| Солнце | `sun` | — | — | Поток по данным NOAA (см. `docs/CLI_README.md`) |
| Луна | `moon`, `luna` | — | — | Тепловая модель излучения |

Коэффициенты `coeff1`/`coeff2` — параметры формулы Баарса (Baars et al., 1977) для
спектральной плотности потока на опорную эпоху; для Кассиопеи А дополнительно
применяется поправка векового спада потока (см. ниже).

## Формулы

**Спектральная плотность потока:**
```
Φ(f) = 10⁻²⁶ · 10^(coeff1 − coeff2·log₁₀(1000·f_ГГц))     [Вт/(м²·Гц)]
```

**Мощность на выходе антенны:**
```
Power_дБ = 10·log₁₀( (Q_лин · λ² · Φ(f)) / (8π·k) + 1 )
```
где `Q_лин = 10^(Q_дБ/10)` — добротность G/T, переведённая из дБ/К в линейные К⁻¹.

**Кассиопеи А — вековой спад потока (эпоха 1980 → текущий год):**
```
время_коррекция_дБ = −10·log₁₀( (1 − (0.97 − 0.30·log₁₀(f_ГГц))/100)^(год − 1980) )
```

**Угловая поправка** (для протяжённых источников, сравнимых по размеру с ДН антенны):
```
ξ = угловой_размер / (1.2012 · ширина_ДН · 60)
поправка_дБ = −10·log₁₀( |1 − e^(−ξ²)| / ξ² )
```

**Атмосферное затухание** — по умолчанию считается автоматически через модель
ITU-R P.676-11 при угле места 22° (условие валидационных тестов); можно передать своё
значение атмосферного затухания или угла места явно.

## Использование как библиотеки

### Базовый расчёт мощности

```python
from solar_astronomy_calculator import create_cosmic_source

cassiopeia = create_cosmic_source("cassiopeia_a")

power_db = cassiopeia.get_power(
    antenna_quality=16.92,   # дБ/К
    frequency=637.5e6,        # Гц
)
print(f"Принятая мощность: {power_db:.2f} дБ")
```

По умолчанию атмосферное затухание вычисляется автоматически при угле места 22°.
Чтобы задать свой угол места или своё явное значение затухания:

```python
power_db = cassiopeia.get_power(
    antenna_quality=16.92,
    frequency=637.5e6,
    elevation_angle_deg=30.0,       # свой угол места
)

power_db_custom = cassiopeia.get_power(
    antenna_quality=16.92,
    frequency=637.5e6,
    atmospheric_attenuation=0.15,   # готовое значение затухания, дБ — угол места игнорируется
)
```

### Плотность потока и вековой спад

```python
from datetime import datetime

flux_density = cassiopeia.get_flux_density(
    frequency=637.5e6,
    time=datetime(2030, 1, 1),   # поток пересчитывается на указанный год
    antenna_diameter=12.0,        # диаметр антенны, м (влияет на угловую поправку)
)
print(f"Плотность потока: {flux_density:.2e} Вт/(м²·Гц)")
```

### Проверка параметров

```python
parameters = {"frequency": 637.5e6, "antenna_quality": 16.92, "time": datetime.now()}
print(cassiopeia.validate_parameters(parameters))
```

### Атмосферная модель отдельно

```python
from solar_astronomy_calculator import AtmosphericAttenuationModel

model = AtmosphericAttenuationModel()  # стандартная атмосфера (P.835)

specific = model.get_specific_attenuation(20e9)                       # дБ/км
path = model.get_path_attenuation(20e9, elevation_angle_deg=22.0)      # дБ (путь 10 км / sin φ)
```

### Конфигурация источников

```python
from solar_astronomy_calculator import get_configuration_manager

cfg = get_configuration_manager()
sources = cfg.list_available_sources()
cassiopeia_cfg = cfg.get_source_config("cassiopeia_a")
atmospheric_cfg = cfg.get_atmospheric_config("default")
```

Приоритет конфигурации: пользовательская (`~/.cosmic_q_config.json`) → системная
(`data/sources_config.json`) → значения по умолчанию, встроенные в код.

## Использование через командную строку

### `cosmic-q measure` — расчёт мощности по источнику

```bash
cosmic-q measure --source ИСТОЧНИК --freq ЧАСТОТА_МГц --quality Q_дБ/К [--save]
```

```bash
cosmic-q measure --source cassiopeia --freq 637.5 --quality 16.92
cosmic-q measure --source taurus --freq 1022.5 --quality 19.02
cosmic-q measure --source cygnus --freq 2250 --quality 24.6 --save
```

> Обратите внимание: текущая версия `cosmic-q measure` не выставляет флаги для угла
> места или включения атмосферной поправки — при таком вызове используется атмосферное
> затухание, отключённое по умолчанию (`include_atmospheric=False`), в отличие от
> прямого вызова `get_power()` из Python, где поправка включена автоматически.
> Для точного воспроизведения эталонных значений (см. ниже) через Python API этого
> ограничения нет.

### `cosmic-q test cassiopeia` — проверка эталонных значений

```bash
cosmic-q test cassiopeia
```

Проверяет три эталонных случая для антенны диаметром 12 м (допуск ±0.01 дБ):

| f, МГц | Q, дБ/К | Ожидаемая мощность, дБ |
|---|---|---|
| 637.5 | 16.92 | 2.48 |
| 1022.5 | 19.02 | 1.28 |
| 2250.0 | 24.60 | 0.58 |

Эти значения получены с учётом атмосферного затухания по ITU-R P.676-11 при угле
места 22° (см. эталонные Jupyter-ноутбуки `Flux.ipynb`/`Attenuation.ipynb`) — совпадение
с точностью до ~0.005 дБ подтверждено тестом `tests/test_cosmic_validation.py`.

### `cosmic-q source list` — список источников

```bash
cosmic-q source list
```

### `cosmic-q config` — управление конфигурацией

```bash
cosmic-q config list                       # показать всю конфигурацию
cosmic-q config show cassiopeia            # конфигурация конкретного источника
cosmic-q config validate sources_config.json  # проверить файл конфигурации
```

## Проверка расчётов (тесты)

```bash
python -m pytest tests/test_cosmic_validation.py -q
```

Ожидаемый результат — все проверки пройдены, в т.ч. три эталонных случая Кассиопеи А
с допуском ±0.01 дБ.

## Расширение: свой источник

```python
from solar_astronomy_calculator import CosmicRadioSource
from datetime import datetime
from typing import Optional
import numpy as np
import scipy.constants as constants

class MySource(CosmicRadioSource):
    def __init__(self, cache_dir=None):
        super().__init__("Мой источник", cache_dir)
        self.coeff1 = 5.0
        self.coeff2 = 0.5

    def get_flux_density(self, frequency: float, time: Optional[datetime] = None) -> float:
        freq_ghz = frequency / 1e9
        log_term = self.coeff1 - self.coeff2 * np.log10(1000 * freq_ghz)
        return 10 ** (-26) * 10 ** log_term

    def get_power(self, antenna_quality: float, frequency: float,
                  time: Optional[datetime] = None) -> float:
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time)
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def validate_parameters(self, parameters: dict) -> bool:
        return parameters.get("frequency", 1) > 0
```

## Структура модуля

```
src/solar_astronomy_calculator/
├── __init__.py                    # публичный API (в т.ч. обратная совместимость)
├── radio_astronomy_calculator.py   # добротность по Солнцу
├── solar_q_cli.py                 # CLI solar-q
│
├── cosmic_sources.py              # 8 космических источников
├── atmospheric_models.py          # модель ITU-R P.676-11
├── flux_calculator.py             # вспомогательные формулы потока/мощности
├── configuration.py               # система конфигурации источников
└── cosmic_q_cli.py                # CLI cosmic-q
```

## Диагностика проблем

**Конфигурация не найдена** — используются встроенные значения по умолчанию, ошибка
не возникает; чтобы явно создать пользовательский файл конфигурации:

```python
from solar_astronomy_calculator.configuration import ConfigurationManager
mgr = ConfigurationManager()
mgr.save_user_config(mgr._create_default_config())
```

**Расхождение с эталонными значениями Кассиопеи А больше 0.01 дБ** — проверьте, что
вызывается `get_power()` без явного `atmospheric_attenuation=0` (иначе атмосферная
поправка не учитывается) и что используется частота именно из таблицы теста.

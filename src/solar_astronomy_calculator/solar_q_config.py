"""
Загрузка YAML-конфигурации для solar-q CLI

Позволяет один раз задать параметры площадки/антенны/атмосферы вместо того,
чтобы передавать их флагами при каждом измерении. Значения из явных флагов
командной строки всегда приоритетнее значений из конфигурации.

Порядок поиска файла конфигурации (первый найденный побеждает):
1. Путь, явно переданный через --config
2. ~/.solar_q_config.yaml (пользовательская конфигурация)
3. ./solar_q_config.yaml (конфигурация проекта/рабочей директории)
4. Конфигурация не найдена -> используются встроенные значения по умолчанию
"""

from pathlib import Path
from typing import Any, Dict, Optional

import yaml

DEFAULT_CONFIG: Dict[str, Any] = {
    "antenna": {
        "diameter": None,  # м; если задан - ширина ДН считается по θ=62·λ/D
        "beam_width_deg": None,  # градусы; используется, если diameter не задан
    },
    "location": {
        "latitude": None,
        "longitude": None,
    },
    "atmosphere": {
        "pressure": 1013.15,  # гПа
        "water_vapor_density": 7.5,  # г/м³
        "temperature": 288.15,  # К
    },
    "measurement": {
        "power_unit": "linear",  # "linear" или "dbm" - единицы P1/P2 по умолчанию,
        # если не переопределены флагом --dbm/--linear
    },
    "storage": {
        "cache_dir": None,  # None = ~/.solar_q_cache
        "history_dir": None,  # None = ~/.solar_q_history
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Рекурсивно объединяет два словаря конфигурации.

    Значения из `override` перекрывают значения из `base`; вложенные словари
    сливаются рекурсивно, а не заменяются целиком.

    Args:
        base: Базовый словарь (например, `DEFAULT_CONFIG`).
        override: Словарь со значениями, имеющими приоритет над `base`.

    Returns:
        Новый словарь — результат слияния `base` и `override`.
    """
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def find_config_path(explicit_path: Optional[str] = None) -> Optional[Path]:
    """Находит файл конфигурации по приоритету поиска.

    Порядок: явный путь -> пользовательский конфиг -> локальный конфиг
    в текущей рабочей директории.

    Args:
        explicit_path: Путь, явно указанный пользователем (например, через
            `--config`).

    Returns:
        Path к найденному файлу конфигурации либо None, если ничего не
        найдено.

    Raises:
        FileNotFoundError: Если `explicit_path` указан, но файл не существует.
    """
    if explicit_path is not None:
        path = Path(explicit_path)
        if not path.exists():
            raise FileNotFoundError(f"Файл конфигурации не найден: {path}")
        return path

    user_config = Path.home() / ".solar_q_config.yaml"
    if user_config.exists():
        return user_config

    local_config = Path.cwd() / "solar_q_config.yaml"
    if local_config.exists():
        return local_config

    return None


def load_config(explicit_path: Optional[str] = None) -> Dict[str, Any]:
    """Загружает конфигурацию solar-q, дополняя её встроенными умолчаниями.

    Args:
        explicit_path: Путь, явно указанный пользователем (например, через
            `--config`).

    Returns:
        Словарь конфигурации (всегда содержит все ключи `DEFAULT_CONFIG`;
        отсутствующие в файле значения берутся из умолчаний).

    Raises:
        FileNotFoundError: Если `explicit_path` указан, но файл не существует
            (пробрасывается из `find_config_path`).
    """
    config_path = find_config_path(explicit_path)

    if config_path is None:
        return dict(DEFAULT_CONFIG)

    with open(config_path, "r", encoding="utf-8") as f:
        user_config = yaml.safe_load(f) or {}

    return _deep_merge(DEFAULT_CONFIG, user_config)

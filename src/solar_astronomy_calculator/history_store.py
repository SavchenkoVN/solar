"""
Общая инфраструктура хранения истории измерений для CLI-инструментов
(`SolarQCLI`, `CosmicQCLI`) - директории кэша/истории на диске и
чтение/запись истории в JSON. Выделено из дублировавшихся реализаций
в solar_q_cli.py и cosmic_q_cli.py.
"""

import json
from typing import Any, Dict, List


class MeasurementHistoryMixin:
    """Миксин с общей логикой директорий кэша и JSON-истории измерений.

    Класс-потребитель должен установить атрибуты `self.cache_dir`,
    `self.history_dir` (оба `pathlib.Path`) и `self.history_file`
    (`pathlib.Path` на конкретный файл истории) до вызова
    `_setup_directories()`.
    """

    def _setup_directories(self) -> None:
        """Создаёт директории кэша и истории измерений, если их ещё нет."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.history_dir.mkdir(parents=True, exist_ok=True)

    def _load_history(self) -> List[Dict[str, Any]]:
        """Загружает историю измерений из файла на диске.

        Returns:
            Список сохранённых измерений. Пустой список, если файл истории
            отсутствует или повреждён (некорректный JSON).
        """
        if self.history_file.exists():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def _save_history(self, history: List[Dict[str, Any]]) -> None:
        """Перезаписывает файл истории измерений на диске.

        Args:
            history: Полный список измерений для сохранения.
        """
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)

    def _add_to_history(self, measurement: Dict[str, Any]) -> None:
        """Добавляет одно измерение в конец истории и сохраняет её на диск.

        Args:
            measurement: Словарь с результатами измерения.
        """
        history = self._load_history()
        history.append(measurement)
        self._save_history(history)

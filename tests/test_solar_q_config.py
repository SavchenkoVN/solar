"""Тесты загрузки конфигурации solar-q (solar_q_config.py)"""

import unittest
import tempfile
from pathlib import Path

from solar_q_config import load_config, find_config_path, DEFAULT_CONFIG


class TestSolarQConfig(unittest.TestCase):
    def test_missing_explicit_path_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_config("__this_file_should_not_exist__.yaml")

    def test_explicit_path_merges_with_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.yaml"
            config_path.write_text(
                "antenna:\n  diameter: 3.7\nlocation:\n  latitude: 10.0\n",
                encoding="utf-8",
            )

            config = load_config(str(config_path))

            # Заданные значения подхватываются
            self.assertEqual(config["antenna"]["diameter"], 3.7)
            self.assertEqual(config["location"]["latitude"], 10.0)

            # Отсутствующие в файле ключи берутся из умолчаний
            self.assertEqual(
                config["atmosphere"]["pressure"],
                DEFAULT_CONFIG["atmosphere"]["pressure"],
            )
            self.assertIsNone(config["location"]["longitude"])

    def test_empty_file_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.yaml"
            config_path.write_text("", encoding="utf-8")

            config = load_config(str(config_path))
            self.assertEqual(config, DEFAULT_CONFIG)

    def test_find_config_path_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.yaml"
            config_path.write_text("antenna: {}\n", encoding="utf-8")

            found = find_config_path(str(config_path))
            self.assertEqual(found, config_path)


if __name__ == "__main__":
    unittest.main()

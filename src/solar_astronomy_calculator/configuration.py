"""
Configuration Management Module

Provides comprehensive configuration system for cosmic source calculator:
- JSON configuration file support
- User vs system configuration handling
- Schema validation
- Default configurations for all cosmic sources
- Dynamic configuration loading and updating
"""

import json
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
import warnings
from datetime import datetime
import copy


class ConfigurationManager:
    """
    Manages configuration loading, validation, and access

    Configuration hierarchy (highest priority first):
    1. User configuration file (~/.cosmic_q_config.json)
    2. System configuration file (system sources_config.json)
    3. Built-in default configurations

    """

    def __init__(
        self,
        user_config_path: Optional[str] = None,
        system_config_path: Optional[str] = None,
    ):
        """
        Initialize configuration manager

        Args:
            user_config_path: Path to user configuration file
            system_config_path: Path to system configuration file
        """
        self.user_config_path = (
            Path(user_config_path)
            if user_config_path
            else Path.home() / ".cosmic_q_config.json"
        )
        self.system_config_path = (
            Path(system_config_path)
            if system_config_path
            else Path(__file__).parent / "sources_config.json"
        )

        self._config_cache = None
        self._last_loaded = None

        # Initialize default configuration
        self.default_config = self._create_default_config()

        # Initialize configuration schema
        self.config_schema = self._create_config_schema()

    def _create_default_config(self) -> Dict[str, Any]:
        """
        Create default configuration for all cosmic sources

        Returns:
            Default configuration dictionary
        """
        return {
            "version": "1.0.0",
            "created": datetime.now().isoformat(),
            "cosmic_sources": {
                "cassiopeia_a": {
                    "name": "Cassiopeia A",
                    "alias": ["cassiopeia", "casa"],
                    "coeff1": 7.256,
                    "coeff2": 1.279,
                    "reference_year": 1980,
                    "temporal_correction": 0.0097,
                    "description": "Supernova remnant with temporal flux decay",
                    "ra": "23h 23m 24s",
                    "dec": "+58° 48\" 54'",
                    "flux_at_1ghz": 2720,  # Jy
                },
                "taurus_a": {
                    "name": "Taurus A (Crab Nebula)",
                    "alias": ["taurus", "taua"],
                    "coeff1": 3.794,
                    "coeff2": 0.278,
                    "description": "Supernova remnant in constellation Taurus",
                    "ra": "05h 34m 32s",
                    "dec": "+22° 00\" 52'",
                    "flux_at_1ghz": 990,  # Jy
                },
                "cygnus_a": {
                    "name": "Cygnus A",
                    "alias": ["cygnus", "cyga"],
                    "coeff1": 7.256,
                    "coeff2": 1.279,
                    "description": "Powerful radio galaxy in constellation Cygnus",
                    "ra": "19h 59m 28s",
                    "dec": "+40° 44\" 02'",
                    "flux_at_1ghz": 15900,  # Jy
                },
                "orion_a": {
                    "name": "Orion A",
                    "alias": ["orion", "oria"],
                    "coeff1": 3.317,
                    "coeff2": 0.204,
                    "description": "Star forming region in constellation Orion",
                    "ra": "05h 35m 14s",
                    "dec": "-05° 23\" 15'",
                    "flux_at_1ghz": 520,  # Jy
                },
                "virgo_a": {
                    "name": "Virgo A",
                    "alias": ["virgo", "vira"],
                    "coeff1": 6.541,
                    "coeff2": 1.289,
                    "description": "Radio galaxy in Virgo cluster",
                    "ra": "12h 30m 49s",
                    "dec": "+12° 23\" 28'",
                    "flux_at_1ghz": 93.4,  # Jy
                },
                "omega_a": {
                    "name": "Omega A",
                    "alias": ["omega", "omea"],
                    "coeff1": 4.056,
                    "coeff2": 0.378,
                    "description": "Supernova remnant in constellation Ophiuchus",
                    "ra": "17h 27m 18s",
                    "dec": "-21° 27\" 10'",
                    "flux_at_1ghz": 180,  # Jy
                },
                "sun": {
                    "name": "Sun",
                    "alias": ["sol"],
                    "description": "Solar radio flux (variable)",
                    "type": "variable",
                    "reference": "NOAA solar radio flux data",
                },
                "moon": {
                    "name": "Moon",
                    "alias": ["luna"],
                    "description": "Lunar thermal emission",
                    "type": "thermal",
                    "temperature": 230,  # Kelvin
                    "angular_diameter": 0.5,  # degrees
                },
            },
            "atmospheric": {
                "default": {
                    "pressure": 1013.15,  # hPa
                    "water_vapor_density": 7.5,  # g/m³
                    "temperature": 288.15,  # Kelvin
                },
                "high_humidity": {
                    "pressure": 1013.15,
                    "water_vapor_density": 15.0,
                    "temperature": 298.15,
                },
                "high_altitude": {
                    "pressure": 600.0,
                    "water_vapor_density": 2.0,
                    "temperature": 250.0,
                },
            },
            "antenna": {
                "default_beam_width": 0.7,  # degrees
                "diameter_12m": {
                    "beam_width": 0.55,
                    "description": "12-meter diameter antenna",
                },
                "diameter_25m": {
                    "beam_width": 0.3,
                    "description": "25-meter diameter antenna",
                },
            },
            "calculation": {
                "default_elevation_angle": 22.0,  # degrees
                "default_frequency": 20e9,  # 20 GHz
                "cache_timeout_minutes": 60,
                "max_calculation_time_ms": 1.0,  # performance target
            },
            "units": {
                "frequency": "Hz",
                "flux_density": "W/m²/Hz",
                "power": "dB",
                "temperature": "K",
                "angle": "degrees",
            },
        }

    def _create_config_schema(self) -> Dict[str, Any]:
        """
        Create configuration validation schema

        Returns:
            Configuration validation schema
        """
        return {
            "required_sections": [
                "cosmic_sources",
                "atmospheric",
                "antenna",
                "calculation",
            ],
            "cosmic_source_schema": {
                "required_fields": ["name", "description"],
                "optional_fields": [
                    "alias",
                    "coeff1",
                    "coeff2",
                    "reference_year",
                    "temporal_correction",
                    "ra",
                    "dec",
                    "flux_at_1ghz",
                ],
                "types": {
                    "coeff1": (int, float),
                    "coeff2": (int, float),
                    "reference_year": (int, float),
                    "temporal_correction": (int, float),
                    "flux_at_1ghz": (int, float),
                },
            },
            "atmospheric_schema": {
                "required_fields": ["pressure", "water_vapor_density", "temperature"],
                "types": {
                    "pressure": (int, float),
                    "water_vapor_density": (int, float),
                    "temperature": (int, float),
                },
            },
        }

    def load_configuration(self) -> Dict[str, Any]:
        """
        Load configuration from files with priority hierarchy

        Priority: user config > system config > defaults

        Returns:
            Merged configuration dictionary
        """
        # Start with default configuration
        config = copy.deepcopy(self.default_config)

        # Load system configuration
        if self.system_config_path.exists():
            try:
                with open(self.system_config_path, "r", encoding="utf-8") as f:
                    system_config = json.load(f)
                config = self._merge_configurations(config, system_config)
            except (json.JSONDecodeError, IOError) as e:
                warnings.warn(f"Failed to load system config: {e}")

        # Load user configuration (highest priority)
        if self.user_config_path.exists():
            try:
                with open(self.user_config_path, "r", encoding="utf-8") as f:
                    user_config = json.load(f)
                config = self._merge_configurations(config, user_config)
            except (json.JSONDecodeError, IOError) as e:
                warnings.warn(f"Failed to load user config: {e}")

        self._config_cache = config
        self._last_loaded = datetime.now()

        return config

    def _merge_configurations(self, base: Dict, override: Dict) -> Dict:
        """
        Merge override configuration into base configuration

        Args:
            base: Base configuration dictionary
            override: Override configuration dictionary

        Returns:
            Merged configuration
        """
        result = copy.deepcopy(base)

        for key, value in override.items():
            if (
                key in result
                and isinstance(result[key], dict)
                and isinstance(value, dict)
            ):
                result[key] = self._merge_configurations(result[key], value)
            else:
                result[key] = copy.deepcopy(value)

        return result

    def validate_configuration(self, config: Optional[Dict] = None) -> bool:
        """
        Validate configuration against schema

        Args:
            config: Configuration to validate (uses loaded config if None)

        Returns:
            True if configuration is valid
        """
        if config is None:
            config = self.load_configuration()

        # Check required sections
        for section in self.config_schema["required_sections"]:
            if section not in config:
                warnings.warn(f"Missing required section: {section}")
                return False

        # Validate cosmic sources
        if "cosmic_sources" in config:
            for source_name, source_config in config["cosmic_sources"].items():
                if not self._validate_cosmic_source(source_name, source_config):
                    return False

        return True

    def _validate_cosmic_source(self, name: str, config: Dict) -> bool:
        """
        Validate individual cosmic source configuration

        Args:
            name: Source name
            config: Source configuration dictionary

        Returns:
            True if source configuration is valid
        """
        schema = self.config_schema["cosmic_source_schema"]

        # Check required fields
        for field in schema["required_fields"]:
            if field not in config:
                warnings.warn(f"Source '{name}' missing required field: {field}")
                return False

        # Check types for numeric fields
        for field, valid_types in schema["types"].items():
            if field in config and not isinstance(config[field], valid_types):
                warnings.warn(f"Source '{name}' field '{field}' has invalid type")
                return False

        return True

    def get_source_config(self, source_name: str) -> Optional[Dict[str, Any]]:
        """
        Get configuration for specific cosmic source

        Args:
            source_name: Name of cosmic source

        Returns:
            Source configuration or None if not found
        """
        config = self.load_configuration()

        # Try exact match first
        if source_name in config["cosmic_sources"]:
            return config["cosmic_sources"][source_name]

        # Try aliases
        for name, source_config in config["cosmic_sources"].items():
            aliases = source_config.get("alias", [])
            if source_name.lower() in [alias.lower() for alias in aliases]:
                return source_config

        # Try lowercase match
        source_name_lower = source_name.lower()
        if source_name_lower in config["cosmic_sources"]:
            return config["cosmic_sources"][source_name_lower]

        return None

    def get_atmospheric_config(
        self, profile: str = "default"
    ) -> Optional[Dict[str, float]]:
        """
        Get atmospheric configuration profile

        Args:
            profile: Atmospheric profile name

        Returns:
            Atmospheric configuration or None if not found
        """
        config = self.load_configuration()

        if profile in config["atmospheric"]:
            return config["atmospheric"][profile]

        return None

    def get_antenna_config(
        self, antenna_spec: str = "default"
    ) -> Optional[Dict[str, Any]]:
        """
        Get antenna configuration

        Args:
            antenna_spec: Antenna specification

        Returns:
            Antenna configuration or None if not found
        """
        config = self.load_configuration()

        if antenna_spec in config["antenna"]:
            return config["antenna"][antenna_spec]

        return None

    def get_calculation_config(self) -> Dict[str, Any]:
        """
        Get calculation settings

        Returns:
            Calculation configuration dictionary
        """
        config = self.load_configuration()
        return config["calculation"]

    def list_available_sources(self) -> List[str]:
        """
        List all available cosmic sources

        Returns:
            List of source names
        """
        config = self.load_configuration()
        return list(config["cosmic_sources"].keys())

    def list_source_aliases(self, source_name: str) -> List[str]:
        """
        List aliases for a specific source

        Args:
            source_name: Name of cosmic source

        Returns:
            List of aliases
        """
        source_config = self.get_source_config(source_name)
        if source_config:
            return source_config.get("alias", [])
        return []

    def save_user_config(self, config: Dict[str, Any]) -> bool:
        """
        Save user configuration to file

        Args:
            config: Configuration dictionary to save

        Returns:
            True if save was successful
        """
        try:
            # Validate before saving
            if not self.validate_configuration(config):
                warnings.warn("Configuration validation failed, attempting save anyway")

            # Create parent directory if needed
            self.user_config_path.parent.mkdir(parents=True, exist_ok=True)

            # Save configuration
            with open(self.user_config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)

            # Clear cache to force reload
            self._config_cache = None

            return True

        except (IOError, TypeError) as e:
            warnings.warn(f"Failed to save user config: {e}")
            return False

    def export_config_file(self, export_path: str) -> bool:
        """
        Export current configuration to JSON file

        Args:
            export_path: Path to export configuration

        Returns:
            True if export was successful
        """
        try:
            config = self.load_configuration()

            export_file = Path(export_path)
            export_file.parent.mkdir(parents=True, exist_ok=True)

            with open(export_file, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)

            return True

        except (IOError, TypeError) as e:
            warnings.warn(f"Failed to export config: {e}")
            return False

    def import_config_file(self, import_path: str) -> bool:
        """
        Import configuration from JSON file

        Args:
            import_path: Path to import configuration from

        Returns:
            True if import was successful
        """
        try:
            import_file = Path(import_path)

            if not import_file.exists():
                warnings.warn(f"Import file not found: {import_path}")
                return False

            with open(import_file, "r", encoding="utf-8") as f:
                imported_config = json.load(f)

            # Validate imported configuration
            if not self.validate_configuration(imported_config):
                warnings.warn("Imported configuration validation failed")
                return False

            # Save as user configuration
            return self.save_user_config(imported_config)

        except (json.JSONDecodeError, IOError) as e:
            warnings.warn(f"Failed to import config: {e}")
            return False

    def print_config_summary(self) -> str:
        """
        Generate summary of current configuration

        Returns:
            Configuration summary string
        """
        config = self.load_configuration()

        summary = ["=== Cosmic Source Configuration Summary ==="]
        summary.append(f"Configuration loaded at: {self._last_loaded}")
        summary.append(f"Total sources available: {len(config['cosmic_sources'])}")
        summary.append("")

        summary.append("Cosmic Sources:")
        for name, source_config in config["cosmic_sources"].items():
            summary.append(f"  - {name}: {source_config['name']}")
            if "alias" in source_config:
                summary.append(f"    Aliases: {', '.join(source_config['alias'])}")

        summary.append("")
        summary.append(
            f"Default atmospheric profile: {list(config['atmospheric'].keys())[0]}"
        )
        summary.append(f"Default antenna: {list(config['antenna'].keys())[0]}")

        return "\\n".join(summary)


# Global configuration manager instance
_global_config_manager = None


def get_configuration_manager() -> ConfigurationManager:
    """
    Get global configuration manager instance

    Returns:
        ConfigurationManager instance
    """
    global _global_config_manager

    if _global_config_manager is None:
        _global_config_manager = ConfigurationManager()

    return _global_config_manager


def reload_configuration() -> Dict[str, Any]:
    """
    Force reload of configuration

    Returns:
        Reloaded configuration
    """
    manager = get_configuration_manager()
    manager._config_cache = None
    return manager.load_configuration()


def validate_config_file(config_path: str) -> bool:
    """
    Validate external configuration file

    Args:
        config_path: Path to configuration file

    Returns:
        True if configuration file is valid
    """
    try:
        manager = ConfigurationManager()

        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

        return manager.validate_configuration(config)

    except (json.JSONDecodeError, IOError) as e:
        warnings.warn(f"Configuration file validation failed: {e}")
        return False

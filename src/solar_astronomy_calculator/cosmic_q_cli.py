#!/usr/bin/env python3
"""
Cosmic Q CLI - Extended functionality for cosmic radio source measurements

Builds on existing solar-q functionality with new cosmic source support:
- All existing solar-q commands work exactly as before
- New cosmic-q command for cosmic radio sources
- Configuration management for source parameters
- Extended measurement capabilities

Backward compatibility maintained:
- All existing imports work as before
- All existing solar-q commands unchanged
- Solar calculations use existing solar_q_cli functionality
"""

import argparse
import json
import csv
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, Any
import numpy as np


class CosmicQCLI:
    """
    Cosmic Radio Source Q Measurement CLI

    Extends SolarQCLI with cosmic source capabilities while maintaining
    full backward compatibility with existing solar-q functionality.
    """

    def __init__(self, cache_dir: str = None, history_dir: str = None):
        """
        Initialize Cosmic Q CLI

        Args:
            cache_dir: Directory for caching calculations
            history_dir: Directory for measurement history
        """
        self.cache_dir = (
            Path(cache_dir) if cache_dir else Path.home() / ".cosmic_q_cache"
        )
        self.history_dir = (
            Path(history_dir) if history_dir else Path.home() / ".cosmic_q_history"
        )
        self.history_file = self.history_dir / "cosmic_measurements.json"

        self._setup_directories()

        # Import cosmic source modules
        try:
            from .cosmic_sources import create_cosmic_source
            from .flux_calculator import create_flux_calculator

            self.create_cosmic_source = create_cosmic_source
            self.flux_calculator = create_flux_calculator()
        except ImportError as e:
            print(f"Warning: Cosmic source modules not available: {e}")
            self.create_cosmic_source = None
            self.flux_calculator = None

        # Import configuration manager
        try:
            from .configuration import get_configuration_manager

            self.config_manager = get_configuration_manager()
        except ImportError as e:
            print(f"Warning: Configuration manager not available: {e}")
            self.config_manager = None

        # Import existing solar CLI for backward compatibility
        self.solar_cli = None
        try:
            from .solar_q_cli import SolarQCLI

            self.solar_cli = SolarQCLI(
                cache_dir=str(self.cache_dir), history_dir=str(self.history_dir)
            )
        except ImportError:
            print("Warning: Solar Q CLI not available for backward compatibility")

    def _setup_directories(self):
        """Setup cache and history directories"""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.history_dir.mkdir(parents=True, exist_ok=True)

    def _load_history(self) -> List[Dict[str, Any]]:
        """Load measurement history"""
        if self.history_file.exists():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def _save_history(self, history: List[Dict[str, Any]]):
        """Save measurement history"""
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)

    def _add_to_history(self, measurement: Dict[str, Any]):
        """Add measurement to history"""
        history = self._load_history()
        history.append(measurement)
        self._save_history(history)

    def calculate_cosmic_power(
        self,
        source_name: str,
        frequency: float,
        quality_dB: float,
        time: Optional[datetime] = None,
        include_atmospheric: bool = False,
        elevation_angle: float = 22.0,
        antenna_diameter: float = 2.4,
    ) -> Dict[str, Any]:
        """
        Calculate received power from cosmic radio source

        Args:
            source_name: Name of cosmic source
            frequency: Frequency in MHz
            quality_dB: Antenna quality factor Q in dB/K
            time: Optional time for temporal calculations
            include_atmospheric: Include atmospheric attenuation correction
            elevation_angle: Elevation angle in degrees (for atmospheric calculations)
            antenna_diameter: Antenna diameter in meters (for angular corrections)

        Returns:
            Measurement result dictionary
        """
        try:
            # Input validation
            if frequency <= 0:
                return {
                    "success": False,
                    "error": f"Invalid frequency: {frequency} MHz",
                    "suggestion": "Frequency must be positive",
                }

            if quality_dB <= 0:
                return {
                    "success": False,
                    "error": f"Invalid quality factor: {quality_dB} dB/K",
                    "suggestion": "Quality factor must be positive",
                }

            # Convert frequency from MHz to Hz
            frequency_hz = frequency * 1e6

            # Create cosmic source
            try:
                source = self.create_cosmic_source(
                    source_name, cache_dir=str(self.cache_dir)
                )
            except ValueError as e:
                available = ", ".join(self.config_manager.list_available_sources())
                return {
                    "success": False,
                    "error": str(e),
                    "suggestion": f"Available sources: {available}",
                }

            # Validate parameters
            parameters = {
                "frequency": frequency_hz,
                "antenna_quality": quality_dB,
                "time": time,
            }

            if not source.validate_parameters(parameters):
                return {
                    "success": False,
                    "error": "Invalid parameters for source calculations",
                    "suggestion": "Check input parameters",
                }

            # Calculate atmospheric attenuation if requested
            atmospheric_attenuation = 0.0
            if include_atmospheric:
                try:
                    if self.atmospheric_model_available:
                        # Hybrid approach: Use appropriate model based on frequency
                        frequency_ghz = frequency / 1000.0  # Convert MHz to GHz

                        # Frequency threshold for model selection
                        # Below 10 GHz: Use simplified model for low frequencies
                        # Above 10 GHz: Use full ITU-R P.676-11 model

                        if frequency_ghz < 10.0:
                            # Use simplified model for low frequencies (as in Flux.ipynb)
                            p = 1013.15  # Pressure in hPa
                            rho = 7.5  # Water vapor density in g/m^3
                            T = 288.15  # Temperature in Kelvin

                            e = (
                                rho * T / 216.7
                            )  # Partial pressure of water vapor in hPa
                            theta = 300.0 / T  # Temperature ratio

                            # Simplified oxygen model from Flux.ipynb
                            d = 5.6 * 10 ** (-4) * (p + e) * theta**0.8
                            Nd = (
                                frequency_ghz
                                * p
                                * theta**2
                                * (
                                    6.14
                                    * 10 ** (-5)
                                    / (d * (1 + (frequency_ghz / d) ** 2))
                                    + (1.4 * 10 ** (-12) * p * theta**1.5)
                                    / (1 + 1.9 * 10 ** (-5) * frequency_ghz**1.5)
                                )
                            )
                            gamma_kw = 0.1820 * Nd * frequency_ghz  # dB/km

                            # Apply path length correction: attenuation * path_length / sin(elevation)
                            path_length = 10.0  # km
                            elevation_rad = np.radians(elevation_angle)
                            atmospheric_attenuation = (gamma_kw * path_length) / np.sin(
                                elevation_rad
                            )
                        else:
                            # Use full ITU-R P.676-11 model for high frequencies
                            frequency_hz = frequency * 1e6  # Convert MHz to Hz

                            atmospheric_attenuation = self.atmospheric_model.get_path_attenuation(
                                frequency_hz,
                                elevation_angle_deg=elevation_angle,
                                path_length_km=10.0,  # Standard path length from Flux.ipynb
                            )
                    else:
                        # Fallback to simplified model if atmospheric model not available
                        print("Warning: Using simplified atmospheric attenuation model")
                        p = 1013.15  # Pressure in hPa
                        rho = 7.5  # Water vapor density in g/m^3
                        T = 288.15  # Temperature in Kelvin

                        e = rho * T / 216.7  # Partial pressure of water vapor in hPa
                        theta = 300.0 / T  # Temperature ratio

                        frequency_ghz = frequency / 1000.0  # Convert MHz to GHz

                        # Simplified oxygen model
                        d = 5.6 * 10 ** (-4) * (p + e) * theta**0.8
                        Nd = (
                            frequency_ghz
                            * p
                            * theta**2
                            * (
                                6.14 * 10 ** (-5) / (d * (1 + (frequency_ghz / d) ** 2))
                                + (1.4 * 10 ** (-12) * p * theta**1.5)
                                / (1 + 1.9 * 10 ** (-5) * frequency_ghz**1.5)
                            )
                        )
                        gamma_kw = 0.1820 * Nd * frequency_ghz  # dB/km

                        # Apply path length correction: attenuation * path_length / sin(elevation)
                        path_length = 10.0  # km
                        elevation_rad = np.radians(elevation_angle)
                        atmospheric_attenuation = (gamma_kw * path_length) / np.sin(
                            elevation_rad
                        )
                except Exception as ex:
                    print(f"Warning: Atmospheric attenuation calculation failed: {ex}")
                    atmospheric_attenuation = 0.0

            # Perform calculations
            flux_density = source.get_flux_density(frequency_hz, time, antenna_diameter)
            power_dB = source.get_power(
                quality_dB,
                frequency_hz,
                time,
                atmospheric_attenuation,
                antenna_diameter,
            )
            wavelength = self.flux_calculator.calculate_wavelength(frequency_hz)

            # Get source configuration
            source_config = self.config_manager.get_source_config(source_name)

            measurement = {
                "timestamp": datetime.now().isoformat(),
                "source_name": source_name,
                "source_display": source_config["name"]
                if source_config
                else source_name,
                "frequency_mhz": frequency,
                "frequency_hz": frequency_hz,
                "wavelength_m": wavelength,
                "quality_dB": quality_dB,
                "flux_density_W_per_m2_Hz": flux_density,
                "power_dB": power_dB,
                "time": time.isoformat() if time else None,
                "atmospheric_attenuation_dB": atmospheric_attenuation,
                "elevation_angle_deg": elevation_angle,
                "antenna_diameter_m": antenna_diameter,
                "source_info": source_config,
            }

            return {"success": True, "measurement": measurement, "power_dB": power_dB}

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check input parameters and try again",
            }

    def calculate_cassiopeia_test_cases(self) -> Dict[str, Dict]:
        """
        Calculate standard Cassiopeia A test cases

        Test cases for 12m diameter (Кассиопея) antenna:
        1. f=637.5MHz, Q=16.92dB/K → 2.48dB
        2. f=1022.5MHz, Q=19.02dB/K → 1.28dB
        3. f=2250MHz, Q=24.6dB/K → 0.58dB

        Returns:
            Dictionary of test case results
        """
        test_cases = [
            {"freq_mhz": 637.5, "quality_dB": 16.92, "expected_dB": 2.48},
            {"freq_mhz": 1022.5, "quality_dB": 19.02, "expected_dB": 1.28},
            {"freq_mhz": 2250.0, "quality_dB": 24.6, "expected_dB": 0.58},
        ]

        results = {}

        for i, test_case in enumerate(test_cases, 1):
            result = self.calculate_cosmic_power(
                source_name="cassiopeia_a",
                frequency=test_case["freq_mhz"],
                quality_dB=test_case["quality_dB"],
                include_atmospheric=True,
                elevation_angle=22.0,
                antenna_diameter=12.0,
            )

            test_key = f"test_case_{i}"
            results[test_key] = {
                "frequency_mhz": test_case["freq_mhz"],
                "quality_dB": test_case["quality_dB"],
                "expected_dB": test_case["expected_dB"],
                "calculated_dB": result.get("power_dB") if result["success"] else None,
                "difference_dB": abs(result.get("power_dB") - test_case["expected_dB"])
                if result["success"]
                else None,
                "passed": False,
                "success": result["success"],
                "error": result.get("error") if not result["success"] else None,
                "atmospheric_attenuation_dB": result.get("measurement", {}).get(
                    "atmospheric_attenuation_dB"
                )
                if result["success"]
                else None,
            }

            # Check if within ±0.01dB tolerance
            if result["success"]:
                tolerance = 0.01
                results[test_key]["passed"] = (
                    abs(results[test_key]["difference_dB"]) <= tolerance
                )

        return results

    def display_cosmic_measurement(self, result: Dict[str, Any]):
        """Display cosmic source measurement result"""
        if not result["success"]:
            print(f"\\n{'=' * 50}")
            print(f"COSMIC SOURCE MEASUREMENT ERROR")
            print(f"{'=' * 50}")
            print(f"Error: {result['error']}")
            if result.get("suggestion"):
                print(f"Suggestion: {result['suggestion']}")
            print(f"{'=' * 50}\\n")
            return

        measurement = result["measurement"]

        print(f"\\n{'=' * 60}")
        print(f"COSMIC RADIO SOURCE MEASUREMENT RESULT")
        print(f"{'=' * 60}")
        print(f"Timestamp: {measurement['timestamp']}")
        print(f"Source: {measurement['source_display']}")
        print(
            f"Frequency: {measurement['frequency_mhz']:.3f} MHz ({measurement['frequency_hz'] / 1e9:.3f} GHz)"
        )
        print(f"Wavelength: {measurement['wavelength_m']:.3f} m")
        print(f"Antenna Quality Q: {measurement['quality_dB']:.2f} dB/K")
        print(f"{'=' * 60}")
        print(f"FLUX DENSITY: {measurement['flux_density_W_per_m2_Hz']:.2e} W/m²/Hz")
        print(f"RECEIVED POWER: {measurement['power_dB']:.2f} dB")
        print(f"{'=' * 60}")

    def display_cassiopeia_test_results(self, results: Dict[str, Dict]):
        """Display Cassiopeia A test case results"""
        print(f"\\n{'=' * 70}")
        print(f"CASSIOPEIA A VALIDATION TEST RESULTS")
        print(f"{'=' * 70}")

        for test_key, test_data in results.items():
            print(f"\\n{test_key.replace('_', ' ').title()}:")
            print(f"  Frequency: {test_data['frequency_mhz']:.1f} MHz")
            print(f"  Quality Q: {test_data['quality_dB']:.2f} dB/K")
            print(f"  Expected Power: {test_data['expected_dB']:.2f} dB")
            print(f"  Calculated Power: {test_data['calculated_dB']:.2f} dB")
            print(f"  Difference: {test_data['difference_dB']:.3f} dB")

            if test_data["passed"]:
                print(f"  Status: ✓ PASSED (within ±0.01dB tolerance)")
            else:
                print(f"  Status: ✗ FAILED (exceeds ±0.01dB tolerance)")

            if not test_data["success"]:
                print(f"  Error: {test_data['error']}")

        # Summary
        total_tests = len(results)
        passed_tests = sum(1 for test in results.values() if test["passed"])
        passed_ratio = (passed_tests / total_tests * 100) if total_tests > 0 else 0

        print(f"\\n{'=' * 70}")
        print(
            f"SUMMARY: {passed_tests}/{total_tests} tests passed ({passed_ratio:.0f}%)"
        )
        print(f"{'=' * 70}\\n")

    def list_available_sources(self):
        """Display all available cosmic sources"""
        sources = self.config_manager.list_available_sources()

        print(f"\\n{'=' * 60}")
        print(f"AVAILABLE COSMIC RADIO SOURCES")
        print(f"{'=' * 60}")

        for source_name in sources:
            source_config = self.config_manager.get_source_config(source_name)
            if source_config:
                print(f"\\n{source_name}:")
                print(f"  Name: {source_config['name']}")
                if "alias" in source_config:
                    aliases = ", ".join(source_config["alias"])
                    print(f"  Aliases: {aliases}")
                if "description" in source_config:
                    print(f"  Description: {source_config['description']}")

        print(f"\\n{'=' * 60}\\n")

    def display_config_info(self, config_name: str = None):
        """Display configuration information"""
        if config_name:
            config_data = self.config_manager.get_source_config(config_name)
            if config_data:
                print(f"\\n{'=' * 60}")
                print(f"CONFIGURATION: {config_data['name']}")
                print(f"{'=' * 60}")
                for key, value in config_data.items():
                    if key != "name":
                        print(f"{key}: {value}")
                print(f"{'=' * 60}\\n")
            else:
                print(f"\\nConfiguration not found for: {config_name}")
        else:
            summary = self.config_manager.print_config_summary()
            print(f"\\n{summary}\\n")

    def validate_config_file(self, config_path: str):
        """Validate external configuration file"""
        print(f"\\n{'=' * 50}")
        print(f"VALIDATING CONFIGURATION FILE")
        print(f"{'=' * 50}")
        print(f"File: {config_path}")

        from configuration import validate_config_file

        is_valid = validate_config_file(config_path)

        if is_valid:
            print(f"Status: ✓ VALID")
        else:
            print(f"Status: ✗ INVALID")

        print(f"{'=' * 50}\\n")

        return is_valid


def main():
    """Main entry point for cosmic-q CLI"""
    parser = argparse.ArgumentParser(
        description="Cosmic Q Measurement CLI - Extended solar-q with cosmic radio sources",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Measure Cassiopeia A power
  cosmic-q measure --source cassiopeia --freq 637.5 --quality 16.92
  
  # Measure Taurus A at multiple frequencies  
  cosmic-q measure --source taurus --freq 1022.5 --quality 19.02
  
  # Run Cassiopeia A validation tests
  cosmic-q test cassiopeia
  
  # List all available sources
  cosmic-q source list
  
  # Show configuration for specific source
  cosmic-q config show cassiopeia
  
  # Validate configuration file
  cosmic-q config validate sources_config.json
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Measure command
    measure_parser = subparsers.add_parser(
        "measure", help="Perform cosmic source power measurement"
    )
    measure_parser.add_argument(
        "--source",
        type=str,
        required=True,
        help="Cosmic source name (cassiopeia, taurus, cygnus, etc.)",
    )
    measure_parser.add_argument(
        "--freq", type=float, required=True, help="Frequency in MHz"
    )
    measure_parser.add_argument(
        "--quality", type=float, required=True, help="Antenna quality factor Q in dB/K"
    )
    measure_parser.add_argument(
        "--save", action="store_true", help="Save measurement to history"
    )

    # Test command
    test_parser = subparsers.add_parser("test", help="Run validation tests")
    test_parser.add_argument(
        "test_type", type=str, choices=["cassiopeia"], help="Type of test to run"
    )

    # Source command
    source_parser = subparsers.add_parser("source", help="Source information commands")
    source_subparsers = source_parser.add_subparsers(
        dest="source_command", help="Source commands"
    )

    list_parser = source_subparsers.add_parser(
        "list", help="List all available sources"
    )

    # Config command
    config_parser = subparsers.add_parser("config", help="Configuration management")
    config_subparsers = config_parser.add_subparsers(
        dest="config_command", help="Config commands"
    )

    config_list_parser = config_subparsers.add_parser("list", help="List configuration")
    config_show_parser = config_subparsers.add_parser(
        "show", help="Show source configuration"
    )
    config_show_parser.add_argument("source", type=str, help="Source name")
    config_validate_parser = config_subparsers.add_parser(
        "validate", help="Validate configuration file"
    )
    config_validate_parser.add_argument(
        "config_file", type=str, help="Configuration file path"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    cli = CosmicQCLI()

    try:
        if args.command == "measure":
            result = cli.calculate_cosmic_power(
                source_name=args.source, frequency=args.freq, quality_dB=args.quality
            )

            cli.display_cosmic_measurement(result)

            if result["success"] and args.save:
                cli._add_to_history(result["measurement"])
                print("Measurement saved to history")

        elif args.command == "test":
            if args.test_type == "cassiopeia":
                results = cli.calculate_cassiopeia_test_cases()
                cli.display_cassiopeia_test_results(results)

        elif args.command == "source":
            if args.source_command == "list":
                cli.list_available_sources()

        elif args.command == "config":
            if args.config_command == "list":
                cli.display_config_info()
            elif args.config_command == "show":
                cli.display_config_info(args.source)
            elif args.config_command == "validate":
                cli.validate_config_file(args.config_file)

    except KeyboardInterrupt:
        print("\\nOperation interrupted")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

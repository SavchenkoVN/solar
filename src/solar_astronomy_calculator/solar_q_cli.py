#!/usr/bin/env python3
import argparse
import json
import csv
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, Any
import numpy as np

from .radio_astronomy_calculator import RadioAstronomyCalculator
from .solar_q_config import load_config


class SolarQCLI:
    def __init__(
        self,
        cache_dir: str = None,
        history_dir: str = None,
        config_path: str = None,
    ):
        self.config = load_config(config_path)
        storage_cfg = self.config["storage"]

        self.cache_dir = Path(
            cache_dir or storage_cfg.get("cache_dir") or Path.home() / ".solar_q_cache"
        )
        self.history_dir = Path(
            history_dir
            or storage_cfg.get("history_dir")
            or Path.home() / ".solar_q_history"
        )
        self.history_file = self.history_dir / "measurements.json"

        self._setup_directories()

        atmosphere_cfg = self.config["atmosphere"]
        self.calculator = RadioAstronomyCalculator(
            cache_dir=str(self.cache_dir),
            pressure=atmosphere_cfg["pressure"],
            water_vapor_density=atmosphere_cfg["water_vapor_density"],
            temperature=atmosphere_cfg["temperature"],
        )
        self.sun_position_available = True

        if self.calculator.sun_calculator is None:
            self.sun_position_available = False
            print("Warning: Automatic sun position calculation is not available")
            print("        Use manual elevation angle with --elevation parameter")

    def _get_system_time_utc(self) -> datetime:
        return datetime.utcnow()

    def _setup_directories(self):
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.history_dir.mkdir(parents=True, exist_ok=True)

    def _load_history(self) -> List[Dict[str, Any]]:
        if self.history_file.exists():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def _save_history(self, history: List[Dict[str, Any]]):
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)

    def _add_to_history(self, measurement: Dict[str, Any]):
        history = self._load_history()
        history.append(measurement)
        self._save_history(history)

    def average_quality(self, last_n: Optional[int] = None) -> Dict[str, Any]:
        """
        Среднее арифметическое Q по сохранённым измерениям (формула 7 методики):
        Q = (1/n) * sum(Qi)
        """
        history = self._load_history()
        if last_n:
            history = history[-last_n:]

        q_values = [m["q_value"] for m in history if "q_value" in m]
        if not q_values:
            return {"success": False, "error": "No measurements in history"}

        q_mean = float(np.mean(q_values))
        q_std = float(np.std(q_values)) if len(q_values) > 1 else 0.0

        return {
            "success": True,
            "n": len(q_values),
            "q_mean": q_mean,
            "q_std": q_std,
            "q_values": q_values,
        }

    def calculate_q(
        self,
        freq: float,
        p1: float,
        p2: float,
        location: Optional[Dict[str, float]] = None,
        elevation_angle: Optional[float] = None,
        beam_width: Optional[float] = None,
        antenna_diameter: Optional[float] = None,
        manual_fluxes: Optional[tuple] = None,
        power_unit: str = "linear",
    ) -> Dict[str, Any]:
        try:
            # Значения по умолчанию из конфигурации (используются только если
            # соответствующий параметр не передан явно вызывающим кодом/флагом)
            if beam_width is None and antenna_diameter is None:
                antenna_cfg = self.config["antenna"]
                antenna_diameter = antenna_cfg.get("diameter")
                if antenna_diameter is None:
                    beam_width = antenna_cfg.get("beam_width_deg")

            if location is None and elevation_angle is None:
                location_cfg = self.config["location"]
                if (
                    location_cfg.get("latitude") is not None
                    and location_cfg.get("longitude") is not None
                ):
                    location = {
                        "latitude": location_cfg["latitude"],
                        "longitude": location_cfg["longitude"],
                    }

            # Показания маркера анализатора спектра обычно снимаются в дБм -
            # переводим в линейные единицы до дальнейшей обработки (используется
            # только отношение P2/P1, поэтому абсолютная калибровка не нужна)
            if power_unit == "dbm":
                p1 = 10 ** (p1 / 10)
                p2 = 10 ** (p2 / 10)

            # Input validation
            if p1 <= 0:
                return {
                    "success": False,
                    "error": "Invalid P1 value: must be greater than 0",
                    "suggestion": "Check your noise power measurement (P1) and ensure it's a positive value",
                }

            if p2 <= 0:
                return {
                    "success": False,
                    "error": "Invalid P2 value: must be greater than 0",
                    "suggestion": "Check your sun+noise power measurement (P2) and ensure it's a positive value",
                }

            if freq <= 1.0 or freq > 100.0:
                return {
                    "success": False,
                    "error": f"Invalid frequency: {freq} GHz",
                    "suggestion": "Frequency should be between 1.0 and 100.0 GHz for optimal accuracy",
                }

            if elevation_angle is not None and elevation_angle <= 0:
                return {
                    "success": False,
                    "error": f"Invalid elevation angle: {elevation_angle} degrees",
                    "suggestion": "Elevation angle must be greater than 0 degrees (sun above horizon)",
                }

            if beam_width is not None and beam_width <= 0:
                return {
                    "success": False,
                    "error": f"Invalid beam width: {beam_width} degrees",
                    "suggestion": "Beam width must be a positive value",
                }

            if antenna_diameter is not None and antenna_diameter <= 0:
                return {
                    "success": False,
                    "error": f"Invalid antenna diameter: {antenna_diameter} m",
                    "suggestion": "Antenna diameter must be a positive value",
                }

            if beam_width is None and antenna_diameter is None:
                beam_width = 0.7

            input_freq = freq * 1e9

            # Ширина ДН для отображения/истории: если задан диаметр, а не ширина
            # напрямую - считаем её по формуле θ = K·λ/D для данной частоты
            if beam_width is None:
                beam_width_deg = float(
                    self.calculator.calculate_beam_width(input_freq, antenna_diameter)
                )
            else:
                beam_width_deg = beam_width

            if location and not elevation_angle:
                if not self.sun_position_available:
                    return {
                        "success": False,
                        "error": "Automatic sun position calculation is not available",
                        "suggestion": "Use manual elevation angle with --elevation parameter",
                    }

                try:
                    elevation_angle = self.calculator.sun_calculator.get_sun_elevation(
                        latitude=location["latitude"], longitude=location["longitude"]
                    )

                    if elevation_angle <= 0:
                        return {
                            "success": False,
                            "error": "Sun is below horizon",
                            "sun_elevation": elevation_angle,
                            "suggestion": "Measure during daylight hours or specify elevation angle manually",
                        }
                except Exception as e:
                    pass

            q_value = self.calculator.calculate_system_quality(
                p2=p2,
                p1=p1,
                freq=input_freq,
                beam_width=beam_width,
                antenna_diameter=antenna_diameter,
                elevation_angle=elevation_angle,
                latitude=location["latitude"] if location else None,
                longitude=location["longitude"] if location else None,
            )

            measurement = {
                "timestamp": datetime.now().isoformat(),
                "frequency": freq,
                "p1": p1,
                "p2": p2,
                "power_ratio": p2 / p1,
                "q_value": q_value,
                "beam_width": beam_width_deg,
                "antenna_diameter": antenna_diameter,
                "elevation_angle": elevation_angle,
                "location": location,
                "noaa_fluxes": {
                    "8800_mhz": manual_fluxes[0] if manual_fluxes else "auto",
                    "15400_mhz": manual_fluxes[1] if manual_fluxes else "auto",
                }
                if manual_fluxes
                else "auto",
            }

            quality_assessment = self._assess_quality(q_value, p2 / p1, measurement)
            measurement["quality_assessment"] = quality_assessment

            return {"success": True, "measurement": measurement, "q_value": q_value}

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": self._get_error_suggestion(str(e)),
            }

    def _assess_quality(
        self, q_value: float, power_ratio: float, measurement: Dict[str, Any]
    ) -> Dict[str, Any]:
        issues = []
        warnings = []
        quality_score = "good"

        if power_ratio < 1.05:
            issues.append(
                f"Low power ratio (P2/P1 = {power_ratio:.3f}) - measurement may be unreliable"
            )
            quality_score = "poor"
        elif power_ratio < 1.1:
            warnings.append(
                f"Moderate power ratio (P2/P1 = {power_ratio:.3f}) - ensure proper sun pointing"
            )
            quality_score = "fair"

        if measurement.get("elevation_angle", 90) < 15:
            warnings.append(
                f"Low elevation angle ({measurement['elevation_angle']:.1f}°) - atmospheric effects increased"
            )
            if quality_score == "good":
                quality_score = "fair"
        elif measurement.get("elevation_angle", 90) < 5:
            issues.append(
                f"Very low elevation angle ({measurement['elevation_angle']:.1f}°) - atmospheric effects severe"
            )
            quality_score = "poor"

        if measurement.get("beam_width", 0.7) > 1.0:
            warnings.append(
                f"Wide beam width ({measurement['beam_width']:.1f}°) - pointing accuracy reduced"
            )

        suggestions = []
        if "low sun" in str(issues).lower():
            suggestions.append(
                "Remind: Wait for higher sun elevation or measure at different time"
            )
        if "beam width" in str(warnings).lower():
            suggestions.append(
                "Consider using narrower beam antenna for improved accuracy"
            )

        return {
            "score": quality_score,
            "issues": issues,
            "warnings": warnings,
            "suggestions": suggestions,
        }

    def _get_error_suggestion(self, error_msg: str) -> str:
        error_msg = error_msg.lower()

        if "network" in error_msg or "connection" in error_msg:
            return "Check internet connection or use manual flux values"
        elif "below horizon" in error_msg:
            return "Wait for daylight hours or specify elevation angle manually"
        elif "invalid" in error_msg or "value" in error_msg:
            return "Check input parameters (P1, P2, frequency)"
        else:
            return "Try again with different parameters or contact support"

    def export_history(self, export_format: str, output_path: str = None) -> bool:
        history = self._load_history()

        if not history:
            print("No measurements to export")
            return False

        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = str(
                self.history_dir / f"solar_q_export_{timestamp}.{export_format}"
            )

        try:
            if export_format == "json":
                with open(output_path, "w", encoding="utf-8") as f:
                    json.dump(history, f, indent=2, ensure_ascii=False)

            elif export_format == "csv":
                with open(output_path, "w", newline="", encoding="utf-8") as f:
                    if history:
                        fieldnames = [
                            "timestamp",
                            "frequency",
                            "p1",
                            "p2",
                            "power_ratio",
                            "q_value",
                            "beam_width",
                            "antenna_diameter",
                            "elevation_angle",
                            "quality_score",
                        ]
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()

                        for measurement in history:
                            row = {
                                "timestamp": measurement["timestamp"],
                                "frequency": measurement["frequency"],
                                "p1": measurement["p1"],
                                "p2": measurement["p2"],
                                "power_ratio": measurement["power_ratio"],
                                "q_value": measurement["q_value"],
                                "beam_width": measurement["beam_width"],
                                "antenna_diameter": measurement.get(
                                    "antenna_diameter", "N/A"
                                ),
                                "elevation_angle": measurement.get(
                                    "elevation_angle", "N/A"
                                ),
                                "quality_score": measurement.get(
                                    "quality_assessment", {}
                                ).get("score", "N/A"),
                            }
                            writer.writerow(row)

            elif export_format == "pdf":
                self._export_to_pdf(history, output_path)
            else:
                print(f"Unsupported format: {export_format}")
                return False

            print(f"History exported to: {output_path}")
            return True

        except Exception as e:
            print(f"Export error: {e}")
            return False

    def _export_to_pdf(self, history: List[Dict], output_path: str):
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib import colors
            from reportlab.platypus import (
                SimpleDocTemplate,
                Table,
                TableStyle,
                Paragraph,
                Spacer,
            )
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import inch

            doc = SimpleDocTemplate(output_path, pagesize=A4)
            styles = getSampleStyleSheet()
            elements = []

            title = Paragraph("Antenna Q Measurement History", styles["Title"])
            elements.append(title)
            elements.append(Spacer(1, 12))

            date_subtitle = Paragraph(
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                styles["Normal"],
            )
            elements.append(date_subtitle)
            elements.append(Spacer(1, 12))

            if not history:
                elements.append(
                    Paragraph("No measurements found in history.", styles["Normal"])
                )
            else:
                headers = [
                    "Date",
                    "Freq (GHz)",
                    "P1",
                    "P2",
                    "Ratio",
                    "Q (K)",
                    "Quality",
                ]
                data = [headers]

                for measurement in history:
                    timestamp = datetime.fromisoformat(
                        measurement["timestamp"]
                    ).strftime("%Y-%m-%d %H:%M")
                    quality_score = measurement.get("quality_assessment", {}).get(
                        "score", "N/A"
                    )

                    row = [
                        timestamp,
                        f"{measurement['frequency']:.2f}",
                        f"{measurement['p1']:.4f}",
                        f"{measurement['p2']:.4f}",
                        f"{measurement['power_ratio']:.3f}",
                        f"{measurement['q_value']:.2f}",
                        quality_score,
                    ]
                    data.append(row)

                table = Table(
                    data,
                    colWidths=[
                        1.5 * inch,
                        0.8 * inch,
                        0.6 * inch,
                        0.6 * inch,
                        0.6 * inch,
                        0.8 * inch,
                        0.8 * inch,
                    ],
                )
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 10),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                            ("FONTSIZE", (0, 1), (-1, -1), 9),
                        ]
                    )
                )
                elements.append(table)

                summary = Paragraph(
                    f"Total measurements: {len(history)}", styles["Normal"]
                )
                elements.append(Spacer(1, 12))
                elements.append(summary)

            doc.build(elements)

        except ImportError:
            print("PDF export requires reportlab. Install with: pip install reportlab")
            raise
        except Exception as e:
            print(f"PDF generation error: {e}")
            raise

    def display_measurement(self, result: Dict[str, Any]):
        if not result["success"]:
            print(f"\n{'=' * 50}")
            print(f"MEASUREMENT ERROR")
            print(f"{'=' * 50}")
            print(f"Error: {result['error']}")
            if result.get("suggestion"):
                print(f"Suggestion: {result['suggestion']}")
            print(f"{'=' * 50}\n")
            return

        measurement = result["measurement"]

        print(f"\n{'=' * 60}")
        print(f"ANTENNA Q MEASUREMENT RESULT")
        print(f"{'=' * 60}")
        print(f"Timestamp: {measurement['timestamp']}")
        print(f"Frequency: {measurement['frequency']:.2f} GHz")
        print(f"P1 (Noise): {measurement['p1']:.4f}")
        print(f"P2 (Sun+Noise): {measurement['p2']:.4f}")
        print(f"Power Ratio (P2/P1): {measurement['power_ratio']:.3f}")
        print(f"{'=' * 60}")
        q_value = measurement["q_value"]
        q_str = f"{q_value:.4e}"
        print(f"Q-FACTOR (G/T): {q_str} K^-1")
        if q_value > 0:
            print(f"Q-FACTOR (G/T): {10 * np.log10(q_value):.2f} dB/K")
        print(f"{'=' * 60}")

        if measurement.get("elevation_angle"):
            print(f"Sun Elevation: {measurement['elevation_angle']:.1f}°")
        if measurement.get("location"):
            loc = measurement["location"]
            print(f"Location: {loc['latitude']:.2f}°N, {loc['longitude']:.2f}°E")
        if measurement.get("antenna_diameter"):
            print(
                f"Antenna Diameter: {measurement['antenna_diameter']:.2f} m "
                f"(beam width computed: {measurement['beam_width']:.2f}°)"
            )
        else:
            print(f"Beam Width: {measurement['beam_width']:.2f}°")

        quality = measurement.get("quality_assessment", {})
        if quality:
            print(f"\nQuality Assessment: {quality.get('score', 'N/A').upper()}")

            if quality.get("issues"):
                print("Issues:")
                for issue in quality["issues"]:
                    print(f"  X {issue}")

            if quality.get("warnings"):
                print("Warnings:")
                for warning in quality["warnings"]:
                    print(f"  ! {warning}")

            if quality.get("suggestions"):
                print("Suggestions:")
                for suggestion in quality["suggestions"]:
                    print(f"  i {suggestion}")

        print(f"{'=' * 60}\n")

    def display_history(self, limit: int = None):
        history = self._load_history()

        if not history:
            print("\nNo measurement history found.")
            return

        display_count = limit if limit else len(history)
        recent_history = history[-display_count:]

        print(f"\n{'=' * 70}")
        print(
            f"SOLAR Q MEASUREMENT HISTORY (showing {len(recent_history)} of {len(history)} measurements)"
        )
        print(f"{'=' * 70}")

        for i, measurement in enumerate(reversed(recent_history), 1):
            timestamp = datetime.fromisoformat(measurement["timestamp"]).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            quality_score = measurement.get("quality_assessment", {}).get(
                "score", "N/A"
            )
            quality_symbol = {"good": "+", "fair": "~", "poor": "-"}.get(
                quality_score, "?"
            )

            print(f"\n[{i}] {timestamp}")
            print(
                f"    Frequency: {measurement['frequency']:.2f} GHz | "
                f"P1: {measurement['p1']:.4f} | P2: {measurement['p2']:.4f} | "
                f"Ratio: {measurement['power_ratio']:.3f}"
            )
            q_value = measurement["q_value"]
            q_db_str = f"{10 * np.log10(q_value):.2f} dB/K" if q_value > 0 else "N/A"

            print(
                f"    Q-FACTOR: {q_value:.4e} K^-1 ({q_db_str}) | "
                f"Quality: {quality_symbol} {quality_score.upper()}"
            )

        print(f"\n{'=' * 70}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Solar Q Measurement CLI - Calculate antenna system quality factor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single measurement with minimal inputs
  solar-q measure --freq 20.0 --p1 1.0 --p2 1.1 --lat 55.75 --lon 37.6
  
  # Interactive mode with step-by-step guidance
  solar-q interactive
  
  # View measurement history
  solar-q history
  
  # Export history to JSON
  solar-q export --format json
  
  # Export history to PDF
  solar-q export --format pdf --output report.pdf
  
  # Single measurement with manual elevation angle
  solar-q measure --freq 18.5 --p1 0.95 --p2 1.08 --elevation 45.0

  # Measurement using spectrum analyzer marker readings directly in dBm
  solar-q measure --freq 20.0 --p1 -42.3 --p2 -38.1 --dbm --elevation 45.0 --save

  # Average Q over all saved measurements (methodology formula 7)
  solar-q average

  # Average over only the last 5 saved measurements
  solar-q average --last 5

  # Use a specific configuration file (antenna, location, atmosphere defaults)
  solar-q --config my_site.yaml measure --freq 20.0 --p1 1.0 --p2 1.1
        """,
    )
    parser.add_argument(
        "--config",
        type=str,
        help="Path to a solar_q_config.yaml file (default search order: "
        "~/.solar_q_config.yaml, then ./solar_q_config.yaml)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Measure command
    measure_parser = subparsers.add_parser(
        "measure", help="Perform single Q measurement"
    )
    measure_parser.add_argument(
        "--freq", type=float, required=True, help="Frequency in GHz"
    )
    measure_parser.add_argument(
        "--p1", type=float, required=True, help="Noise power measurement"
    )
    measure_parser.add_argument(
        "--p2", type=float, required=True, help="Sun + noise power measurement"
    )
    measure_parser.add_argument(
        "--dbm",
        action="store_true",
        help="Interpret --p1/--p2 as dBm (spectrum analyzer marker reading) "
        "instead of linear power",
    )
    measure_parser.add_argument(
        "--lat", type=float, help="Latitude for automatic sun position (degrees)"
    )
    measure_parser.add_argument(
        "--lon", type=float, help="Longitude for automatic sun position (degrees)"
    )
    measure_parser.add_argument(
        "--elevation", type=float, help="Manual elevation angle override (degrees)"
    )
    beam_group = measure_parser.add_mutually_exclusive_group()
    beam_group.add_argument(
        "--beam-width",
        type=float,
        help="Antenna beam width in degrees (default: 0.7 if neither "
        "--beam-width nor --diameter is given)",
    )
    beam_group.add_argument(
        "--diameter",
        type=float,
        help="Antenna dish diameter in meters - beam width is computed "
        "from it as theta = 62*lambda/D for the given frequency",
    )
    measure_parser.add_argument(
        "--save", action="store_true", help="Save measurement to history"
    )

    # Interactive command
    interactive_parser = subparsers.add_parser(
        "interactive", help="Interactive measurement mode"
    )
    interactive_parser.add_argument(
        "--save", action="store_true", help="Save all measurements to history"
    )

    # History command
    history_parser = subparsers.add_parser("history", help="View measurement history")
    history_parser.add_argument(
        "--limit", type=int, help="Number of recent measurements to show"
    )

    # Export command
    export_parser = subparsers.add_parser("export", help="Export measurement history")
    export_parser.add_argument(
        "--format",
        choices=["json", "csv", "pdf"],
        default="json",
        help="Export format (default: json)",
    )
    export_parser.add_argument(
        "--output", type=str, help="Output file path (default: auto-generated)"
    )

    # Average command (formula 7 of the methodology)
    average_parser = subparsers.add_parser(
        "average",
        help="Compute arithmetic mean Q over saved measurements (formula 7)",
    )
    average_parser.add_argument(
        "--last", type=int, help="Only average the last N saved measurements"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        cli = SolarQCLI(config_path=args.config)
    except FileNotFoundError as e:
        print(f"Error: {e}")
        sys.exit(1)

    try:
        if args.command == "measure":
            location = None
            elevation_angle = args.elevation

            if args.lat and args.lon and not args.elevation:
                location = {"latitude": args.lat, "longitude": args.lon}

            result = cli.calculate_q(
                freq=args.freq,
                p1=args.p1,
                p2=args.p2,
                location=location,
                elevation_angle=elevation_angle,
                beam_width=args.beam_width,
                antenna_diameter=args.diameter,
                power_unit="dbm" if args.dbm else "linear",
            )

            cli.display_measurement(result)

            if result["success"] and args.save:
                cli._add_to_history(result["measurement"])
                print("Measurement saved to history")

        elif args.command == "average":
            avg = cli.average_quality(last_n=args.last)
            if not avg["success"]:
                print(f"Error: {avg['error']}")
                sys.exit(1)

            q_mean_db = 10 * np.log10(avg["q_mean"])
            print(f"\n{'=' * 60}")
            print(f"AVERAGE Q OVER {avg['n']} MEASUREMENTS (formula 7)")
            print(f"{'=' * 60}")
            print(f"Q mean: {avg['q_mean']:.4e} K^-1  ({q_mean_db:.2f} dB/K)")
            print(f"Q std:  {avg['q_std']:.4e} K^-1")
            print(f"{'=' * 60}\n")

        elif args.command == "interactive":
            print("\n" + "=" * 60)
            print("SOLAR Q MEASUREMENT - INTERACTIVE MODE")
            print("=" * 60 + "\n")

            auto_save = args.save

            while True:
                try:
                    print("\n--- New Measurement ---")

                    while True:
                        freq_in = input("Frequency (GHz) [e.g., 20.0]: ").strip()
                        try:
                            freq = float(freq_in)
                            if freq <= 1.0 or freq > 100.0:
                                print(
                                    "Error: Frequency must be between 1.0 and 100.0 GHz"
                                )
                                continue
                            break
                        except ValueError:
                            print("Error: Please enter a valid number")
                            continue

                    unit_choice = (
                        input(
                            "Power units: linear or dBm (spectrum analyzer marker)? "
                            "[linear/dbm, default linear]: "
                        )
                        .strip()
                        .lower()
                    )
                    power_unit = "dbm" if unit_choice == "dbm" else "linear"
                    p1_hint = "-42.3" if power_unit == "dbm" else "1.0"
                    p2_hint = "-38.1" if power_unit == "dbm" else "1.1"

                    while True:
                        p1_in = input(f"P1 - Noise power [e.g., {p1_hint}]: ").strip()
                        try:
                            p1 = float(p1_in)
                            if power_unit == "linear" and p1 <= 0:
                                print("Error: P1 must be greater than 0")
                                continue
                            break
                        except ValueError:
                            print("Error: Please enter a valid number")
                            continue

                    while True:
                        p2_in = input(
                            f"P2 - Sun + noise power [e.g., {p2_hint}]: "
                        ).strip()
                        try:
                            p2 = float(p2_in)
                            if power_unit == "linear" and p2 <= 0:
                                print("Error: P2 must be greater than 0")
                                continue
                            break
                        except ValueError:
                            print("Error: Please enter a valid number")
                            continue

                    location = None
                    elevation_angle = None

                    location_choice = (
                        input("\nUse automatic sun position? (y/n) [y]: ")
                        .strip()
                        .lower()
                    )
                    if location_choice == "y" or location_choice == "":
                        lat = float(input("Latitude (degrees) [e.g., 55.75]: ").strip())
                        lon = float(input("Longitude (degrees) [e.g., 37.6]: ").strip())
                        location = {"latitude": lat, "longitude": lon}
                    else:
                        while True:
                            el_in = input(
                                "Elevation angle (degrees) [e.g., 45.0]: "
                            ).strip()
                            try:
                                elevation_angle = float(el_in)
                                if elevation_angle <= 0:
                                    print(
                                        "Error: Elevation angle must be greater than 0"
                                    )
                                    continue
                                break
                            except ValueError:
                                print("Error: Please enter a valid number")
                                continue

                    beam_width = None
                    antenna_diameter = None
                    beam_choice = (
                        input(
                            "Specify beam width directly, or antenna dish diameter? "
                            "[beam/diameter, default beam=0.7°]: "
                        )
                        .strip()
                        .lower()
                    )
                    if beam_choice == "diameter":
                        d_input = input(
                            "Antenna dish diameter (meters) [e.g., 2.4]: "
                        ).strip()
                        if d_input:
                            antenna_diameter = float(d_input)
                    else:
                        beam_width = 0.7
                        bw_input = input(
                            f"Beam width (degrees) [{beam_width}]: "
                        ).strip()
                        if bw_input:
                            beam_width = float(bw_input)

                    result = cli.calculate_q(
                        freq=freq,
                        p1=p1,
                        p2=p2,
                        location=location,
                        elevation_angle=elevation_angle,
                        beam_width=beam_width,
                        antenna_diameter=antenna_diameter,
                        power_unit=power_unit,
                    )

                    cli.display_measurement(result)

                    if result["success"]:
                        if auto_save:
                            save_choice = "y"
                        else:
                            save_choice = (
                                input("Save measurement to history? (y/n) [y]: ")
                                .strip()
                                .lower()
                            )
                            save_choice = save_choice if save_choice else "y"

                        if save_choice == "y":
                            cli._add_to_history(result["measurement"])
                            print("Measurement saved to history")

                    continue_choice = (
                        input("\nContinue with another measurement? (y/n) [n]: ")
                        .strip()
                        .lower()
                    )
                    if continue_choice != "y":
                        break

                except KeyboardInterrupt:
                    print("\n\nInteractive mode interrupted")
                    break
                except ValueError as e:
                    print(f"Invalid input: {e}")
                    continue

        elif args.command == "history":
            cli.display_history(limit=args.limit)

        elif args.command == "export":
            success = cli.export_history(
                export_format=args.format, output_path=args.output
            )
            if not success:
                sys.exit(1)

    except KeyboardInterrupt:
        print("\nOperation interrupted")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

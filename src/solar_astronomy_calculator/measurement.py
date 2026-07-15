"""
Доменная логика измерения добротности Q по Солнцу, не зависящая от CLI:
валидация входных параметров и эвристическая оценка качества измерения
по условиям методики. Вынесено из `SolarQCLI.measure()`/`_assess_quality`,
чтобы эти правила можно было тестировать и переиспользовать отдельно от
argparse/print-обвязки командной строки.
"""

from typing import Any, Dict, Optional


def validate_measurement_inputs(
    freq: float,
    p1: float,
    p2: float,
    elevation_angle: Optional[float],
    beam_width: Optional[float],
    antenna_diameter: Optional[float],
) -> Optional[Dict[str, str]]:
    """Проверяет параметры измерения на физическую состоятельность.

    P1/P2 должны быть уже в линейных единицах (после перевода из дБм,
    если использовались) - здесь единицы мощности не разбираются.

    Args:
        freq: Частота измерения, ГГц.
        p1: Мощность шума («только шум»), линейные единицы.
        p2: Мощность «Солнце + шум», линейные единицы.
        elevation_angle: Угол места Солнца, градусы, либо None (не задан).
        beam_width: Ширина ДН антенны, градусы, либо None (не задана).
        antenna_diameter: Диаметр зеркала антенны, м, либо None (не задан).

    Returns:
        None, если все параметры валидны. Иначе словарь с ключами
        `error` и `suggestion`, описывающий первую найденную проблему.
    """
    if p1 <= 0:
        return {
            "error": "Invalid P1 value: must be greater than 0",
            "suggestion": "Check your noise power measurement (P1) and ensure it's a positive value",
        }

    if p2 <= 0:
        return {
            "error": "Invalid P2 value: must be greater than 0",
            "suggestion": "Check your sun+noise power measurement (P2) and ensure it's a positive value",
        }

    if p2 <= p1:
        return {
            "error": f"Invalid P1/P2: P2 ({p2:.4g}) must be greater than P1 ({p1:.4g})",
            "suggestion": "P2 is the sun+noise reading and must exceed P1 (noise-only). "
            "Check that P1/P2 were not swapped, and that the antenna was pointed "
            "at the sun for P2.",
        }

    if freq <= 1.0 or freq > 100.0:
        return {
            "error": f"Invalid frequency: {freq} GHz",
            "suggestion": "Frequency should be between 1.0 and 100.0 GHz for optimal accuracy",
        }

    if elevation_angle is not None and elevation_angle <= 0:
        return {
            "error": f"Invalid elevation angle: {elevation_angle} degrees",
            "suggestion": "Elevation angle must be greater than 0 degrees (sun above horizon)",
        }

    if beam_width is not None and beam_width <= 0:
        return {
            "error": f"Invalid beam width: {beam_width} degrees",
            "suggestion": "Beam width must be a positive value",
        }

    if antenna_diameter is not None and antenna_diameter <= 0:
        return {
            "error": f"Invalid antenna diameter: {antenna_diameter} m",
            "suggestion": "Antenna diameter must be a positive value",
        }

    return None


def assess_measurement_quality(
    q_value: float, power_ratio: float, measurement: Dict[str, Any]
) -> Dict[str, Any]:
    """Оценивает пригодность результата измерения по условиям методики.

    Args:
        q_value: Рассчитанное значение добротности Q, К⁻¹ (не используется
            в текущих правилах оценки, передаётся для будущих проверок).
        power_ratio: Отношение мощностей P2/P1.
        measurement: Словарь измерения (используются `elevation_angle`
            и `beam_width` для проверки условий).

    Returns:
        Словарь с ключами `score` (`"good"`/`"fair"`/`"poor"`),
        `issues`, `warnings` и `suggestions` — списки текстовых замечаний.
    """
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
        suggestions.append("Consider using narrower beam antenna for improved accuracy")

    return {
        "score": quality_score,
        "issues": issues,
        "warnings": warnings,
        "suggestions": suggestions,
    }

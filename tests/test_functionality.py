"""Test script to check package functionality"""

import sys

sys.path.insert(0, ".")

import numpy as np

try:
    # Import from package as intended
    from radio_astronomy_calculator import (
        RadioAstronomyCalculator,
        NOAASolarDataHandler,
        SunPositionCalculator,
    )

    print("All classes imported successfully")

    # Test basic initialization
    calc = RadioAstronomyCalculator(beam_width_deg=0.7)
    print(f"Calculator initialized: beam width = {calc.beam_width_deg}°")

    # Test basic calculation
    p2 = 1.1  # Sun + noise power
    p1 = 1.0  # Noise only power
    freq = 20e9  # 20 GHz
    elevation_angle = 22.0  # degrees

    q = calc.calculate_system_quality(p2, p1, freq, elevation_angle=elevation_angle)
    print(f"Quality calculation successful: Q = {float(q):.2f} K")

    # Test array calculation
    freqs = np.array([17.3e9, 19.0e9, 20.2e9])
    q_array = calc.calculate_system_quality(
        p2, p1, freqs, elevation_angle=elevation_angle
    )
    print(f"Array calculation successful: {len(q_array)} frequencies processed")
    for f, q in zip(freqs, q_array):
        print(f"  Q({f / 1e9:.1f} GHz) = {float(q):.2f} K")

    # Test NOAASolarDataHandler
    handler = NOAASolarDataHandler(cache_dir=".")
    print("NOAASolarDataHandler initialized")

    # Test SunPositionCalculator
    sun_calc = SunPositionCalculator(cache_dir=".")
    print("SunPositionCalculator initialized")

    print("\nAll basic functionality tests passed!")
    print("Package is ready for use.")

except Exception as e:
    print(f"Error: {e}")
    import traceback

    traceback.print_exc()

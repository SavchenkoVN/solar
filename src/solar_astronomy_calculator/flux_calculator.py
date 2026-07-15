"""
Flux Density Calculation Module

Implements standard radio astronomy flux density models and power calculations:
- Frequency-dependent flux density calculations
- Power to flux density conversions
- Received power calculations for various cosmic sources
- Integration with cosmic source flux models

Core formulas:
- Flux density: fd = 10^(-26) * 10^(coef1 - coef2 * log10(1000 * freq_GHz))
- Power calculation: Power_dB = 10 * log10((Q * λ² * fd) / (8π * k) + 1)
"""

import numpy as np
from typing import Optional, Tuple, Dict, Union
import warnings
import scipy.constants as constants


class FluxDensityCalculator:
    """
    Calculator for flux density and power conversions

    Provides standard radio astronomy formulas for:
    - Flux density from source coefficients
    - Power received from cosmic sources
    - Wavelength and frequency conversions
    """

    def __init__(self):
        """
        Initialize flux density calculator
        """
        pass

    def calculate_flux_density(
        self, frequency: float, coeff1: float, coeff2: float
    ) -> float:
        """
        Calculate flux density using standard radio astronomy formula

        Formula:
        fd = 10^(-26) * 10^(coef1 - coef2 * log10(1000 * freq_GHz))

        Args:
            frequency: Frequency in Hz
            coeff1: First flux coefficient (log-scale constant)
            coeff2: Second flux coefficient (log-scale slope)

        Returns:
            Flux density in W/m²/Hz
        """
        # Convert frequency to GHz
        freq_ghz = frequency / 1e9

        # Standard flux formula
        log_term = coeff1 - coeff2 * np.log10(1000 * freq_ghz)
        flux_density = 10 ** (-26) * 10 ** (log_term)

        return flux_density

    def calculate_flux_density_array(
        self, frequencies: np.ndarray, coeff1: float, coeff2: float
    ) -> np.ndarray:
        """
        Calculate flux density for multiple frequencies

        Args:
            frequencies: Array of frequencies in Hz
            coeff1: First flux coefficient (log-scale constant)
            coeff2: Second flux coefficient (log-scale slope)

        Returns:
            Array of flux densities in W/m²/Hz
        """
        # Convert frequencies to GHz
        freq_ghz = frequencies / 1e9

        # Standard flux formula (vectorized)
        log_term = coeff1 - coeff2 * np.log10(1000 * freq_ghz)
        flux_density = 10 ** (-26) * 10 ** (log_term)

        return flux_density

    def calculate_power_dB(
        self, Q: float, frequency: float, flux_density: float
    ) -> float:
        """
        Calculate received power using standard radio astronomy formula

        Formula:
        Power_dB = 10 * log10((Q * λ² * fd) / (8π * k) + 1)

        where:
        - Q: Antenna quality factor (linear K)
        - λ: Wavelength (m)
        - fd: Flux density (W/m²/Hz)
        - k: Boltzmann constant (1.380649e-23 J/K)

        Args:
            Q: Antenna quality factor in linear K
            frequency: Frequency in Hz
            flux_density: Flux density in W/m²/Hz

        Returns:
            Received power in dB
        """
        # Calculate wavelength
        wavelength = constants.c / frequency

        # Apply power formula
        linear_power = (Q * wavelength**2 * flux_density) / (
            8 * np.pi * constants.k
        ) + 1
        power_dB = 10 * np.log10(linear_power)

        return power_dB

    def calculate_power_dB_from_Q_dB(
        self, Q_dB: float, frequency: float, flux_density: float
    ) -> float:
        """
        Calculate received power with Q in dB/K (converts to linear automatically)

        Formula:
        Power_dB = 10 * log10((10^(Q_dB/10) * λ² * fd) / (8π * k) + 1)

        Args:
            Q_dB: Antenna quality factor in dB/K
            frequency: Frequency in Hz
            flux_density: Flux density in W/m²/Hz

        Returns:
            Received power in dB
        """
        # Convert Q from dB/K to linear K
        Q_linear = 10 ** (Q_dB / 10)

        # Calculate power
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def calculate_wavelength(
        self, frequency: Union[float, np.ndarray]
    ) -> Union[float, np.ndarray]:
        """
        Calculate wavelength from frequency

        Formula: λ = c / f

        Args:
            frequency: Frequency in Hz (scalar or array)

        Returns:
            Wavelength in meters (same type as frequency input)
        """
        return constants.c / frequency

    def calculate_frequency(
        self, wavelength: Union[float, np.ndarray]
    ) -> Union[float, np.ndarray]:
        """
        Calculate frequency from wavelength

        Formula: f = c / λ

        Args:
            wavelength: Wavelength in meters (scalar or array)

        Returns:
            Frequency in Hz (same type as wavelength input)
        """
        return constants.c / wavelength

    def dB_to_linear(
        self, dB_value: Union[float, np.ndarray]
    ) -> Union[float, np.ndarray]:
        """
        Convert dB to linear scale

        Formula: linear = 10^(dB/10)

        Args:
            dB_value: Value in dB

        Returns:
            Linear value
        """
        return 10 ** (dB_value / 10)

    def linear_to_dB(
        self, linear_value: Union[float, np.ndarray]
    ) -> Union[float, np.ndarray]:
        """
        Convert linear scale to dB

        Formula: dB = 10 * log10(linear)

        Args:
            linear_value: Linear value

        Returns:
            Value in dB
        """
        return 10 * np.log10(linear_value)

    def sfu_to_W_per_m2_Hz(
        self, sfu: Union[float, np.ndarray]
    ) -> Union[float, np.ndarray]:
        """
        Convert Solar Flux Units (sfu) to W/m²/Hz

        1 sfu = 10^-22 W/m²/Hz

        Args:
            sfu: Solar flux units

        Returns:
            Flux density in W/m²/Hz
        """
        return sfu * 1e-22

    def W_per_m2_Hz_to_sfu(
        self, flux_density: Union[float, np.ndarray]
    ) -> Union[float, np.ndarray]:
        """
        Convert W/m²/Hz to Solar Flux Units (sfu)

        1 sfu = 10^-22 W/m²/Hz

        Args:
            flux_density: Flux density in W/m²/Hz

        Returns:
            Value in solar flux units
        """
        return flux_density / 1e-22

    def calculate_source_power(
        self, source_name: str, Q_dB: float, frequency: float, **kwargs
    ) -> Dict[str, float]:
        """
        Calculate power from standard cosmic radio sources

        Args:
            source_name: Name of cosmic source
            Q_dB: Antenna quality factor in dB/K
            frequency: Frequency in Hz
            **kwargs: Additional source-specific parameters

        Returns:
            Dictionary with calculation results:
            - power_dB: Received power in dB
            - flux_density: Flux density in W/m²/Hz
            - wavelength: Wavelength in meters
        """
        # Import cosmic sources
        from cosmic_sources import create_cosmic_source

        # Create source instance
        source = create_cosmic_source(source_name)

        # Calculate parameters
        wavelength = self.calculate_wavelength(frequency)
        flux_density = source.get_flux_density(frequency)
        power_dB = source.get_power(Q_dB, frequency)

        return {
            "power_dB": power_dB,
            "flux_density": flux_density,
            "wavelength": wavelength,
            "source_name": source_name,
        }

    def interpolate_flux(
        self, freq_target: float, flux1: float, f1: float, flux2: float, f2: float
    ) -> float:
        """
        Interpolate flux density between two reference frequencies

        Uses log-log interpolation for radio source flux:
        log(flux_target) = log(flux1) + (log(freq_target) - log(f1)) / (log(f2) - log(f1)) * (log(flux2) - log(flux1))

        Args:
            freq_target: Target frequency in Hz
            flux1: Flux density at f1 in W/m²/Hz
            f1: Reference frequency 1 in Hz
            flux2: Flux density at f2 in W/m²/Hz
            f2: Reference frequency 2 in Hz

        Returns:
            Interpolated flux density at target frequency
        """
        # Log-log interpolation
        Ir = np.log10(f1 / freq_target) / np.log10(f1 / f2)
        flux_target = flux2 * (flux1 / flux2) ** Ir

        return flux_target

    def calculate_power_ratio(self, P_source: float, P_noise: float) -> float:
        """
        Calculate power ratio for quality factor calculations

        Formula: r = P_source / P_noise

        Args:
            P_source: Source+noise power
            P_noise: Noise power only

        Returns:
            Power ratio (dimensionless)
        """
        return P_source / P_noise


# Standard cosmic source flux coefficients
SOURCE_COEFFICIENTS = {
    "cassiopeia_a": {"coeff1": 5.745, "coeff2": 0.770},
    "taurus_a": {"coeff1": 3.794, "coeff2": 0.278},
    "cygnus_a": {"coeff1": 7.256, "coeff2": 1.279},
    "orion_a": {"coeff1": 3.317, "coeff2": 0.204},
    "virgo_a": {"coeff1": 6.541, "coeff2": 1.289},
    "omega_a": {"coeff1": 4.056, "coeff2": 0.378},
}


def get_source_coefficients(source_name: str) -> Tuple[float, float]:
    """
    Get flux coefficients for standard cosmic sources

    Args:
        source_name: Name of cosmic source

    Returns:
        Tuple of (coeff1, coeff2)

    Raises:
        ValueError: If source name is not recognized
    """
    source_name_lower = source_name.lower().replace(" ", "_")

    if source_name_lower not in SOURCE_COEFFICIENTS:
        available = ", ".join(SOURCE_COEFFICIENTS.keys())
        raise ValueError(
            f"Unknown cosmic source: '{source_name}'. Available sources: {available}"
        )

    coeffs = SOURCE_COEFFICIENTS[source_name_lower]
    return coeffs["coeff1"], coeffs["coeff2"]


def create_flux_calculator() -> FluxDensityCalculator:
    """
    Create flux density calculator instance

    Returns:
        FluxDensityCalculator instance
    """
    return FluxDensityCalculator()


# Frequency range aliases for common radio astronomy bands
RADIO_BANDS = {
    "L": (1e9, 2e9),  # L-band: 1-2 GHz
    "S": (2e9, 4e9),  # S-band: 2-4 GHz
    "C": (4e9, 8e9),  # C-band: 4-8 GHz
    "X": (8e9, 12e9),  # X-band: 8-12 GHz
    "Ku": (12e9, 18e9),  # Ku-band: 12-18 GHz
    "K": (18e9, 27e9),  # K-band: 18-27 GHz
    "Ka": (27e9, 40e9),  # Ka-band: 27-40 GHz
    "Q": (40e9, 60e9),  # Q-band: 40-60 GHz
    "V": (50e9, 75e9),  # V-band: 50-75 GHz
    "W": (75e9, 110e9),  # W-band: 75-110 GHz
}


def get_band_frequency(band_name: str) -> Tuple[float, float]:
    """
    Get frequency range for standard radio astronomy bands

    Args:
        band_name: Name of radio band (L, S, C, X, Ku, K, Ka, Q, V, W)

    Returns:
        Tuple of (min_frequency, max_frequency) in Hz

    Raises:
        ValueError: If band name is not recognized
    """
    band_upper = band_name.upper()

    if band_upper not in RADIO_BANDS:
        available = ", ".join(RADIO_BANDS.keys())
        raise ValueError(
            f"Unknown radio band: '{band_name}'. Available bands: {available}"
        )

    return RADIO_BANDS[band_upper]

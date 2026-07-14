"""
Cosmic Radio Sources Module

Implements modular architecture for cosmic radio source calculations:
- Abstract base class for all cosmic sources
- Specific implementations for major cosmic radio sources
- Flux density calculations and power computations
- Temporal dependencies and corrections

Sources implemented:
- Cassiopeia A: Strong radio source with temporal dependence
- Taurus A: Radio source with specific flux coefficients
- Cygnus A: Powerful radio galaxy
- Orion A: Star forming region
- Virgo A: Virgo cluster galaxy
- Omega A: Supernova remnant
- Sun: Solar radio flux (existing functionality)
- Moon: Lunar radio flux
"""

from abc import ABC, abstractmethod
from typing import Optional, Tuple, Dict, List, Union
from datetime import datetime, timedelta
import numpy as np
import scipy.constants as constants
import json
from pathlib import Path

try:
    from .atmospheric_models import AtmosphericAttenuationModel
except ImportError:
    try:
        from atmospheric_models import AtmosphericAttenuationModel
    except ImportError:
        AtmosphericAttenuationModel = None


class CosmicRadioSource(ABC):
    """
    Abstract base class for cosmic radio sources

    Defines interface for flux density calculations and power computations
    for various cosmic radio sources.
    """

    def __init__(self, name: str, cache_dir: str = None):
        """
        Initialize cosmic radio source

        Args:
            name: Name of the cosmic source
            cache_dir: Directory for caching calculations
        """
        self.name = name
        self.cache_dir = (
            Path(cache_dir) if cache_dir else Path.home() / ".cosmic_sources_cache"
        )
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    def get_flux_density(
        self, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get flux density in W/m²/Hz

        Args:
            frequency: Frequency in Hz
            time: Optional time for temporal calculations

        Returns:
            Flux density in W/m²/Hz
        """
        pass

    @abstractmethod
    def get_power(
        self, antenna_quality: float, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get received power in dB

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time for temporal calculations

        Returns:
            Received power in dB
        """
        pass

    @abstractmethod
    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary of parameters to validate

        Returns:
            True if parameters are valid
        """
        pass

    def get_wavelength(self, frequency: float) -> float:
        """
        Calculate wavelength from frequency

        Args:
            frequency: Frequency in Hz

        Returns:
            Wavelength in meters
        """
        return constants.c / frequency

    def calculate_power_dB(
        self, Q: float, frequency: float, flux_density: float
    ) -> float:
        """
        Calculate received power using standard formula

        Formula:
        Power_dB = 10 * log10((Q * λ² * fd) / (8π * k) + 1)

        where:
        - Q: Antenna quality factor (dB/K)
        - λ: Wavelength (m)
        - fd: Flux density (W/m²/Hz)
        - k: Boltzmann constant

        Args:
            Q: Antenna quality factor in dB/K
            frequency: Frequency in Hz
            flux_density: Flux density in W/m²/Hz

        Returns:
            Received power in dB
        """
        wavelength = self.get_wavelength(frequency)
        linear_power = (Q * wavelength**2 * flux_density) / (
            8 * np.pi * constants.k
        ) + 1
        power_dB = 10 * np.log10(linear_power)
        return power_dB


class CassiopeiaASource(CosmicRadioSource):
    """
    Cassiopeia A (Cas A) - Strong radio source with temporal dependence

    Cas A flux decays over time with reference to 1980 epoch.
    Temporal correction: +0.97% per year from 1980 to 2021
    """

    def __init__(self, cache_dir: str = None):
        super().__init__("Cassiopeia A", cache_dir)
        self.coeff1 = 5.745  # Flux coefficient 1 from original data (Baars et al. 1977)
        self.coeff2 = 0.770  # Flux coefficient 2 from original data (Baars et al. 1977)
        self.reference_year = 1980
        self.current_year = 2021
        self.angular_size = 4.6  # arcminutes
        self.reference_flux_2021 = self._get_reference_flux_2021()

    def _get_reference_flux_2021(self) -> float:
        """
        Get reference flux for 2021 epoch

        Based on standard radio source catalogs
        """
        return self.calculate_flux_density_at_2021(637.5e6)

    def calculate_flux_density_at_2021(
        self, frequency: float, antenna_diameter: float = 2.4
    ) -> float:
        """
        Calculate flux density at 2021 epoch with angular correction

        Args:
            frequency: Frequency in Hz
            antenna_diameter: Antenna diameter in meters (default 2.4m)

        Returns:
            Flux density in W/m²/Hz
        """
        # Convert frequency to GHz for flux calculation
        freq_ghz = frequency / 1e9

        # Calculate beamwidth: 62 * wavelength / D
        wavelength = constants.c / frequency
        beamwidth = 62 * wavelength / antenna_diameter

        # Angular correction factor
        ksi = self.angular_size / (1.2012 * beamwidth * 60)  # Convert to minutes
        angular_correction = -10 * np.log10(abs(1 - np.exp(-((ksi) ** 2))) / (ksi**2))

        # Time correction for 1980→2021
        time_correction = -10 * np.log10(
            (1 - (0.97 - 0.3 * np.log10(freq_ghz)) / 100) ** (self.current_year - 1980)
        )

        # Standard flux formula: fd = 10^(-26) * 10^(coef1 - coef2 * log10(1000 * freq_GHz))
        log_term = self.coeff1 - self.coeff2 * np.log10(1000 * freq_ghz)
        flux_density_linear = 10 ** (-26) * 10 ** (log_term)

        # Apply temporal and angular corrections
        flux_density_db = (
            10 * np.log10(flux_density_linear) - time_correction - angular_correction
        )
        flux_density = 10 ** (flux_density_db / 10)

        return flux_density

    def _apply_temporal_correction(
        self, flux_density: float, time: Optional[datetime] = None
    ) -> float:
        """
        Apply temporal correction for 2021→1980 flux correction

        Cas A flux increases by 0.97% per year going backward in time

        Args:
            flux_density: Flux density at current_year epoch
            time: Calculation time (default: current_year)

        Returns:
            Temporally corrected flux density
        """
        if time is None:
            return flux_density

        # Calculate years from the epoch the flux was computed for
        years_diff = time.year - self.current_year

        if years_diff > 0:
            # Forward in time: flux decreases
            correction_factor = (1 - 0.0097) ** years_diff
        else:
            # Backward in time: flux increases
            correction_factor = (1 + 0.0097) ** abs(years_diff)

        return flux_density * correction_factor

    def get_flux_density(
        self,
        frequency: float,
        time: Optional[datetime] = None,
        antenna_diameter: float = 2.4,
    ) -> float:
        """
        Get flux density with temporal and angular correction

        Args:
            frequency: Frequency in Hz
            time: Optional time for temporal correction (unused since corrections are built into 2021 base)
            antenna_diameter: Antenna diameter in meters

        Returns:
            Flux density in W/m²/Hz
        """
        flux_2021 = self.calculate_flux_density_at_2021(frequency, antenna_diameter)
        corrected_flux = self._apply_temporal_correction(flux_2021, time)
        return corrected_flux

    def get_power(
        self,
        antenna_quality: float,
        frequency: float,
        time: Optional[datetime] = None,
        atmospheric_attenuation: Optional[float] = None,
        antenna_diameter: float = 2.4,
        elevation_angle_deg: float = 22.0,
    ) -> float:
        """
        Get received power in dB with atmospheric attenuation correction

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time for temporal calculations
            atmospheric_attenuation: Atmospheric attenuation in dB. If None
                (default), it is computed from the standard ITU-R P.676-11
                model at elevation_angle_deg.
            antenna_diameter: Antenna diameter in meters
            elevation_angle_deg: Observation elevation angle in degrees,
                used only when atmospheric_attenuation is not given explicitly

        Returns:
            Received power in dB
        """
        # Convert dB/K to linear K for calculation
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time, antenna_diameter)

        if atmospheric_attenuation is None:
            if AtmosphericAttenuationModel is not None:
                atmospheric_attenuation = AtmosphericAttenuationModel().get_path_attenuation(
                    frequency, elevation_angle_deg=elevation_angle_deg
                )
            else:
                atmospheric_attenuation = 0.0

        # Apply atmospheric attenuation correction
        flux_density_corrected = flux_density * 10 ** (-atmospheric_attenuation / 10)

        return self.calculate_power_dB(Q_linear, frequency, flux_density_corrected)

    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary containing frequency, time, antenna_quality

        Returns:
            True if parameters are valid
        """
        # Validate frequency
        if "frequency" in parameters:
            freq = parameters["frequency"]
            if not isinstance(freq, (int, float)) or freq <= 0:
                return False

        # Validate time
        if "time" in parameters:
            time = parameters["time"]
            if not isinstance(time, (datetime, type(None))):
                return False

        # Validate antenna quality
        if "antenna_quality" in parameters:
            q = parameters["antenna_quality"]
            if not isinstance(q, (int, float)) or q <= 0:
                return False

        return True


class TaurusASource(CosmicRadioSource):
    """
    Taurus A (Tau A) - Crab Nebula supernova remnant

    Standard flux coefficients: coeff1=3.794, coeff2=0.278
    """

    def __init__(self, cache_dir: str = None):
        super().__init__("Taurus A", cache_dir)
        self.coeff1 = 3.794
        self.coeff2 = 0.278

    def get_flux_density(
        self, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get flux density

        Args:
            frequency: Frequency in Hz
            time: Optional time (Taurus A has stable flux)

        Returns:
            Flux density in W/m²/Hz
        """
        # Convert frequency to GHz for flux calculation
        freq_ghz = frequency / 1e9

        # Standard flux formula
        log_term = self.coeff1 - self.coeff2 * np.log10(1000 * freq_ghz)
        flux_density = 10 ** (-26) * 10 ** (log_term)

        return flux_density

    def get_power(
        self, antenna_quality: float, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get received power in dB

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time (Taurus A has stable flux)

        Returns:
            Received power in dB
        """
        # Convert dB/K to linear K for calculation
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time)
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary containing frequency, time, antenna_quality

        Returns:
            True if parameters are valid
        """
        # Validate frequency
        if "frequency" in parameters:
            freq = parameters["frequency"]
            if not isinstance(freq, (int, float)) or freq <= 0:
                return False

        # Validate antenna quality
        if "antenna_quality" in parameters:
            q = parameters["antenna_quality"]
            if not isinstance(q, (int, float)) or q <= 0:
                return False

        return True


class CygnusASource(CosmicRadioSource):
    """
    Cygnus A (Cyg A) - Powerful radio galaxy

    Standard flux coefficients: coeff1=7.256, coeff2=1.279
    """

    def __init__(self, cache_dir: str = None):
        super().__init__("Cygnus A", cache_dir)
        self.coeff1 = 7.256
        self.coeff2 = 1.279

    def get_flux_density(
        self, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get flux density

        Args:
            frequency: Frequency in Hz
            time: Optional time (Cygnus A has stable flux)

        Returns:
            Flux density in W/m²/Hz
        """
        # Convert frequency to GHz for flux calculation
        freq_ghz = frequency / 1e9

        # Standard flux formula
        log_term = self.coeff1 - self.coeff2 * np.log10(1000 * freq_ghz)
        flux_density = 10 ** (-26) * 10 ** (log_term)

        return flux_density

    def get_power(
        self, antenna_quality: float, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get received power in dB

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time (Cygnus A has stable flux)

        Returns:
            Received power in dB
        """
        # Convert dB/K to linear K for calculation
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time)
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary containing frequency, time, antenna_quality

        Returns:
            True if parameters are valid
        """
        # Validate frequency
        if "frequency" in parameters:
            freq = parameters["frequency"]
            if not isinstance(freq, (int, float)) or freq <= 0:
                return False

        # Validate antenna quality
        if "antenna_quality" in parameters:
            q = parameters["antenna_quality"]
            if not isinstance(q, (int, float)) or q <= 0:
                return False

        return True


class OrionSource(CosmicRadioSource):
    """
    Orion A (Ori A) - Star forming region

    Standard flux coefficients: coeff1=3.317, coeff2=0.204
    """

    def __init__(self, cache_dir: str = None):
        super().__init__("Orion A", cache_dir)
        self.coeff1 = 3.317
        self.coeff2 = 0.204

    def get_flux_density(
        self, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get flux density

        Args:
            frequency: Frequency in Hz
            time: Optional time (Orion A has stable flux)

        Returns:
            Flux density in W/m²/Hz
        """
        # Convert frequency to GHz for flux calculation
        freq_ghz = frequency / 1e9

        # Standard flux formula
        log_term = self.coeff1 - self.coeff2 * np.log10(1000 * freq_ghz)
        flux_density = 10 ** (-26) * 10 ** (log_term)

        return flux_density

    def get_power(
        self, antenna_quality: float, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get received power in dB

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time (Orion A has stable flux)

        Returns:
            Received power in dB
        """
        # Convert dB/K to linear K for calculation
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time)
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary containing frequency, time, antenna_quality

        Returns:
            True if parameters are valid
        """
        # Validate frequency
        if "frequency" in parameters:
            freq = parameters["frequency"]
            if not isinstance(freq, (int, float)) or freq <= 0:
                return False

        # Validate antenna quality
        if "antenna_quality" in parameters:
            q = parameters["antenna_quality"]
            if not isinstance(q, (int, float)) or q <= 0:
                return False

        return True


class VirgoSource(CosmicRadioSource):
    """
    Virgo A (Vir A) - Virgo cluster radio galaxy

    Standard flux coefficients: coeff2=1.289, coeff1=6.541
    """

    def __init__(self, cache_dir: str = None):
        super().__init__("Virgo A", cache_dir)
        self.coeff1 = 6.541
        self.coeff2 = 1.289

    def get_flux_density(
        self, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get flux density

        Args:
            frequency: Frequency in Hz
            time: Optional time (Virgo A has stable flux)

        Returns:
            Flux density in W/m²/Hz
        """
        # Convert frequency to GHz for flux calculation
        freq_ghz = frequency / 1e9

        # Standard flux formula
        log_term = self.coeff1 - self.coeff2 * np.log10(1000 * freq_ghz)
        flux_density = 10 ** (-26) * 10 ** (log_term)

        return flux_density

    def get_power(
        self, antenna_quality: float, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get received power in dB

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time (Virgo A has stable flux)

        Returns:
            Received power in dB
        """
        # Convert dB/K to linear K for calculation
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time)
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary containing frequency, time, antenna_quality

        Returns:
            True if parameters are valid
        """
        # Validate frequency
        if "frequency" in parameters:
            freq = parameters["frequency"]
            if not isinstance(freq, (int, float)) or freq <= 0:
                return False

        # Validate antenna quality
        if "antenna_quality" in parameters:
            q = parameters["antenna_quality"]
            if not isinstance(q, (int, float)) or q <= 0:
                return False

        return True


class OmegaSource(CosmicRadioSource):
    """
    Omega A (Ome A) - Supernova remnant

    Standard flux coefficients: coeff1=4.056, coeff2=0.378
    """

    def __init__(self, cache_dir: str = None):
        super().__init__("Omega A", cache_dir)
        self.coeff1 = 4.056
        self.coeff2 = 0.378

    def get_flux_density(
        self, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get flux density

        Args:
            frequency: Frequency in Hz
            time: Optional time (Omega A has stable flux)

        Returns:
            Flux density in W/m²/Hz
        """
        # Convert frequency to GHz for flux calculation
        freq_ghz = frequency / 1e9

        # Standard flux formula
        log_term = self.coeff1 - self.coeff2 * np.log10(1000 * freq_ghz)
        flux_density = 10 ** (-26) * 10 ** (log_term)

        return flux_density

    def get_power(
        self, antenna_quality: float, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get received power in dB

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time (Omega A has stable flux)

        Returns:
            Received power in dB
        """
        # Convert dB/K to linear K for calculation
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time)
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary containing frequency, time, antenna_quality

        Returns:
            True if parameters are valid
        """
        # Validate frequency
        if "frequency" in parameters:
            freq = parameters["frequency"]
            if not isinstance(freq, (int, float)) or freq <= 0:
                return False

        # Validate antenna quality
        if "antenna_quality" in parameters:
            q = parameters["antenna_quality"]
            if not isinstance(q, (int, float)) or q <= 0:
                return False

        return True


class SunSource(CosmicRadioSource):
    """
    Sun (Sol) - Solar radio flux

    Wrapper to integrate existing solar radio flux functionality
    """

    def __init__(self, cache_dir: str = None):
        super().__init__("Sun", cache_dir)
        # Import existing solar calculator if available
        self.solar_calculator = None

    def get_flux_density(
        self, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get solar flux density

        Args:
            frequency: Frequency in Hz
            time: Optional time (uses current if not provided)

        Returns:
            Flux density in W/m²/Hz
        """
        # This would integrate with existing solar flux calculations
        # For now, provide basic implementation
        from radio_astronomy_calculator import RadioAstronomyCalculator

        if self.solar_calculator is None:
            self.solar_calculator = RadioAstronomyCalculator(
                cache_dir=str(self.cache_dir)
            )

        # Get NOAA data and interpolate
        phi1_sf1, phi2_sf2 = (
            self.solar_calculator.noaa_handler.get_latest_calibration_data()
        )
        flux_density = self.solar_calculator.interpolate_solar_flux(
            frequency, phi1_sf1, phi2_sf2
        )

        return flux_density

    def get_power(
        self, antenna_quality: float, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get received power in dB

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time

        Returns:
            Received power in dB
        """
        # Convert dB/K to linear K for calculation
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time)
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary containing frequency, time, antenna_quality

        Returns:
            True if parameters are valid
        """
        # Validate frequency
        if "frequency" in parameters:
            freq = parameters["frequency"]
            if not isinstance(freq, (int, float)) or freq <= 0:
                return False

        # Validate antenna quality
        if "antenna_quality" in parameters:
            q = parameters["antenna_quality"]
            if not isinstance(q, (int, float)) or q <= 0:
                return False

        return True


class MoonSource(CosmicRadioSource):
    """
    Moon - Lunar radio flux

    Thermal emission from lunar surface with temperature dependence
    """

    def __init__(self, cache_dir: str = None):
        super().__init__("Moon", cache_dir)
        self.moon_temperature = 230.0  # Average Moon temperature in Kelvin
        self.moon_diameter = 0.5  # Angular diameter in degrees

    def get_flux_density(
        self, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get lunar thermal flux density

        Args:
            frequency: Frequency in Hz
            time: Optional time (Moon temperature is relatively stable)

        Returns:
            Flux density in W/m²/Hz
        """
        # Calculate thermal flux density
        # This is a simplified model - actual lunar flux is more complex
        k = constants.k  # Boltzmann constant
        c = constants.c  # Speed of light

        # Approximate thermal flux density
        wavelength = c / frequency
        planck_law_part = (2 * constants.h * c**2) / (wavelength**5)
        exponential_part = 1 / (
            np.exp((constants.h * c) / (wavelength * k * self.moon_temperature)) - 1
        )
        spectral_radiance = planck_law_part * exponential_part

        # Solid angle of Moon (in steradians)
        moon_angular_radius = np.radians(self.moon_diameter / 2)
        solid_angle = np.pi * moon_angular_radius**2

        # Flux density (simplified)
        flux_density = spectral_radiance * solid_angle

        return flux_density

    def get_power(
        self, antenna_quality: float, frequency: float, time: Optional[datetime] = None
    ) -> float:
        """
        Get received power in dB

        Args:
            antenna_quality: Antenna quality factor Q in dB/K
            frequency: Frequency in Hz
            time: Optional time (Moon temperature is relatively stable)

        Returns:
            Received power in dB
        """
        # Convert dB/K to linear K for calculation
        Q_linear = 10 ** (antenna_quality / 10)
        flux_density = self.get_flux_density(frequency, time)
        return self.calculate_power_dB(Q_linear, frequency, flux_density)

    def validate_parameters(self, parameters: Dict) -> bool:
        """
        Validate calculation parameters

        Args:
            parameters: Dictionary containing frequency, time, antenna_quality

        Returns:
            True if parameters are valid
        """
        # Validate frequency
        if "frequency" in parameters:
            freq = parameters["frequency"]
            if not isinstance(freq, (int, float)) or freq <= 0:
                return False

        # Validate antenna quality
        if "antenna_quality" in parameters:
            q = parameters["antenna_quality"]
            if not isinstance(q, (int, float)) or q <= 0:
                return False

        return True


def create_cosmic_source(source_name: str, cache_dir: str = None) -> CosmicRadioSource:
    """
    Factory function to create cosmic source instances

    Args:
        source_name: Name of the cosmic source
        cache_dir: Directory for caching calculations

    Returns:
        CosmicRadioSource instance

    Raises:
        ValueError: If source name is not recognized
    """
    sources = {
        "cassiopeia": CassiopeiaASource,
        "cassiopeia_a": CassiopeiaASource,
        "casa": CassiopeiaASource,
        "taurus": TaurusASource,
        "taurus_a": TaurusASource,
        "taua": TaurusASource,
        "cygnus": CygnusASource,
        "cygnus_a": CygnusASource,
        "cyga": CygnusASource,
        "orion": OrionSource,
        "orion_a": OrionSource,
        "oria": OrionSource,
        "virgo": VirgoSource,
        "virgo_a": VirgoSource,
        "vira": VirgoSource,
        "omega": OmegaSource,
        "omega_a": OmegaSource,
        "omea": OmegaSource,
        "sun": SunSource,
        "moon": MoonSource,
        "luna": MoonSource,
    }

    source_name_lower = source_name.lower().strip()

    if source_name_lower not in sources:
        available = ", ".join(sorted(set(sources.keys())))
        raise ValueError(
            f"Unknown cosmic source: '{source_name}'. Available sources: {available}"
        )

    source_class = sources[source_name_lower]
    return source_class(cache_dir=cache_dir)

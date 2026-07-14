"""
Solar Astronomy Calculator Package

Complete solution for radio astronomy calculations including:
- Solar position calculations with JPL DE421 ephemeris
- Cosmic radio source flux densities
- Atmospheric attenuation models (ITU-R P.676-11)
- Quality factor measurements
- CLI interfaces for field technicians
"""

__version__ = "1.0.0"
__author__ = "Radio Astronomy Development Team"

# Core calculator
from .radio_astronomy_calculator import RadioAstronomyCalculator

# Cosmic sources
from .cosmic_sources import (
    CosmicRadioSource,
    CassiopeiaASource,
    TaurusASource,
    CygnusASource,
    OrionSource,
    VirgoSource,
    OmegaSource,
    SunSource,
    MoonSource,
    create_cosmic_source,
)

# Atmospheric models
from .atmospheric_models import (
    AtmosphericAttenuationModel,
    create_standard_atmospheric_model,
)

# Flux calculations
from .flux_calculator import FluxDensityCalculator, create_flux_calculator

# Configuration
from .configuration import get_configuration_manager, reload_configuration

# CLI interfaces
from .solar_q_cli import SolarQCLI
from .cosmic_q_cli import CosmicQCLI

__all__ = [
    # Calculator
    "RadioAstronomyCalculator",
    # Sources
    "CosmicRadioSource",
    "CassiopeiaASource",
    "TaurusASource",
    "CygnusASource",
    "OrionSource",
    "VirgoSource",
    "OmegaSource",
    "SunSource",
    "MoonSource",
    "create_cosmic_source",
    # Atmospheric models
    "AtmosphericAttenuationModel",
    "create_standard_atmospheric_model",
    # Flux calculations
    "FluxDensityCalculator",
    "create_flux_calculator",
    # Configuration
    "get_configuration_manager",
    "reload_configuration",
    # CLI interfaces
    "SolarQCLI",
    "CosmicQCLI",
]

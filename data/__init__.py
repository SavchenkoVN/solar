"""
Data and configuration files for solar astronomy calculator

Contains:
- Source configurations (sources_config.json)
- Cache directories (cache/)

Ephemeris data (de421.bsp) is downloaded on demand by Skyfield into
<cache_dir>/.skyfield_cache/de421.bsp, not stored under data/.
"""

__version__ = "1.0.0"

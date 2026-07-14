"""
Setup configuration for Solar Astronomy Calculator Module

Usage:
    python setup.py develop    # Install in development mode
    python setup.py install    # Install normally
"""

from setuptools import setup, find_packages
from pathlib import Path

# Read README for long description
readme_path = Path(__file__).parent / "README.md"
with open(readme_path, "r", encoding="utf-8") as f:
    long_description = f.read()

# Read requirements
requirements_path = Path(__file__).parent / "requirements.txt"
with open(requirements_path, "r", encoding="utf-8") as f:
    requirements = [
        line.strip() for line in f if line.strip() and not line.startswith("#")
    ]

setup(
    name="solar-astronomy-calculator",
    version="1.0.1",
    author="Radio Astronomy Computing Team",
    author_email="support@radio-astronomy-team.org",
    description="Comprehensive radio astronomy package with solar cosmic sources and ITU-R P.676-11 atmospheric models",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/radio-astronomy-team/solar-astronomy-calculator",
    packages=find_packages(where="src", include=["solar_astronomy_calculator*"]),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Science/Research",
        "Topic :: Scientific/Engineering :: Astronomy",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.8",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
        ],
        "docs": [
            "sphinx>=4.0.0",
            "sphinx-rtd-theme>=1.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "solar-q=solar_astronomy_calculator.solar_q_cli:main",
            "cosmic-q=solar_astronomy_calculator.cosmic_q_cli:main",
        ],
    },
    include_package_data=True,
    package_data={
        "solar_astronomy_calculator": [
            "data/*.json",
            "data/cache/*",
            "data/ephemeris/*",
        ],
    },
    zip_safe=False,
    keywords="astronomy radio solar cosmic flux quality factor atmospheric attenuation ITU-R",
    project_urls={
        "Bug Reports": "https://github.com/radio-astronomy-team/solar-astronomy-calculator/issues",
        "Source": "https://github.com/radio-astronomy-team/solar-astronomy-calculator",
        "Documentation": "https://github.com/radio-astronomy-team/solar-astronomy-calculator/wiki",
    },
)

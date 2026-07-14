"""
Cosmic Source Calculator - Validation Tests

Comprehensive validation of cosmic source calculations:
- Cassiopeia A validation test cases (±0.01dB tolerance required)
- All cosmic source flux density calculations
- Power calculation accuracy
- Configuration system validation
- Backward compatibility tests

Test Requirements:
Cassiopeia A test cases MUST pass with ±0.01dB tolerance:
- Antenna: 12m diameter (Кассиопея)
- Test 1: f=637.5MHz, Q=16.92dB/K → 2.48dB
- Test 2: f=1022.5MHz, Q=19.02dB/K → 1.28dB
- Test 3: f=2250MHz, Q=24.6dB/K → 0.58dB
"""

import unittest
import numpy as np
from datetime import datetime, timedelta
import time


class TestCosmicSources(unittest.TestCase):
    """Test cosmic radio source implementations"""

    def setUp(self):
        """Setup test fixtures"""
        from cosmic_sources import create_cosmic_source

        self.create_source = create_cosmic_source

    def test_cassiopeia_flux_density(self):
        """Test Cassiopeia A flux density calculations"""
        source = self.create_source("cassiopeia_a")

        # Test at reference frequencies
        freq_mhz = 637.5
        freq_hz = freq_mhz * 1e6
        flux = source.get_flux_density(freq_hz)

        self.assertIsInstance(flux, float, "Flux density should be float")
        self.assertGreater(flux, 0, "Flux density should be positive")

    def test_cassiopeia_power_calculation(self):
        """Test Cassiopeia A power calculation"""
        source = self.create_source("cassiopeia_a")

        # Test case 1: f=637.5MHz, Q=16.92dB/K
        freq_mhz = 637.5
        quality_dB = 16.92
        freq_hz = freq_mhz * 1e6

        power_dB = source.get_power(quality_dB, freq_hz)

        self.assertIsInstance(power_dB, float, "Power should be float")
        self.assertGreater(power_dB, 0, "Power should be positive")

    def test_taurus_flux_density(self):
        """Test Taurus A flux density calculations"""
        source = self.create_source("taurus_a")

        freq_mhz = 1022.5
        freq_hz = freq_mhz * 1e6
        flux = source.get_flux_density(freq_hz)

        self.assertEqual(source.coeff1, 3.794, "Taurus A coeff1 should be 3.794")
        self.assertEqual(source.coeff2, 0.278, "Taurus A coeff2 should be 0.278")
        self.assertGreater(flux, 0, "Flux density should be positive")

    def test_cygnus_flux_density(self):
        """Test Cygnus A flux density calculations"""
        source = self.create_source("cygnus_a")

        freq_mhz = 2250.0
        freq_hz = freq_mhz * 1e6
        flux = source.get_flux_density(freq_hz)

        self.assertEqual(source.coeff1, 7.256, "Cygnus A coeff1 should be 7.256")
        self.assertEqual(source.coeff2, 1.279, "Cygnus A coeff2 should be 1.279")
        self.assertGreater(flux, 0, "Flux density should be positive")

    def test_orion_flux_density(self):
        """Test Orion A flux density calculations"""
        source = self.create_source("orion_a")

        self.assertEqual(source.coeff1, 3.317, "Orion A coeff1 should be 3.317")
        self.assertEqual(source.coeff2, 0.204, "Orion A coeff2 should be 0.204")

    def test_virgo_flux_density(self):
        """Test Virgo A flux density calculations"""
        source = self.create_source("virgo_a")

        self.assertEqual(source.coeff1, 6.541, "Virgo A coeff1 should be 6.541")
        self.assertEqual(source.coeff2, 1.289, "Virgo A coeff2 should be 1.289")

    def test_omega_flux_density(self):
        """Test Omega A flux density calculations"""
        source = self.create_source("omega_a")

        self.assertEqual(source.coeff1, 4.056, "Omega A coeff1 should be 4.056")
        self.assertEqual(source.coeff2, 0.378, "Omega A coeff2 should be 0.378")

    def test_source_parameter_validation(self):
        """Test parameter validation for cosmic sources"""
        source = self.create_source("cassiopeia_a")

        # Valid parameters
        valid_params = {
            "frequency": 637.5e6,
            "antenna_quality": 16.92,
            "time": datetime.now(),
        }
        self.assertTrue(
            source.validate_parameters(valid_params), "Valid parameters should pass"
        )

        # Invalid frequency
        invalid_params = {"frequency": -637.5e6, "antenna_quality": 16.92}
        self.assertFalse(
            source.validate_parameters(invalid_params), "Invalid frequency should fail"
        )

        # Invalid quality
        invalid_params = {"frequency": 637.5e6, "antenna_quality": -16.92}
        self.assertFalse(
            source.validate_parameters(invalid_params), "Invalid quality should fail"
        )

    def test_source_factory_function(self):
        """Test cosmic source factory function"""
        # Test valid source names
        valid_sources = [
            "cassiopeia",
            "cassiopeia_a",
            "casa",
            "taurus",
            "taurus_a",
            "taua",
            "cygnus",
            "cygnus_a",
            "cyga",
            "orion",
            "orion_a",
            "oria",
            "virgo",
            "virgo_a",
            "vira",
            "omega",
            "omega_a",
            "omea",
            "sun",
            "moon",
        ]

        for source_name in valid_sources:
            try:
                source = self.create_source(source_name)
                self.assertIsNotNone(
                    source, f"Source '{source_name}' should be created"
                )
            except ValueError:
                self.fail(f"Source '{source_name}' should be valid")

        # Test invalid source name
        with self.assertRaises(ValueError):
            self.create_source("invalid_source")

    def test_temporal_correction_cassiopeia(self):
        """Test temporal correction for Cassiopeia A"""
        source = self.create_source("cassiopeia_a")

        freq_hz = 637.5e6

        # Get flux for different times
        time_2021 = datetime(2021, 1, 1)
        time_1980 = datetime(1980, 1, 1)
        time_2030 = datetime(2030, 1, 1)

        flux_2021 = source.get_flux_density(freq_hz, time_2021)
        flux_1980 = source.get_flux_density(freq_hz, time_1980)
        flux_2030 = source.get_flux_density(freq_hz, time_2030)

        # Temporal correction should change flux
        self.assertNotEqual(
            flux_2021, flux_1980, "Temporal correction should change flux over time"
        )
        self.assertNotEqual(
            flux_2021, flux_2030, "Temporal correction should change flux over time"
        )

        # Going backward in time (1980) should give higher flux
        self.assertGreater(
            flux_1980, flux_2021, "Going backward in time should increase flux"
        )

        # Going forward in time (2030) should give lower flux
        self.assertLess(
            flux_2030, flux_2021, "Going forward in time should decrease flux"
        )


class TestCassiopeiaValidation(unittest.TestCase):
    """
    Cassiopeia A Validation Tests

    Test cases for 12m diameter (Кассиопея) antenna:
    - Test 1: f=637.5MHz, Q=16.92dB/K → 2.48dB
    - Test 2: f=1022.5MHz, Q=19.02dB/K → 1.28dB
    - Test 3: f=2250MHz, Q=24.6dB/K → 0.58dB

    ALL TESTS MUST PASS WITH ±0.01DB TOLERANCE
    """

    def setUp(self):
        """Setup test fixtures"""
        from flux_calculator import create_flux_calculator
        from cosmic_sources import CassiopeiaASource

        self.flux_calculator = create_flux_calculator()
        self.cassiopeia = CassiopeiaASource()

        self.tolerance = 0.01  # dB

    def test_cassiopeia_test_case_1(self):
        """
        Test Case 1: f=637.5MHz, Q=16.92dB/K → 2.48dB

        Expected result: 2.48 ± 0.01 dB
        """
        freq_mhz = 637.5
        freq_hz = freq_mhz * 1e6
        quality_dB = 16.92
        expected_dB = 2.48

        # Calculate power
        calculated_dB = self.cassiopeia.get_power(quality_dB, freq_hz)

        # Validate within tolerance
        difference_dB = abs(calculated_dB - expected_dB)

        self.assertLessEqual(
            difference_dB,
            self.tolerance,
            f"Power {calculated_dB:.3f} dB exceeds tolerance "
            f"({expected_dB:.2f} ± {self.tolerance} dB). "
            f"Difference: {difference_dB:.3f} dB",
        )

        print(
            f"✓ Test 1 Passed: {calculated_dB:.3f} dB (expected {expected_dB:.2f} dB)"
        )

    def test_cassiopeia_test_case_2(self):
        """
        Test Case 2: f=1022.5MHz, Q=19.02dB/K → 1.28dB

        Expected result: 1.28 ± 0.01 dB
        """
        freq_mhz = 1022.5
        freq_hz = freq_mhz * 1e6
        quality_dB = 19.02
        expected_dB = 1.28

        # Calculate power
        calculated_dB = self.cassiopeia.get_power(quality_dB, freq_hz)

        # Validate within tolerance
        difference_dB = abs(calculated_dB - expected_dB)

        self.assertLessEqual(
            difference_dB,
            self.tolerance,
            f"Power {calculated_dB:.3f} dB exceeds tolerance "
            f"({expected_dB:.2f} ± {self.tolerance} dB). "
            f"Difference: {difference_dB:.3f} dB",
        )

        print(
            f"✓ Test 2 Passed: {calculated_dB:.3f} dB (expected {expected_dB:.2f} dB)"
        )

    def test_cassiopeia_test_case_3(self):
        """
        Test Case 3: f=2250MHz, Q=24.6dB/K → 0.58dB

        Expected result: 0.58 ± 0.01 dB
        """
        freq_mhz = 2250.0
        freq_hz = freq_mhz * 1e6
        quality_dB = 24.6
        expected_dB = 0.58

        # Calculate power
        calculated_dB = self.cassiopeia.get_power(quality_dB, freq_hz)

        # Validate within tolerance
        difference_dB = abs(calculated_dB - expected_dB)

        self.assertLessEqual(
            difference_dB,
            self.tolerance,
            f"Power {calculated_dB:.3f} dB exceeds tolerance "
            f"({expected_dB:.2f} ± {self.tolerance} dB). "
            f"Difference: {difference_dB:.3f} dB",
        )

        print(
            f"✓ Test 3 Passed: {calculated_dB:.3f} dB (expected {expected_dB:.2f} dB)"
        )

    def test_all_cassiopeia_test_cases(self):
        """
        Run all Cassiopeia A validation test cases with performance check

        Performance requirement: Calculation < 1ms for single calculation
        """
        test_cases = [
            {"freq_mhz": 637.5, "quality_dB": 16.92, "expected_dB": 2.48},
            {"freq_mhz": 1022.5, "quality_dB": 19.02, "expected_dB": 1.28},
            {"freq_mhz": 2250.0, "quality_dB": 24.6, "expected_dB": 0.58},
        ]

        max_calc_time_ms = 1.0  # Performance requirement

        for i, test_case in enumerate(test_cases, 1):
            # Measure performance
            start_time = time.time()

            freq_hz = test_case["freq_mhz"] * 1e6
            calculated_dB = self.cassiopeia.get_power(test_case["quality_dB"], freq_hz)

            calc_time_ms = (time.time() - start_time) * 1000

            # Check performance
            self.assertLessEqual(
                calc_time_ms,
                max_calc_time_ms,
                f"Calculation time {calc_time_ms:.3f} ms exceeds "
                f"requirement ({max_calc_time_ms} ms)",
            )

            # Check accuracy
            difference_dB = abs(calculated_dB - test_case["expected_dB"])
            self.assertLessEqual(
                difference_dB,
                self.tolerance,
                f"Test case {i} failed accuracy check: "
                f"{calculated_dB:.3f} dB vs "
                f"{test_case['expected_dB']:.2f} dB ± "
                f"{self.tolerance} dB",
            )

            print(
                f"✓ Test case {i}: {calculated_dB:.3f} dB "
                f"(expected {test_case['expected_dB']:.2f} dB, "
                f"time: {calc_time_ms:.3f} ms)"
            )


class TestAtmosphericModels(unittest.TestCase):
    """Test atmospheric attenuation models"""

    def setUp(self):
        """Setup test fixtures"""
        from atmospheric_models import (
            AtmosphericAttenuationModel,
            create_standard_atmospheric_model,
        )

        self.atmospheric_model = create_standard_atmospheric_model()

    def test_atmospheric_initialization(self):
        """Test atmospheric model initialization"""
        self.assertEqual(
            self.atmospheric_model.pressure,
            1013.15,
            "Standard pressure should be 1013.15 hPa",
        )
        self.assertEqual(
            self.atmospheric_model.water_vapor_density,
            7.5,
            "Standard water vapor density should be 7.5 g/m³",
        )
        self.assertEqual(
            self.atmospheric_model.temperature,
            288.15,
            "Standard temperature should be 288.15 K",
        )

    def test_specific_attenuation_calculation(self):
        """Test specific attenuation calculation"""
        freq_ghz = 20.0  # 20 GHz
        freq_hz = freq_ghz * 1e9

        attenuation = self.atmospheric_model.get_specific_attenuation(freq_hz)

        self.assertIsInstance(attenuation, float, "Attenuation should be float")
        self.assertGreater(attenuation, 0, "Attenuation should be positive")
        self.assertLess(attenuation, 1.0, "Attenuation for 20GHz should be < 1 dB/km")

    def test_path_attenuation_calculation(self):
        """Test path attenuation calculation"""
        freq_ghz = 20.0
        freq_hz = freq_ghz * 1e9
        elevation_deg = 22.0

        path_attenuation = self.atmospheric_model.get_path_attenuation(
            freq_hz, elevation_deg
        )

        self.assertIsInstance(
            path_attenuation, float, "Path attenuation should be float"
        )
        self.assertGreater(path_attenuation, 0, "Path attenuation should be positive")

    def test_array_frequency_support(self):
        """Test array frequency input support"""
        freqs_ghz = np.array([15.0, 20.0, 25.0])
        freqs_hz = freqs_ghz * 1e9

        attenuations = self.atmospheric_model.get_specific_attenuation(freqs_hz)

        self.assertEqual(
            len(attenuations),
            len(freqs_ghz),
            "Should return attenuation for all frequencies",
        )
        self.assertTrue(np.all(attenuations > 0), "All attenuations should be positive")


class TestFluxCalculator(unittest.TestCase):
    """Test flux density calculator"""

    def setUp(self):
        """Setup test fixtures"""
        from flux_calculator import create_flux_calculator

        self.flux_calculator = create_flux_calculator()

    def test_flux_density_calculation(self):
        """Test flux density calculation"""
        freq_mhz = 637.5
        freq_hz = freq_mhz * 1e6
        coeff1 = 7.256
        coeff2 = 1.279

        flux_density = self.flux_calculator.calculate_flux_density(
            freq_hz, coeff1, coeff2
        )

        self.assertIsInstance(flux_density, float, "Flux density should be float")
        self.assertGreater(flux_density, 0, "Flux density should be positive")
        self.assertLess(flux_density, 1e-20, "Flux density should be < 1e-20 W/m²/Hz")

    def test_power_calculation(self):
        """Test power calculation"""
        freq_mhz = 637.5
        freq_hz = freq_mhz * 1e6
        quality_dB = 16.92
        coeff1 = 7.256
        coeff2 = 1.279

        flux_density = self.flux_calculator.calculate_flux_density(
            freq_hz, coeff1, coeff2
        )
        power_dB = self.flux_calculator.calculate_power_dB_from_Q_dB(
            quality_dB, freq_hz, flux_density
        )

        self.assertIsInstance(power_dB, float, "Power should be float")
        self.assertGreater(power_dB, 0, "Power should be positive")

    def test_wavelength_calculation(self):
        """Test wavelength calculation"""
        freq_ghz = 20.0
        freq_hz = freq_ghz * 1e9
        wavelength = self.flux_calculator.calculate_wavelength(freq_hz)

        import scipy.constants as constants

        expected_wavelength = constants.c / (20e9)  # c/f

        self.assertAlmostEqual(
            wavelength,
            expected_wavelength,
            places=6,
            msg="Wavelength calculation should match c/f",
        )
        self.assertAlmostEqual(
            wavelength * 100,
            1.5,
            places=1,
            msg="Wavelength for 20GHz should be ~1.5 cm",
        )


class TestConfiguration(unittest.TestCase):
    """Test configuration management system"""

    def setUp(self):
        """Setup test fixtures"""
        from configuration import ConfigurationManager
        from configuration import get_configuration_manager

        self.config_manager = get_configuration_manager()
        self.new_config_manager = ConfigurationManager()

    def test_configuration_loading(self):
        """Test configuration loading"""
        config = self.config_manager.load_configuration()

        self.assertIn(
            "cosmic_sources", config, "Configuration should contain cosmic_sources"
        )
        self.assertIn("atmospheric", config, "Configuration should contain atmospheric")
        self.assertIn("antenna", config, "Configuration should contain antenna")
        self.assertIn("calculation", config, "Configuration should contain calculation")

    def test_source_configuration_access(self):
        """Test accessing source configurations"""
        # Test exact match
        cassiopeia_config = self.config_manager.get_source_config("cassiopeia_a")
        self.assertIsNotNone(cassiopeia_config, "Cassiopeia A config should be found")
        self.assertEqual(
            cassiopeia_config["name"],
            "Cassiopeia A",
            "Cassiopeia A name should be correct",
        )
        self.assertEqual(
            cassiopeia_config["coeff1"], 7.256, "Cassiopeia A coeff1 should be 7.256"
        )

        # Test alias match
        casa_config = self.config_manager.get_source_config("casa")
        self.assertIsNotNone(casa_config, "CASA alias should work")
        self.assertEqual(
            casa_config["name"], "Cassiopeia A", "CASA should resolve to Cassiopeia A"
        )

    def test_configuration_validation(self):
        """Test configuration validation"""
        config = self.config_manager.load_configuration()
        is_valid = self.config_manager.validate_configuration(config)

        self.assertTrue(is_valid, "Default configuration should be valid")

    def test_list_available_sources(self):
        """Test listing available sources"""
        sources = self.config_manager.list_available_sources()

        self.assertIn("cassiopeia_a", sources, "Cassiopeia A should be in sources list")
        self.assertIn("taurus_a", sources, "Taurus A should be in sources list")
        self.assertIn("sun", sources, "Sun should be in sources list")
        self.assertIn("moon", sources, "Moon should be in sources list")


class TestBackwardCompatibility(unittest.TestCase):
    """Test backward compatibility with existing solar_q_cli"""

    def test_solar_imports_available(self):
        """Test that existing solar imports still work"""
        try:
            # Import directly from radio_astronomy_calculator module
            from radio_astronomy_calculator import (
                RadioAstronomyCalculator,
                NOAASolarDataHandler,
                SunPositionCalculator,
            )

            self.assertIsNotNone(
                RadioAstronomyCalculator,
                "RadioAstronomyCalculator should be importable",
            )
            self.assertIsNotNone(
                NOAASolarDataHandler, "NOAASolarDataHandler should be importable"
            )
            self.assertIsNotNone(
                SunPositionCalculator, "SunPositionCalculator should be importable"
            )

        except ImportError as e:
            self.fail(f"Backward compatibility broken: {e}")

    def test_cosmic_imports_available(self):
        """Test that new cosmic imports work"""
        try:
            # Import directly from modules since we're in test environment
            from cosmic_sources import CosmicRadioSource, CassiopeiaASource
            from atmospheric_models import AtmosphericAttenuationModel
            from flux_calculator import FluxDensityCalculator
            from configuration import ConfigurationManager

            self.assertIsNotNone(
                CosmicRadioSource, "CosmicRadioSource should be importable"
            )
            self.assertIsNotNone(
                CassiopeiaASource, "CassiopeiaASource should be importable"
            )
            self.assertIsNotNone(
                AtmosphericAttenuationModel,
                "AtmosphericAttenuationModel should be importable",
            )
            self.assertIsNotNone(
                FluxDensityCalculator, "FluxDensityCalculator should be importable"
            )
            self.assertIsNotNone(
                ConfigurationManager, "ConfigurationManager should be importable"
            )

        except ImportError as e:
            self.fail(f"Cosmic imports broken: {e}")

    def test_solar_calculator_functionality(self):
        """Test that solar calculator still works"""
        try:
            # Import directly from radio_astronomy_calculator module
            from radio_astronomy_calculator import RadioAstronomyCalculator

            calc = RadioAstronomyCalculator(beam_width_deg=0.7)
            quality = calc.calculate_system_quality(
                p2=1.1, p1=1.0, freq=20e9, elevation_angle=22
            )

            self.assertIsInstance(quality, float, "Quality should be float")
            self.assertGreater(quality, 0, "Quality should be positive")

        except Exception as e:
            self.fail(f"Solar calculator functionality broken: {e}")


def run_all_validation_tests():
    """Run all validation tests"""
    print("=" * 70)
    print("COSMIC SOURCE CALCULATOR - VALIDATION TESTS")
    print("=" * 70)
    print()

    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestCosmicSources))
    suite.addTests(loader.loadTestsFromTestCase(TestCassiopeiaValidation))
    suite.addTests(loader.loadTestsFromTestCase(TestAtmosphericModels))
    suite.addTests(loader.loadTestsFromTestCase(TestFluxCalculator))
    suite.addTests(loader.loadTestsFromTestCase(TestConfiguration))
    suite.addTests(loader.loadTestsFromTestCase(TestBackwardCompatibility))

    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Print summary
    print()
    print("=" * 70)
    print("VALIDATION TEST SUMMARY")
    print("=" * 70)
    print(f"Total tests:  {result.testsRun}")
    print(
        f"Passed:       {result.testsRun - len(result.failures) - len(result.errors)}"
    )
    print(f"Failed:       {len(result.failures)}")
    print(f"Errors:       {len(result.errors)}")
    print(f"Skipped:      {len(result.skipped)}")
    print()

    if result.wasSuccessful():
        print("ALL VALIDATION TESTS PASSED")
        return True
    else:
        print("SOME VALIDATION TESTS FAILED")
        return False


if __name__ == "__main__":
    success = run_all_validation_tests()
    exit(0 if success else 1)

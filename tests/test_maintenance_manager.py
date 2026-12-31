
import math
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.maintenance_manager import MaintenanceManager


class TestMaintenanceManager(unittest.TestCase):

    def setUp(self):
        self.manager = MaintenanceManager()

    def test_critical_status(self):
        for rul in [0, 5, 10]:
            with self.subTest(rul=rul):
                result = self.manager.get_recommendation(rul)

                self.assertEqual(
                    result["status"],
                    "Critical",
                )

                self.assertEqual(
                    result["recommendation"],
                    "Immediate inspection; prioritize maintenance.",
                )

    def test_severe_warning_status(self):
        for rul in [10.1, 15, 20]:
            with self.subTest(rul=rul):
                result = self.manager.get_recommendation(rul)

                self.assertEqual(
                    result["status"],
                    "Severe Warning",
                )

                self.assertEqual(
                    result["recommendation"],
                    "Urgent maintenance assessment required.",
                )

    def test_warning_status(self):
        for rul in [20.1, 30, 40]:
            with self.subTest(rul=rul):
                result = self.manager.get_recommendation(rul)

                self.assertEqual(
                    result["status"],
                    "Warning",
                )

                self.assertEqual(
                    result["recommendation"],
                    "Schedule maintenance soon; increase monitoring.",
                )

    def test_caution_status(self):
        for rul in [40.1, 60, 75]:
            with self.subTest(rul=rul):
                result = self.manager.get_recommendation(rul)

                self.assertEqual(
                    result["status"],
                    "Caution",
                )

                self.assertEqual(
                    result["recommendation"],
                    "Continue enhanced condition monitoring.",
                )

    def test_normal_status(self):
        for rul in [75.1, 100, 125]:
            with self.subTest(rul=rul):
                result = self.manager.get_recommendation(rul)

                self.assertEqual(
                    result["status"],
                    "Normal",
                )

                self.assertEqual(
                    result["recommendation"],
                    "Continue routine condition monitoring.",
                )

    def test_invalid_types(self):
        invalid_inputs = [
            "20",
            True,
            False,
            None,
        ]

        for rul in invalid_inputs:
            with self.subTest(rul=rul):
                with self.assertRaises(TypeError):
                    self.manager.get_recommendation(rul)

    def test_invalid_values(self):
        invalid_inputs = [
            -1,
            126,
            math.nan,
            math.inf,
            -math.inf,
        ]

        for rul in invalid_inputs:
            with self.subTest(rul=rul):
                with self.assertRaises(ValueError):
                    self.manager.get_recommendation(rul)

    def test_return_structure(self):
        result = self.manager.get_recommendation(10)

        self.assertEqual(
            set(result.keys()),
            {"status", "recommendation"},
        )

        self.assertIsInstance(
            result["status"],
            str,
        )

        self.assertIsInstance(
            result["recommendation"],
            str,
        )

    def test_boundary_values(self):
        expected_statuses = {
            0: "Critical",
            10: "Critical",
            10.1: "Severe Warning",
            20: "Severe Warning",
            20.1: "Warning",
            40: "Warning",
            40.1: "Caution",
            75: "Caution",
            75.1: "Normal",
            125: "Normal",
        }

        for rul, expected_status in expected_statuses.items():
            with self.subTest(rul=rul):
                result = self.manager.get_recommendation(rul)

                self.assertEqual(
                    result["status"],
                    expected_status,
                )


    def test_oversized_integer_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.manager.get_recommendation(10**400)


if __name__ == "__main__":
    unittest.main()

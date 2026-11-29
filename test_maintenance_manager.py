
import unittest
import math
from src.maintenance_manager import MaintenanceManager


class TestMaintenanceManager(unittest.TestCase):
    def setUp(self):
        self.manager = MaintenanceManager()

    def test_critical_status(self):
        for rul in [0, 15]:
            result = self.manager.get_recommendation(rul)
            self.assertEqual(result["status"], "Critical")

    def test_warning_status(self):
        for rul in [15.1, 40]:
            result = self.manager.get_recommendation(rul)
            self.assertEqual(result["status"], "Warning")

    def test_normal_status(self):
        for rul in [40.1, 125]:
            result = self.manager.get_recommendation(rul)
            self.assertEqual(result["status"], "Normal monitoring")

    def test_invalid_types(self):
        for rul in ["20", True, None]:
            with self.subTest(rul=rul):
                with self.assertRaises(TypeError):
                    self.manager.get_recommendation(rul)

    def test_invalid_values(self):
        for rul in [-1, 126, math.nan, math.inf, -math.inf]:
            with self.subTest(rul=rul):
                with self.assertRaises(ValueError):
                    self.manager.get_recommendation(rul)

    def test_return_structure(self):
        result = self.manager.get_recommendation(10)
        self.assertIn("status", result)
        self.assertIn("recommendation", result)
        self.assertIsInstance(result["recommendation"], str)


if __name__ == "__main__":
    unittest.main()

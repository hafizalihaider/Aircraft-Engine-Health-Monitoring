
import math
from numbers import Real


class MaintenanceManager:
    def get_recommendation(self, predicted_rul):
        if isinstance(predicted_rul, bool) or not isinstance(predicted_rul, Real):
            raise TypeError("Predicted RUL must be a numerical value")

        if not math.isfinite(predicted_rul) or not 0 <= predicted_rul <= 125:
            raise ValueError("Predicted RUL must be finite and between 0 and 125")

        if predicted_rul <= 15:
            status = "Critical"
            recommendation = "Immediate inspection; prioritize maintenance"

        elif predicted_rul <= 40:
            status = "Warning"
            recommendation = "Schedule maintenance soon"

        else:
            status = "Normal monitoring"
            recommendation = "Continue monitoring engine condition"

        return {
            "status": status,
            "recommendation": recommendation
        }


import math
from numbers import Real


class MaintenanceManager:
    def get_recommendation(self, predicted_rul):
        if isinstance(predicted_rul, bool) or not isinstance(predicted_rul, Real):
            raise TypeError("Predicted RUL must be a numerical value.")

        try:
            predicted_rul = float(predicted_rul)
        except OverflowError as error:
            raise ValueError(
                "Predicted RUL must be finite and between 0 and 125."
            ) from error

        if not math.isfinite(predicted_rul) or not 0 <= predicted_rul <= 125:
            raise ValueError("Predicted RUL must be finite and between 0 and 125.")

        if predicted_rul <= 10:
            status = "Critical"
            recommendation = "Immediate inspection; prioritize maintenance."

        elif predicted_rul <= 20:
            status = "Severe Warning"
            recommendation = "Urgent maintenance assessment required."

        elif predicted_rul <= 40:
            status = "Warning"
            recommendation = "Schedule maintenance soon; increase monitoring."

        elif predicted_rul <= 75:
            status = "Caution"
            recommendation = "Continue enhanced condition monitoring."

        else:
            status = "Normal"
            recommendation = "Continue routine condition monitoring."

        return {
            "status": status,
            "recommendation": recommendation
        }

"""
End-to-end automatic model selection workflow.

Pipeline:
1. Train all registered candidate models.
2. Compare candidates and select one model per dataset.
3. Verify candidate and selected model artifacts.
"""

import sys

from train_model import train_registered_models
from compare_model import main as compare_models
from verify_model import main as verify_models


def main():
    print("=" * 76)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("AUTOMATIC MODEL SELECTION PIPELINE")
    print("=" * 76)

    # Stage 1: Train candidate models
    print("\n[STAGE 1/3] TRAINING CANDIDATE MODELS")

    try:
        train_registered_models()
    except Exception as exc:
        print(
            f"\n[PIPELINE FAILED] Candidate training failed: "
            f"{type(exc).__name__}: {exc}"
        )
        return False

    # Stage 2: Compare and select models
    print("\n[STAGE 2/3] AUTOMATIC MODEL SELECTION")

    try:
        compare_models()
    except Exception as exc:
        print(
            f"\n[PIPELINE FAILED] Model selection failed: "
            f"{type(exc).__name__}: {exc}"
        )
        return False

    # Stage 3: Verify all artifacts
    print("\n[STAGE 3/3] MODEL ARTIFACT VERIFICATION")

    try:
        verified = verify_models()
    except Exception as exc:
        print(
            f"\n[PIPELINE FAILED] Verification raised an exception: "
            f"{type(exc).__name__}: {exc}"
        )
        return False

    if not verified:
        print("\n[PIPELINE FAILED] Model verification reported failures.")
        return False

    print("\n" + "=" * 76)
    print("[SUCCESS] AUTOMATIC MODEL SELECTION PIPELINE COMPLETED")
    print("All candidate models trained.")
    print("Best models selected independently for all four datasets.")
    print("All candidate and selected artifacts verified.")
    print("=" * 76)

    return True


if __name__ == "__main__":
    sys.exit(0 if main() else 1)

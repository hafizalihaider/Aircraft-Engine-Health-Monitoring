"""
Experimental candidate training, comparison, and verification workflow.

Pipeline:
1. Train and save all registered candidate models.
2. Compare candidates and generate experimental comparison reports.
3. Verify candidate and existing production model artifacts.

IMPORTANT:
Candidate artifacts may be overwritten during training.
The explicit --retrain-candidates flag is required to authorize this.
Production model artifacts are not modified by this workflow.
"""

import argparse
import sys

from train_model import train_registered_models
from compare_model import main as compare_models
from verify_model import main as verify_models


def parse_arguments(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Train experimental candidates, compare them, "
            "and verify model artifacts."
        )
    )

    parser.add_argument(
        "--retrain-candidates",
        action="store_true",
        help=(
            "Explicitly authorize retraining and replacing "
            "the existing candidate model artifacts."
        ),
    )

    return parser.parse_args(argv)


def main(argv=None):
    args = parse_arguments(argv)

    if not args.retrain_candidates:
        print(
            "\n[BLOCKED] Candidate training was not authorized."
        )
        print(
            "This workflow can overwrite existing candidate artifacts."
        )
        print(
            "To explicitly authorize candidate retraining, run:"
        )
        print(
            "python run_model_selection.py --retrain-candidates"
        )
        return False

    print("=" * 76)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("EXPERIMENTAL MODEL WORKFLOW")
    print("=" * 76)

    # Stage 1: Train candidate models
    print("\n[STAGE 1/3] TRAINING EXPERIMENTAL CANDIDATES")
    print(
        "[WARNING] Existing candidate artifacts may be replaced."
    )

    try:
        train_registered_models()
    except Exception as exc:
        print(
            f"\n[PIPELINE FAILED] Candidate training failed: "
            f"{type(exc).__name__}: {exc}"
        )
        return False

    # Stage 2: Experimental comparison
    print("\n[STAGE 2/3] EXPERIMENTAL MODEL COMPARISON")

    try:
        compare_models()
    except Exception as exc:
        print(
            f"\n[PIPELINE FAILED] Experimental comparison failed: "
            f"{type(exc).__name__}: {exc}"
        )
        return False

    # Stage 3: Artifact verification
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
        print(
            "\n[PIPELINE FAILED] Model verification reported failures."
        )
        return False

    print("\n" + "=" * 76)
    print("[SUCCESS] EXPERIMENTAL MODEL WORKFLOW COMPLETED")
    print("Candidate training completed successfully.")
    print("Experimental comparison completed successfully.")
    print("Candidate and production artifacts passed verification.")
    print("Experimental winners do not change production assignments.")
    print("=" * 76)

    return True


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
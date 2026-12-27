"""Verify Random Forest artifacts for all C-MAPSS subsets."""

from verify_models.common import verify_family


if __name__ == "__main__":
    verify_family("random_forest")
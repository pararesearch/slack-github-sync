#!/usr/bin/env python3
"""
One-time script to create stage labels in your GitHub repository.

Usage:
    python scripts/create_labels.py

Requires .env file with GitHub App credentials.
"""

import sys
import os

# Add parent directory to path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.github_app.client import ensure_labels_exist


STAGE_LABELS = {
    "stage:triage": "d4c5f9",
    "stage:ready-for-code": "0e8a16",
    "stage:in-progress": "fbca04",
    "stage:done": "006b75",
}


def main():
    print("Creating stage labels in your GitHub repository...")
    ensure_labels_exist(STAGE_LABELS)
    print("Done! Labels created:")
    for name, color in STAGE_LABELS.items():
        print(f"  - {name} (#{color})")


if __name__ == "__main__":
    main()

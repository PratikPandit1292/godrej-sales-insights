"""One-command pipeline: generate -> clean -> analyze -> weekly brief.

Usage (from the project root):
    python run_pipeline.py                  # full run
    python run_pipeline.py --skip-generate  # reuse existing data/raw/sales_raw.csv
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

STEPS = [
    ("generate", "src/generate_data.py"),
    ("clean", "src/clean.py"),
    ("analyze", "src/analyze.py"),
    ("brief", "src/weekly_brief.py"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the FMCG sales insights pipeline.")
    parser.add_argument("--skip-generate", action="store_true",
                        help="Reuse the existing raw CSV instead of regenerating it.")
    args = parser.parse_args()

    steps = [s for s in STEPS if not (args.skip_generate and s[0] == "generate")]
    total_start = time.time()

    for i, (name, script) in enumerate(steps, start=1):
        print(f"\n[{i}/{len(steps)}] {name}: {script}", flush=True)
        start = time.time()
        result = subprocess.run([sys.executable, script], cwd=ROOT)
        if result.returncode != 0:
            print(f"\nFAILED at step '{name}' (exit code {result.returncode}). Pipeline stopped.")
            return result.returncode
        print(f"    done in {time.time() - start:.1f}s")

    print(f"\nPipeline finished in {time.time() - total_start:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
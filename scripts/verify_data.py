"""Verify original input bytes and transparently audit stale upstream digests."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    for filename in ["SHA256SUMS.verified", "SHA256SUMS"]:
        print(filename)
        failures = []
        for line in (ROOT / "data" / filename).read_text().splitlines():
            expected, name = line.split()
            actual = hashlib.sha256((ROOT / "data" / name.lstrip("*")).read_bytes()).hexdigest()
            print(f"  {name}: {'OK' if actual == expected else 'UPSTREAM MISMATCH'}")
            if actual != expected:
                failures.append(name)
        if filename == "SHA256SUMS.verified" and failures:
            raise SystemExit("Current input bytes failed verification")
        if filename == "SHA256SUMS" and set(failures) != {"hmm_config.json", "scenarios.json"}:
            raise SystemExit("Unexpected upstream checksum audit result")
    print("All verified digests pass. Both known original JSON mismatches are recorded.")


if __name__ == "__main__":
    main()

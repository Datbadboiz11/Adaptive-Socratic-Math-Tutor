"""Warm line-oriented worker for bounded symbolic validation."""
import json
import sys

# Import SymPy before announcing readiness. The parent gives this cold start a
# separate budget so ordinary validation limits measure the request itself.
import sympy  # noqa: F401

from app.math_validator import assessment, validate


def main():
    sys.stdout.write(json.dumps({"worker_status": "ready"}) + "\n")
    sys.stdout.flush()

    for line in sys.stdin:
        try:
            data = json.loads(line)
            result = validate(data["problem"], data["steps"])
        except Exception:
            result = {
                "assessment": assessment("unverified", "cannot_verify"),
                "normalization": [],
                "progress": 0,
                "worker_status": "worker_failure",
            }
        sys.stdout.write(json.dumps(result, ensure_ascii=True, separators=(",", ":")) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()

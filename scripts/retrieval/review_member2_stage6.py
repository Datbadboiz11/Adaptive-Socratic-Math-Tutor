"""Compare two independent ratings of the blinded Stage 6 packet without modifying source artifacts."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT, ROOT / "backend"):
    sys.path.insert(0, str(folder))

from research.retrieval.dataset import json_bytes, sha256, write_new_bundle
from research.retrieval.stage6.ratings import compare_reviews, load_run, read_markdown_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--first", type=Path, required=True)
    parser.add_argument("--second", type=Path, required=True)
    for slot in ("first", "second"):
        parser.add_argument(f"--{slot}-reviewed-at", help="Confirmed completion time if the Markdown review omits it")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        packet, key, run = load_run(args.run)
        reviews, hashes, confirmed_times = [], {}, {}
        for slot, path in (("first", args.first), ("second", args.second)):
            data = path.read_bytes()
            content = data.decode("utf-8-sig")
            reviewed_at = getattr(args, f"{slot}_reviewed_at")
            if path.suffix.lower() == ".md":
                review = read_markdown_review(content, reviewed_at=reviewed_at)
                if reviewed_at is not None:
                    confirmed_times[slot] = review["reviewed_at"]
            else:
                if reviewed_at is not None:
                    raise ValueError("An external completion timestamp requires a Markdown review")
                review = json.loads(content)
            reviews.append(review)
            hashes[slot] = sha256(data)
        report = compare_reviews(*reviews, packet, key, frozen_test="experiment_lock_sha256" in run)
        report["review_files_sha256"] = hashes
        if confirmed_times:
            report["confirmed_review_times"] = confirmed_times
        write_new_bundle(args.output.parent, {args.output.name: json_bytes(report)})
        print(json.dumps({"status": report["status"], "output": str(args.output),
                          "formal_test_ready": report["formal_test_ready"]}))
        return 2 if report["conflicts"] else 0
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(2, "Stage 6 rating failed: " + str(error) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())

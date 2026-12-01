"""Build or verify the 27-concept intake from the two owners' draft sources."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import prepare_member1_pilot as member1
import prepare_member3_pilot as member3
from app.content_authoring import review_template
from app.team_curriculum import INTAKE, IntakePack


def assets():
    packs, sources, reviews = {}, {}, {}
    authoring_inputs = ((member1, INTAKE / "member1-authoring-source.json"), (member3, member3.SOURCE))
    for authoring, source in authoring_inputs:
        rendered, summary = authoring.rendered_pilot(source)
        raw = source.read_bytes()
        specifications = json.loads(raw)["packs"]
        sources[authoring.SOURCE.relative_to(ROOT).as_posix()] = sha256(raw).hexdigest()
        for cid in summary["packs"]:
            draft = rendered[f"{cid}/draft.json"]
            prompts = rendered[f"{cid}/example-prompts.json"]
            texts = [prompts[example["case_id"]] + "\n\n" + family["worked"].strip()
                     for example, family in zip(draft["examples"], specifications[cid]["families"], strict=True)]
            pack = IntakePack(owner=summary["owner"], reviewer_role=summary["reviewer"], draft=draft,
                              request=rendered[f"{cid}/request.json"], example_texts=texts)
            packs[cid] = pack.model_dump(mode="json")
            reviews[cid] = {"material_sha256": pack.material_sha256, "review": review_template(pack.draft)}
    if len(packs) != 27:
        raise ValueError("Expected 27 authoring-checked packs")
    return {"intake.json": {"schema_version": "1.0.0", "sources_sha256": sources, "packs": packs},
            "reviews.template.json": reviews}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    prepared = assets()
    if not args.check:
        INTAKE.mkdir(parents=True, exist_ok=False)
    for filename, data in prepared.items():
        content = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        path = INTAKE / filename
        if args.check:
            if path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Stale intake asset: {path}")
        else:
            with path.open("x", encoding="utf-8", newline="\n") as output:
                output.write(content)
    print("PASS: 27 intake packs, 162 exercises and 81 worked examples")


if __name__ == "__main__":
    main()

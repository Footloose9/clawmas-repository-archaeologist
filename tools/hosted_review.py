"""Execute one admitted review; persist results without overwriting history."""
import argparse
import json
from pathlib import Path
from inference_decision import decide
from semantic_review import review
from public_review_policy import approve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    packet = approve(json.loads(args.packet.read_text(encoding="utf-8")))
    args.results.mkdir(parents=True, exist_ok=True)
    decision = decide(packet, args.model)
    target = args.results / (decision["review_key"] + ".json")
    if target.exists():
        decision = decide(packet, args.model, [decision["review_key"]])
    print(json.dumps(decision))
    if not decision["invoke"] or not args.execute:
        return
    # Exclusive reservation prevents concurrent duplicate calls in this directory.
    reservation = target.with_suffix(".pending")
    with reservation.open("x", encoding="utf-8") as stream:
        json.dump(decision, stream)
    result = review(packet, args.model)
    result["review_key"] = decision["review_key"]
    with target.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    reservation.unlink()


if __name__ == "__main__":
    main()

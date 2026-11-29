"""CLI tool to validate a ThemePack JSON file and optionally export the JSON Schema."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.models.theme import ThemePack


def validate_theme_file(path: Path) -> ThemePack:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return ThemePack.model_validate(raw)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a literary theme pack JSON file.")
    parser.add_argument("theme_json", type=Path, help="Path to theme.json")
    parser.add_argument(
        "--export-schema",
        type=Path,
        default=None,
        help="Optional path to write JSON Schema for ThemePack",
    )
    args = parser.parse_args()

    if args.export_schema:
        schema = ThemePack.model_json_schema()
        args.export_schema.parent.mkdir(parents=True, exist_ok=True)
        args.export_schema.write_text(
            json.dumps(schema, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Exported schema to {args.export_schema}")

    pack = validate_theme_file(args.theme_json)
    total_segs = sum(len(a.segments) for a in pack.acts)
    total_quizzes = sum(len(a.quizzes) for a in pack.acts) + len(pack.final_quizzes)
    has_kg = bool(pack.knowledge_graph and pack.knowledge_graph.relations)
    print(
        f"[VALID] theme_id={pack.theme_id} title=《{pack.title}》 "
        f"acts={len(pack.acts)} segments={total_segs} characters={len(pack.characters)} "
        f"quizzes={total_quizzes} has_kg={has_kg}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

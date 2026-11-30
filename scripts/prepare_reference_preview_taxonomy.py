"""Explicitly prepare only the existing family and note taxonomy for a preview DB."""

from __future__ import annotations

import argparse

from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from aroman.models import FragranceFamily, FragranceNote
from aroman.seed import FAMILIES, NOTES


def prepare_reference_preview_taxonomy(db: Session) -> None:
    families: dict[str, FragranceFamily] = {}
    for slug, name, description in FAMILIES:
        family = db.scalar(select(FragranceFamily).where(FragranceFamily.slug == slug))
        if family is None:
            family = FragranceFamily(
                slug=slug, name=name, description=description, is_demo=True
            )
            db.add(family)
            db.flush()
        elif (
            family.name != name
            or family.description != description
            or not family.is_demo
        ):
            raise ValueError(f"Existing family {slug!r} does not match the preview taxonomy")
        families[slug] = family

    for slug, name, family_slug in NOTES:
        note = db.scalar(select(FragranceNote).where(FragranceNote.slug == slug))
        if note is None:
            db.add(
                FragranceNote(
                    slug=slug,
                    name=name,
                    family_id=families[family_slug].id,
                    is_demo=True,
                )
            )
        elif (
            note.name != name
            or note.family_id != families[family_slug].id
            or not note.is_demo
        ):
            raise ValueError(f"Existing note {slug!r} does not match the preview taxonomy")
    db.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", required=True, help="File-backed SQLite preview DB URL")
    parser.add_argument(
        "--prepare-reference-taxonomy",
        action="store_true",
        help="Required explicit confirmation before preparing preview families and notes",
    )
    args = parser.parse_args()
    if not args.prepare_reference_taxonomy:
        parser.error("pass --prepare-reference-taxonomy to explicitly prepare the taxonomy")
    url = make_url(args.database_url)
    if (
        url.get_backend_name() != "sqlite"
        or not url.database
        or url.database == ":memory:"
        or "uri" in url.query
    ):
        parser.error("preview taxonomy requires a file-backed SQLite URL without uri")

    engine = create_engine(url, hide_parameters=True)
    try:
        with Session(engine) as db, db.begin():
            prepare_reference_preview_taxonomy(db)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

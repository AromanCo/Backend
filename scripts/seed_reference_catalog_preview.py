"""Explicitly load the three non-demo reference fragrances into a preview database."""

from __future__ import annotations

import argparse

from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from aroman.models import Brand, FragranceFamily, Product, ProductVariant

FRAGRANCES = (
    {
        "slug": "lalique-encre-noire-edt",
        "name": "لالیک مشکی (انکر نویر)",
        "brand": "لالیک",
        "brand_slug": "lalique",
        "family": "woody",
        "label": "ادو تویلت",
        "volumes": (100,),
        "description": "رایحه‌ای چوبی با محوریت وتیور که حال‌وهوایی تیره و خاکی دارد.",
    },
    {
        "slug": "chanel-coco-mademoiselle-edp",
        "name": "شنل کوکو مادمازل",
        "brand": "شنل",
        "brand_slug": "chanel",
        "family": "amber",
        "label": "ادو پرفیوم",
        "volumes": (50, 100),
        "description": (
            "رایحه‌ای کهربایی و چوبی با تازگی پرتقال، لطافت یاس و رز و پایه‌ای از پاچولی و وتیور."
        ),
    },
    {
        "slug": "calvin-klein-ck-one",
        "name": "کالوین کلاین سی‌کی وان",
        "brand": "کالوین کلاین",
        "brand_slug": "calvin-klein",
        "family": "fresh",
        "label": "ادو تویلت",
        "volumes": (100, 200),
        "description": (
            "رایحه‌ای تازه برای زنان و مردان، با شروع مرکباتیِ برگاموت و حال‌وهوای چای سبز."
        ),
    },
)


def _get_or_add_brand(db: Session, item: dict[str, object]) -> Brand:
    slug = str(item["brand_slug"])
    brand = db.scalar(select(Brand).where(Brand.slug == slug))
    if brand is None:
        brand = Brand(slug=slug, name=str(item["brand"]), is_demo=False)
        db.add(brand)
        db.flush()
    elif brand.name != item["brand"] or brand.is_demo:
        raise ValueError(f"Existing brand {slug!r} does not match the reference fixture")
    return brand


def load_reference_catalog_preview(db: Session) -> None:
    """Add or verify reference records; caller owns the transaction and DB choice."""
    families = {
        family.slug: family
        for family in db.scalars(
            select(FragranceFamily).where(
                FragranceFamily.slug.in_({str(item["family"]) for item in FRAGRANCES})
            )
        )
    }
    expected_families = {str(item["family"]) for item in FRAGRANCES}
    if families.keys() != expected_families:
        missing = ", ".join(sorted(expected_families - families.keys()))
        raise ValueError(f"Preview taxonomy is missing required families: {missing}")

    for item in FRAGRANCES:
        brand = _get_or_add_brand(db, item)
        product = db.scalar(select(Product).where(Product.slug == item["slug"]))
        if product is None:
            product = Product(
                slug=str(item["slug"]),
                name=str(item["name"]),
                description=str(item["description"]),
                brand_id=brand.id,
                family_id=families[str(item["family"])].id,
                is_demo=False,
            )
            db.add(product)
            db.flush()
        elif (
            product.name != item["name"]
            or product.description != item["description"]
            or product.brand_id != brand.id
            or product.family_id != families[str(item["family"])].id
            or product.is_demo
        ):
            raise ValueError(
                f"Existing product {item['slug']!r} does not match the reference fixture"
            )

        for volume in item["volumes"]:
            sku = f"{item['slug']}-{volume}"
            variant = db.scalar(select(ProductVariant).where(ProductVariant.sku == sku))
            if variant is None:
                db.add(
                    ProductVariant(
                        product_id=product.id,
                        sku=sku,
                        label=str(item["label"]),
                        volume_ml=int(volume),
                        is_demo=False,
                    )
                )
            elif (
                variant.product_id != product.id
                or variant.label != item["label"]
                or variant.volume_ml != volume
                or variant.is_demo
            ):
                raise ValueError(f"Existing variant {sku!r} does not match the reference fixture")

    db.flush()


def _validated_preview_database_url(database_url: str):
    url = make_url(database_url)
    if (
        url.get_backend_name() != "sqlite"
        or not url.database
        or url.database == ":memory:"
        or "uri" in url.query
    ):
        raise ValueError("reference preview records require a file-backed SQLite URL without uri")
    return url


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", required=True, help="File-backed SQLite preview DB URL")
    parser.add_argument(
        "--load-reference-preview",
        action="store_true",
        help="Required explicit confirmation before loading non-demo reference data",
    )
    args = parser.parse_args()
    if not args.load_reference_preview:
        parser.error("pass --load-reference-preview to explicitly load these records")
    try:
        url = _validated_preview_database_url(args.database_url)
    except ValueError as error:
        parser.error(str(error))

    engine = create_engine(url, hide_parameters=True)
    try:
        with Session(engine) as db, db.begin():
            load_reference_catalog_preview(db)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

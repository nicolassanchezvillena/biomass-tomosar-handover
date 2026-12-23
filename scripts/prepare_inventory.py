"""Create a local inventory for the four-acquisition exploratory notebooks."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "data" / "stack_inventory_original.csv"
OUTPUT = ROOT / "stack_inventory_with_product_metadata.csv"
REQUIRED = ("i_abs_tiff", "i_phase_tiff", "lut_nc")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path, help="Folder containing 'Test Batch'")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    batch = args.data_root.expanduser().resolve() / "Test Batch"
    if not batch.is_dir():
        parser.error(f"Cannot find Test Batch in {args.data_root}")
    with TEMPLATE.open(newline="", encoding="utf-8-sig") as src:
        reader = csv.DictReader(src)
        columns = reader.fieldnames
        rows = list(reader)
    for row in rows:
        product = batch / row["product_name"]
        if not product.is_dir():
            raise FileNotFoundError(f"Missing product folder: {product}")
        row["product_folder"] = str(product)
        for field, value in list(row.items()):
            if field == "product_folder" or not value or not value.startswith("/home/jovyan/"):
                continue
            candidates = list(product.rglob(Path(value).name))
            if len(candidates) == 1:
                row[field] = str(candidates[0])
            elif field in REQUIRED:
                raise FileNotFoundError(f"Expected one {field} for {product.name}, found {len(candidates)}")
            else:
                # Historical optional paths must not point to a different machine.
                row[field] = ""
        for field in REQUIRED:
            if not row.get(field) or not Path(row[field]).is_file():
                raise FileNotFoundError(f"Missing {field} for {product.name}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} product rows to {args.output}")


if __name__ == "__main__":
    main()

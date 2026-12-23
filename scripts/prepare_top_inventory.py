"""Adapt the seven-acquisition Top Batch inventory to a local data directory."""
import argparse
import csv
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / 'data' / 'stack_inventory_7_acquisition_original.csv'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('data_root', type=Path, help="Folder containing 'Top Batch'")
    p.add_argument('--output', type=Path, default=ROOT / 'stack_inventory_top_batch.csv')
    args = p.parse_args()
    batch = args.data_root.expanduser().resolve() / 'Top Batch'
    with TEMPLATE.open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)
    for row in rows:
        product = batch / row['product_id']
        if not product.is_dir():
            raise FileNotFoundError(f'Missing product directory: {product}')
        row['product_folder'] = str(product)
        timestamp = re.search(r'_(\d{8}T\d{6})_', row['product_id'])
        if not timestamp:
            raise ValueError(f'Cannot parse acquisition time: {row["product_id"]}')
        row['start_time_from_id'] = timestamp.group(1)
        for name in ('i_abs_tiff', 'i_phase_tiff', 'lut_nc', 'annot_1_xml', 'annot_2_xml'):
            if row.get(name):
                target = product / Path(row[name]).name
                if not target.is_file():
                    raise FileNotFoundError(f'Missing {name}: {target}')
                row[name] = str(target)
    rows.sort(key=lambda row: row['start_time_from_id'])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f'Wrote {len(rows)} product rows to {args.output}')


if __name__ == '__main__':
    main()

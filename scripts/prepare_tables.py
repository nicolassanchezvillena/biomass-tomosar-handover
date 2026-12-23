"""Copy preserved result tables to the notebook working directory.

Existing files are not overwritten. This lets the original notebooks use
their relative filenames while keeping the handover copies in data/tables.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'stack_inventory_with_product_metadata.csv'}


def main():
    copied = existing = 0
    for source in sorted((ROOT / 'data' / 'tables').glob('*.csv')):
        if source.name in SKIP:
            continue
        target = ROOT / source.name
        if target.exists():
            existing += 1
        else:
            shutil.copyfile(source, target)
            copied += 1
    print(f'Copied {copied} CSV files; preserved {existing} existing files.')


if __name__ == '__main__':
    main()

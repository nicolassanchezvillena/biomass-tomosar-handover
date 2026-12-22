> **Start here:** Download and unzip [biomass-handover.zip](biomass-handover.zip). The notebooks, data inventories, scripts and report described below are inside the archive; they are not yet separate repository files. The large radar datasets are separate.

# BIOMASS TomoSAR: research handover

This is a **partial, research-in-progress** handover of Nicolas's ESA BIOMASS P-band TomoSAR work. Start with [the handover report](docs/Handover%20Report.pdf) for the research questions, methods, results and limitations. The exploratory work includes beamforming, Capon processing, synthetic scatterer experiments and BIOMASS stack discovery. Jupyter notebooks are the original working format.

## What is here

- `notebooks/`: the available notebooks 0–8, with saved outputs removed. Original scientific cells are retained, except for documented portability and credential changes below.
- `data/`: small inventories and catalogue selections, plus file listings for the larger data folders.
- `docs/notebook-exports/`: PDF records for notebooks 10, 12–16 and 19. These are records of results, **not executable notebooks**.
- `scripts/prepare_inventory.py`: builds an inventory with paths on your computer for notebooks 2–6.
- `scripts/legacy_biomass_api.py`: earlier catalogue-access helper; its original collection is `BiomassLevel1cIOC`. Notebook 7 and the report use `BiomassLevel1c` instead.

Notebooks 9–22, the Lope validation stack, LVIS rasters, and the later derived datasets described in the report were not found in the supplied folders. Notebook 11's PDF export is withheld because it contains an embedded client credential. Do not assume the later report results can be reproduced from this package. Locate the missing source notebooks and data in the original MAAP/Jupyter workspace or backups.

## Set up

The environment file is a starting point, **not a tested or locked environment**. Install Miniconda or Mamba, then from the repository root:

```bash
conda env create -f environment.yml
conda activate biomass-handover
jupyter lab
```

If dependency installation or geospatial libraries fail, resolve the environment before trusting results. The full historical BPS environment files are Linux-specific and were not used as a portable lockfile. Notebook 0 and the exploratory BPS work require additional L1A data and the separately maintained ESA BPS software; they are not a verified entry point.

## Use the four-acquisition exploratory data

The large `Test Batch` and `Top Batch` folders are not in Git. Retain them separately (for example on the hard drive) in their original directory structure. Set the data root to the folder *containing* `Test Batch`, then generate the four-product inventory:

```bash
export BIOMASS_DATA_DIR="/path/to/MyPassport ESA"
python scripts/prepare_inventory.py "$BIOMASS_DATA_DIR"
jupyter lab
```

Open notebooks 2–6 in order. Their first cell switches the working directory to the repository root. Notebook 2's original hard-coded sample paths are redirected to `Test Batch`; the generator writes `stack_inventory_with_product_metadata.csv` locally with absolute paths to this machine. That generated file is ignored by Git. The helper has been checked against the supplied four-product files, but the notebooks have **not** been run end to end in a clean environment. Run each notebook from a fresh kernel and check cells and outputs before relying on them.

Notebook 6 starts with synthetic tests; its later real-geometry cells also need the inventory and raw data. Notebook 7 queries the ESA MAAP catalogue and writes daily CSVs. Notebook 8 examines those CSVs and can download large assets; it expects the daily files under `maap_daily_metadata` at the repository root. Consult `data/README.md` and inspect the notebook before running downloads.

## Authentication and sharing

MAAP downloads and Earthdata may require your own account and permissions. The hard-coded MAAP client credential was removed from the copied code. For the legacy helper or notebook 8, provide the client secret through `MAAP_CLIENT_SECRET` in your own environment and enter the offline token interactively; confirm current ESA authentication instructions first. Never commit credentials, offline tokens, signed URLs or private account details. Notebook outputs were cleared to reduce the risk of carrying old credentials; review all files before sharing.

This package excludes the separately distributed ESA BPS source and third-party papers. Confirm the terms for the source data and other material before distributing copies. Keep the original files and the hard drive until the handover has been checked.

## Changes from the source files

- Notebook outputs and execution counts were removed; notebook 8's embedded client secret was replaced with an environment variable.
- A working-directory setup cell was added to notebooks 2–8. Notebook 2's two sample TIFF paths were redirected using `BIOMASS_DATA_DIR`. Notebook 7's daily-query cell had an indentation error; the DataFrame and CSV-writing statements were moved back inside the loop.
- Notebook 0 contains historical shell snippets in Python cells and old cloud paths; treat it as exploratory context, not a ready-to-run notebook.
- The copied API helper uses an environment variable instead of a hard-coded client secret.
- Source notebooks, data, the report and original PDF exports were not modified.

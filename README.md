# BIOMASS TomoSAR: research handover

**New:** The [single-file TomoSAR pipeline](biomass_pipeline.py) can search the MAAP catalogue and explore profiles from local or remotely accessed data. Start with the [pipeline guide](PIPELINE_GUIDE.md) for setup, examples and scientific limitations.

This is a **research-in-progress** handover of Nicolas's ESA BIOMASS P-band TomoSAR project. The [handover report](docs/Handover%20Report.pdf) describes the motivation, methods, results and scientific limitations. Jupyter notebooks remain the original working format.

## What is included

- `notebooks/`: 24 numbered notebooks, including the complete numbered sequence 0–22 and an additional early phase/amplitude test. Their saved outputs were removed; see Changes below.
- `data/tables/`: 68 small CSVs recovered from the BIOMASS folder, including the Lope/LVIS co-location table, the supervised dataset and terrain experiment results. These are research outputs, not independently validated ground truth.
- `data/file_manifest.csv`: a file-and-size inventory of the larger datasets found across the two source folders. See [data/README.md](data/README.md).
- `scripts/`: helpers for preparing relative CSVs and inventories on a new machine.
- `docs/`: the handover report and selected PDF exports of notebook outputs. Notebook 11's PDF export was withheld because it includes a client credential; the cleaned executable notebook 11 is included.

The supervised dataset contains 2,500 rows and 52 columns; the multi-site clean terrain table contains 345 rows. Their presence is not a fresh reproduction of the reported results.

## Data that must be transferred separately

The raw raster data are too large for ordinary Git and are **not in this repository**. The supplied `BIOMASS` folder contains nine Lope LVIS rasters and three BIOMASS Lope acquisitions: cycles 2, 3 and 4. The saved inventory lists seven cycles; **cycles 1, 5, 6 and 7 are missing** from this copy. Recover or redownload them before attempting full seven-acquisition Lope experiments. The terrain experiment's downloaded raw stacks were not found; its derived CSVs are included.

The earlier `MyPassport ESA` folder contains the separate four-acquisition `Test Batch` and seven-acquisition `Top Batch` data, neither of which is the Lope validation stack. Transfer these folders, the Lope/LVIS folders and the daily MAAP metadata separately as needed, preserving their directory structures and checking their distribution terms. The file manifest lists the files that were actually found.

## Setup

The environment file is a starting point, **not a locked or end-to-end tested environment**. Install Miniconda or Mamba, then from the project folder:

```bash
conda env create -f environment.yml
conda activate biomass-handover
python scripts/prepare_tables.py
jupyter lab
```

The table helper copies the saved CSVs to the project root so the notebooks' original relative paths work. It does not overwrite existing files; the copied root CSVs are ignored by Git. Some notebooks create or overwrite local output files and some make network requests: inspect cells before running them. Run from a fresh kernel and check results. Notebook 0 is historical exploratory context and contains shell snippets and old cloud paths.

## One-command baseline

For a single runnable starting point, combine the synthetic single-scatterer check from notebook 6 with mean and ridge height-prediction baselines from notebook 18:

```bash
python scripts/run_baselines.py
```

This uses the recovered 2,500-row supervised CSV directly. It needs NumPy and pandas but no raw rasters, authentication or network. It writes synthetic peaks, height metrics, held-out predictions and run parameters to `results/baselines/`; rerunning overwrites those generated files. It evaluates four feature sets and two targets using a stratified random split and a 10-by-10 LUT-block split. Scaling is fitted only on each training set; the mean baseline and ridge use the same valid rows.

This is a **simplified starting point**, not a full reproduction of the report: its seeded split implementation differs from scikit-learn, and it does not run the original random forest, MLP, data preparation or raw-data experiments. Random pixel splits can be optimistic, and even block-held-out results cover only this one Lope site. Inspect the original notebooks and report before drawing scientific conclusions.

The consolidated script was run locally against the recovered table: all six idealised synthetic peaks matched their specified heights, spatial blocks did not overlap between training and test sets, and all 32 mean/ridge evaluations completed. This check does not validate the geolocation, raw-data processing, model generalisation or the full notebook sequence.

## Configure raw-data paths

Set these variables before starting Jupyter (adjust the example paths):

```bash
# Folder containing Lope_validation_BIOMASS and AfriSAR_LVIS_Lope
export BIOMASS_DATA_DIR="/path/to/BIOMASS"
# Folder containing Test Batch and Top Batch from the earlier copy
export BIOMASS_EARLY_DATA_DIR="/path/to/MyPassport ESA"
# Writable scratch space for optional downloads
export BIOMASS_SCRATCH_DIR="/path/to/scratch"

python scripts/prepare_inventory.py "$BIOMASS_EARLY_DATA_DIR"
python scripts/prepare_top_inventory.py "$BIOMASS_EARLY_DATA_DIR"
jupyter lab
```

The two inventory helpers produce machine-specific, Git-ignored CSVs for the earlier four- and seven-acquisition experiments. The seven-product helper also corrects the original inventory's start-time field from the product IDs and sorts acquisitions chronologically. Notebooks 11–17 and 19 remap Lope inventory paths in memory to `BIOMASS_DATA_DIR`; the original inventory is not changed by that remapping. Notebook 11 contains download and file-writing cells, so review it before running. Seven-acquisition Lope work cannot run fully until all missing raw files are restored.

The stored daily metadata folder is not automatically copied into the repository. Notebook 8 expects `maap_daily_metadata` under the project root; copy it there if needed. The derived-table notebooks can be explored without rerunning all raw-data downloads, but their analyses have not been rerun in this package.

## Authentication and sharing

MAAP and Earthdata downloads may require an account and the current provider's permission. Embedded MAAP client credentials were removed from four copied notebooks and the legacy API helper. Set `MAAP_CLIENT_SECRET` in your environment if needed and enter the offline token interactively. Do not commit credentials, tokens, signed URLs or private account details. Saved notebook outputs were cleared to reduce accidental disclosure, but review files before further sharing.

ESA BPS source and third-party papers are not bundled. Keep the original material and the hard drive until the handover has been checked.

## Changes to the supplied notebooks

The newest supplied numbered notebooks were copied. Outputs and execution counts were cleared. A setup cell was added to all except the historical `0 Test` notebook; selected hard-coded MAAP paths were parameterised, and Lope inventory paths are remapped in memory. Two example TIFF paths in notebook 2 and the phase/amplitude test use `BIOMASS_EARLY_DATA_DIR`. Notebook 6 uses a generated seven-product inventory. The catalogue-loop indentation in notebook 7 was repaired. Four hard-coded client credentials were replaced with an environment variable. Source files were not changed.

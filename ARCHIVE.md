# Research archive

These files document the development of the project. Start with the [main README](README.md) and [first-run example](examples/README.md) for the current entry points. The archive is retained so that methods, decisions and possible next steps can be traced; its contents have not all been rerun or validated.

| Material | Contents and purpose |
| --- | --- |
| [Notebooks](notebooks/) | Numbered research experiments, from metadata and complex stacks to Lope/LVIS validation, supervised learning and terrain experiments. See the [notebook index](notebooks/README.md). |
| [Saved tables](data/tables/) | Intermediate and final CSVs produced during the experiments. The current baseline also uses one table from this folder, so it remains in its original location. |
| [Handover report](docs/Handover%20Report.pdf) | Research motivation, methods, results and limitations. |
| [Notebook PDF exports](docs/notebook-exports/) | Selected historical outputs. Notebook 11's export is omitted because it contained a credential. |
| [Inventories](data/) | Historical product IDs and paths. The [data guide](data/README.md) explains what is available. |
| Older handover ZIPs at the repository root | Previous snapshots, kept for continuity; use the individual files in the repository for the current version. |

Notebooks retain their historical ordering; this is an account of how the research developed, not an instruction to run every notebook in sequence. Saved notebook outputs were cleared. The notebooks can depend on historical data, paths, or manual setup; start with the current examples and consult a notebook when its method is relevant.

Some helper scripts under `scripts/` prepare paths and tables for the notebooks; `scripts/run_baselines.py` is the current reproducible table-based starting point. The historical raw-data experiments and figures should not be presented as independently reproduced just because the saved files are present.

## Running an older notebook

These notebooks may require additional work and have not been rerun end to end. In the project environment, prepare copies of the saved tables and configure the folders needed for the experiment:

```bash
python scripts/prepare_tables.py
export BIOMASS_DATA_DIR="/path/to/BIOMASS"
export BIOMASS_EARLY_DATA_DIR="/path/to/MyPassport ESA"
export BIOMASS_SCRATCH_DIR="/path/to/scratch"
python scripts/prepare_inventory.py "$BIOMASS_EARLY_DATA_DIR"
python scripts/prepare_top_inventory.py "$BIOMASS_EARLY_DATA_DIR"
jupyter lab
```

Set the paths to the relevant folders on your own machine. The table helper does not overwrite existing copies. The inventory helpers create machine-specific CSVs for the earlier test stacks. Notebooks 11–17 and 19 remap Lope inventory paths using `BIOMASS_DATA_DIR`; notebook 8 expects a `maap_daily_metadata` folder in the project root. Inspect cells before running: some make downloads or write files. For historic MAAP notebook authentication, consult the provider's current procedure and never commit credentials.


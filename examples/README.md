# First-run example

This example runs without a MAAP account or raw radar rasters. It uses the saved [BIOMASS/LVIS supervised table](../data/tables/biomass_lvis_supervised_ml_dataset.csv), which contains 2,500 rows from the earlier Lope experiment.

## Run the example

In a terminal opened at the repository root, set up the environment from the [main README](../README.md), then run:

```bash
python scripts/run_baselines.py --output-dir results/first-example
```

The script creates the directory if needed and **overwrites its output files on rerun**. Choose another `--output-dir` to preserve an earlier run. You should see:

```text
Completed 6 synthetic checks and 32 regression evaluations.
```

## Read the outputs

Open `results/first-example/` in VS Code:

- `synthetic_single_scatterer.csv` shows idealised heights and corresponding beamforming and Capon peaks. This is a calculation check, not a real-data accuracy test.
- `height_metrics.csv` compares a mean predictor and ridge regression for different inputs and two evaluation splits. `mae_m` and `rmse_m` are errors in metres; lower values are better for the same target and test set. `r2` compares against a mean-based reference; it can be negative.
- `height_predictions.csv` contains the held-out values and predictions. `run_info.json` records the settings and the input table's checksum.

The `random_stratified` split mixes points across the site, while `spatial_block` holds out whole groups of nearby points. Compare models **within the same split, target and feature set**. Spatial separation gives a more demanding check, but both splits still use data from one site. The table and its original geolocation have not been independently validated, so these scores do not establish performance elsewhere.

The baselines are a simplified rerun, not a complete reproduction of the models in the original report. To search for new acquisitions or process a single radar location, continue with the [pipeline guide](../PIPELINE_GUIDE.md). To explore how the data and ideas were developed, see the [research archive](../ARCHIVE.md).

# BIOMASS TomoSAR: forest structure research

I started this project to explore how ESA BIOMASS radar observations might be used to study forest structure. This repository contains a working research starting point, example analyses, and the earlier experiments behind them.

## Start here

**No MAAP account or large downloads are needed for the first example.** It uses an existing BIOMASS/LVIS table in this repository to run a synthetic TomoSAR check and compare simple height-prediction baselines.

From a terminal in VS Code, with [Miniconda or Mamba](https://docs.conda.io/en/latest/miniconda.html) installed:

```bash
conda env create -f environment.yml
conda activate biomass-handover
python scripts/run_baselines.py
```

The results are written to `results/baselines/` and are overwritten if you rerun the command. Follow the [first-run example](examples/README.md) to understand the outputs and their limitations. The environment file is a starting point, not a locked environment.

## Work with BIOMASS acquisitions

[biomass_pipeline.py](biomass_pipeline.py) can search the ESA MAAP catalogue, inspect an acquisition stack, and calculate beamforming and Capon profiles for a single image location. It writes a CSV, a plot and a report. The [pipeline guide](PIPELINE_GUIDE.md) explains setup, data access and example commands for local or remotely hosted acquisitions.

I tested the local workflow on a seven-acquisition exploratory stack. Authenticated remote access is implemented but has not yet been verified. MAAP access may require an account and a current temporary access token; see the guide. A full raster is not always necessary for a local-window analysis, but the current remote mode still downloads the corresponding lookup tables.

**The profiles are exploratory, not validated forest-height or biomass estimates.** The mapping between image pixels and geometry is approximate and needs checking. The code does not yet produce a validated height map or general-purpose biomass model.

## Where to go next

The [research roadmap](RESEARCH_ROADMAP.md) explains why Lope is useful, why new acquisitions and reference sites matter, and the next steps for making the work more reliable and transferable. [Biomass and regional estimates](BIOMASS_ESTIMATION.md) explains the longer-term goal, the effects of bias and variation at scale, and the challenge of separating forest and ground signals.

## Find the earlier research

The [research archive](ARCHIVE.md) explains the original notebooks, saved tables, report and older handover ZIPs. The [handover report](docs/Handover%20Report.pdf) gives the wider research context. Existing notebook and data paths have been retained so that earlier work and links are not needlessly broken.

The raw satellite rasters are not in Git. The [data guide](data/README.md) explains what is included and how to identify source acquisitions. Lope was one test location; it is not required to use the baseline or develop the pipeline for another suitable stack.

# BIOMASS TomoSAR pipeline

`biomass_pipeline.py` is a single Python entry point for exploring a **single image location** in an ESA BIOMASS Level-1C acquisition stack. It brings together catalogue search, input checks, polarisation selection, amplitude/phase reconstruction, vertical wavenumbers, beamforming and Capon profiles from the notebooks. It can optionally sample a local reference raster. The notebooks and report remain the detailed research record.

This is a **research prototype**, not a validated canopy-height or biomass product. It does not create a height map or train a predictive model. See the limitations below before using the results.

## Installation

From the repository folder in a terminal in VS Code:

```bash
conda env create -f environment.yml
conda activate biomass-handover
python biomass_pipeline.py self-test
python -m unittest -v test_biomass_pipeline
```

The first test uses an ideal synthetic scatterer; the automated tests create tiny synthetic rasters. Passing them does not establish scientific accuracy. Type `python biomass_pipeline.py --help` or `python biomass_pipeline.py run --help` for all options.

## Find future acquisitions

The catalogue can be searched without first downloading all rasters. Replace the example bounds and dates as needed. Bounds are west, south, east, north in longitude/latitude; both dates are inclusive.

```bash
python biomass_pipeline.py search \
  --bbox 11.8 -0.7 12.0 -0.5 \
  --start 2025-12-12 --end 2025-12-31 \
  --out lope-search.csv
```

This writes product IDs, stack IDs, cycles and asset links to a new CSV and prints the stack IDs found. Search pagination is automatic; if the page limit is reached, the program reports an incomplete search and exits with an error status. Increase `--max-pages` and choose a new output file. Check the selected stack's coverage, metadata and completeness; a catalogue result does not itself prove that a stack is suitable or complete. Lope is a reference/test location, not a restriction on the tool.

Inspect a stack without downloading assets (replace the placeholder with a stack ID printed by the search):

```bash
python biomass_pipeline.py inspect --source stream \
  --manifest lope-search.csv --stack-id 'PASTE_STACK_ID_HERE'
```

This checks whether links are listed, **not** whether your account can access them. MAAP access, product availability and distribution terms are controlled by ESA; do not assume all assets are public.

## Use data already on disk

For the recovered seven-acquisition *Top Batch* (a separate exploratory stack, not the Lope validation stack), use the actual local folder that contains the product-ID folders:

```bash
python biomass_pipeline.py inspect \
  --manifest data/stack_inventory_7_acquisition_original.csv \
  --data-root '/path/to/MyPassport ESA/Top Batch'

python biomass_pipeline.py run \
  --manifest data/stack_inventory_7_acquisition_original.csv \
  --data-root '/path/to/MyPassport ESA/Top Batch' \
  --pixel 1000 700 --out results/top-example
```

The command creates `profile.csv`, `profile.png` and `report.json` in a **new** output directory. It will not overwrite an existing directory. The pixel is row then column, zero-based. Alternatively use `--lonlat LONGITUDE LATITUDE`, if the image has usable ground control points or an affine coordinate system. The default is HH polarisation; use `--polarisation HV`, `VH` or `VV` as needed. A 7×7 window estimates the Capon covariance; `--window`, `--loading` and the height-grid options can be adjusted. Phase is assumed to be radians unless `--phase-units degrees` is specified.

The original local inventories have machine-specific paths; `--data-root` finds files under each product-ID folder. The recovered Lope inventory is `data/lope_validation_inventory_original.csv`, but its corresponding local folder has only cycles 2, 3 and 4. Restore or retrieve cycles 1, 5, 6 and 7 for the full saved stack. The program stops on missing assets by default; `--allow-incomplete` explicitly permits a diagnostic with the available acquisitions and records omissions. Results from three cycles are not equivalent to a full stack.

## Optional remote access

For a manifest produced by `search`, `--source stream` attempts to read the requested image windows remotely while downloading each acquisition's NetCDF LUT to the local cache. It may reduce large-image transfers, but it is **not zero-download** and depends on MAAP access, server range support and GDAL. Authenticated streaming has not been tested here and requires GDAL 3.10 or newer. `--source cache` instead downloads complete amplitude, phase and LUT assets to the cache before running; these files can be very large. Neither mode is guaranteed to work with every MAAP authentication setup.

Obtain a **temporary access token** through ESA MAAP's current account procedure. An offline/refresh token is not the same thing. In a local terminal, enter the access token without echoing it; never put it in a notebook, file, command history, GitHub, or chat:

```bash
read -r -s MAAP_ACCESS_TOKEN
export MAAP_ACCESS_TOKEN
python biomass_pipeline.py run --source stream \
  --manifest lope-search.csv --stack-id 'PASTE_STACK_ID_HERE' \
  --lonlat 11.932547 -0.584768 --out results/lope-example
unset MAAP_ACCESS_TOKEN
```

Change the location as needed. The default cache is `data/raw/maap-cache`; `--cache-dir` changes it. Git ignores this cache, but ensure it is stored only where the user has permission. If access is denied, check account permissions, token validity and the provider's current authentication instructions. Keep the hard drive and/or original data until access and reproducibility are confirmed.

## Optional reference raster

Append `--reference-raster '/path/to/LVIS_RH98.tif'` to a `run` command. If the raster genuinely has no CRS and its correct CRS is known, add e.g. `--reference-crs EPSG:32732`. The report records a single sample at the **approximate LUT location**. It applies the raster's scale and offset if provided. LVIS RH98 and a TomoSAR profile peak are different measurements; this sample is not an accuracy assessment.

## Scientific limitations and next steps

- The image-to-LUT mapping reproduces the notebooks' simple proportional scaling and has **not been validated**. On one Lope test point the image GCP-derived location and scaled LUT location differed by approximately 75 m. `report.json` records both coordinates and their distance when available. Check ESA product geometry and implement a verified mapping before drawing scientific conclusions.
- Equal image dimensions and shared stack IDs alone do not prove coregistration, compatible phase conventions, temporal stability or correct geometry. Verify the source products and processing assumptions. The code checks some metadata, but cannot establish completeness from a partial catalogue query.
- The profile is relative to the phase/wavenumber conventions in the source products; a peak is a hypothesis, not automatically ground-referenced canopy height. Normalised beamforming and Capon spectra can disagree, and peaks at the edge of the selected height range are especially inconclusive. The sample location, acquisition configuration, processing settings and terrain all matter.
- In local tests, the recovered seven-product Top Batch produced a profile and the available three-product Lope subset produced a labelled diagnostic with an LVIS sample. These are execution checks, not validation. Full Lope processing, authenticated streaming, and independent validation remain to be completed.
- A worthwhile next phase is to verify image/LUT geolocation against official product geometry, recover the full Lope stack, test multiple co-located points against suitable LVIS measurements, quantify uncertainty and spatial resolution, then extend the workflow to batches or maps. Only after those checks should height or biomass modelling be treated as a result.

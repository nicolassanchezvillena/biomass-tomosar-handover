# Data guide

The [first-run example](../examples/README.md) uses the included `tables/biomass_lvis_supervised_ml_dataset.csv`; it does not need raw satellite files or a MAAP account. The other [saved tables](tables/) are historical experiment outputs and can be explored alongside the [research archive](../ARCHIVE.md). These derived data have not been independently validated.

## BIOMASS acquisitions

Raw BIOMASS rasters are **not** stored in this repository. To work with a new area, use the catalogue search described in the [pipeline guide](../PIPELINE_GUIDE.md), select a suitable stack and obtain access through ESA MAAP. For local processing, supply the product folders and a compatible inventory. The experimental remote mode attempts windowed image access and caches lookup tables; it has not yet been authenticated and tested end to end. Check the provider's access and distribution terms.

The example inventories retain the product IDs and historical paths used during development:

- `stack_inventory_7_acquisition_original.csv`: a seven-acquisition exploratory Top Batch stack, separate from Lope.
- `lope_validation_inventory_original.csv`: the seven-product Lope test inventory. The recovered local copy contains three of those products; the complete historical Lope experiment would require the remaining products. Lope is not required for other stacks or the first-run example.
- `stack_inventory_original.csv` and other selected-stack CSVs: earlier search and stack records.

`file_manifest.csv` records the relative paths and sizes observed in the source folders; it is not a checksum or a guarantee of completeness. Historical catalogue URLs and paths may no longer be accessible.

## Reference data

The supplied Lope copy also included nine LVIS GeoTIFFs and daily catalogue metadata outside this repository. Notebook terrain experiments refer to additional downloaded stacks that were not found. Obtain the particular reference datasets relevant to an experiment and verify their coordinate systems, coverage, dates and access terms. The current pipeline can sample a local reference raster for a point; a single sample is not a validation study.

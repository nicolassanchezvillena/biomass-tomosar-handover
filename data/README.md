# Data inventory

| Source folder | What was found | In this repository? |
| --- | --- | --- |
| `BIOMASS/Lope_validation_BIOMASS` | Three complete acquisition folders (cycles 2–4) and an inventory listing seven. Cycles 1 and 5–7 were absent. | Original inventory only; raw rasters are separate. |
| `BIOMASS/AfriSAR_LVIS_Lope` | Nine LVIS GeoTIFFs, approximately 84 MB in total. | No; transfer separately. |
| `BIOMASS/maap_daily_metadata` | Daily MAAP catalogue CSVs, approximately 140 MB. | No; transfer or regenerate separately. |
| `MyPassport ESA/Test Batch` | Five acquisitions, about 2.2 GB; the earlier inventory uses cycles 1–4. | No; transfer separately. |
| `MyPassport ESA/Top Batch` | Seven exploratory acquisitions, about 3.0 GB; this is not the Lope validation stack. | No; transfer separately. |
| `BIOMASS/*.csv` | 68 tables, including the Lope/LVIS co-location table and derived supervised and terrain results. | Yes, in `tables/`. |

`file_manifest.csv` records relative paths and sizes of the larger folders that were present. `collection` distinguishes the two source folders. It is not a checksum or a completeness guarantee.

`lope_validation_inventory_original.csv` preserves the seven-product inventory and its historical paths. The notebooks remap those paths in memory to `BIOMASS_DATA_DIR`; four listed product folders still need to be recovered. `stack_inventory_original.csv` and `stack_inventory_7_acquisition_original.csv` preserve the earlier inventories. The preparation scripts generate local copies with paths for the current machine.

Catalogue and downloaded-inventory tables may contain historical URLs and paths; their presence does not mean the corresponding files are currently available. Notebook 20/22 raw multi-site terrain downloads were not found in the supplied folders. Check source-data licence and access terms before distributing the raw rasters.

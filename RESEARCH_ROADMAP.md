# Research roadmap: from a test site to transferable results

## The question

I began this work to investigate whether ESA BIOMASS P-band radar can provide useful information about forest structure. **Can measurements from a BIOMASS acquisition stack improve estimates of forest height beyond simple baselines when checked against independent reference data?**

That is a step towards wider forest monitoring and possible future investigation of changes or activity beneath canopy. The present work does not demonstrate a validated height map, biomass product or human-activity detector. A successful next phase would make the analysis reproducible, test its assumptions and identify where the signal does and does not transfer to new locations.

Start with the [project README](README.md), [first-run example](examples/README.md) and [pipeline guide](PIPELINE_GUIDE.md). The [handover report](docs/Handover%20Report.pdf) gives the evidence and limitations behind the original work.

For the longer-term biomass objective, see [biomass and regional estimates](BIOMASS_ESTIMATION.md): it explains bias and variation at scale, gaps between sampled ground locations, and separation of ground and forest signals.

## The forest, the measurements and the model

There is a real landscape, but its terrain, canopy and biomass are not observed perfectly. Each measurement is influenced by the instrument, observation geometry, processing, location, date and spatial footprint. A digital terrain model (DTM) is itself an estimate of ground elevation, not the ground surface. Canopy height above ground and forest biomass are different quantities again.

Lope is the **location**; AfriSAR LVIS and ESA BIOMASS are different measurement systems. At Lope, the comparison in this project is approximately:

```text
Forest in 2016 → LVIS measurement → estimated ground and RH98/RH100 values
Forest in 2025 → BIOMASS radar measurement → features → prediction of an LVIS value
```

LiDAR and radar respond to different aspects of a forest. The selected LVIS product contains processed ground and canopy metrics; BIOMASS provides radar amplitude, phase and acquisition geometry from which a scattering profile or other features can be calculated. A radar peak is not automatically a physical canopy top or ground surface. A BIOMASS lookup-table terrain/geometry value is also a product estimate, not an independent measurement of ground truth.

Consequently, training against LVIS teaches a model to predict an **LVIS-derived target**, subject to its errors, rather than giving direct access to the unknown physical truth. Even good agreement with LVIS does not by itself establish unbiased real-world height, terrain elevation or biomass. Conversely, disagreement may reflect imperfect geolocation, different spatial support, instrument responses, changes between 2016 and 2025, or weaknesses in the model; it does not identify the cause on its own.

Think of each measurement as having its own response and uncertainty. Some effects resemble a spatial averaging kernel, while others are systematic biases or vary with forest type, terrain and time; they need not be a single fixed filter. Without suitable independent information, more than one real landscape or measurement error can explain the same observations.

To make the connection more defensible, define the physical quantity being estimated; check spatial alignment, vertical datums and comparable footprints; record dates and measurement quality; and compare with suitable independent references, such as field or airborne measurements where available. Evaluate on locations or sites kept separate from calibration, and report uncertainty in both references and predictions. These steps can reduce ambiguity, but uncertainty estimates and agreement between sensors do not by themselves prove ground truth. See [the report's discussion of LVIS and mapping](docs/Handover%20Report.pdf#page=13).



## Why the Lope case is valuable

Lope, Gabon, was selected as a **forest test and reference site**, not as the only place the project can work. It combines:

- **A documented BIOMASS stack:** the original case selected seven ascending Level-1C acquisitions from 12–30 December 2025, with repeat cycles 1–7 and a coregistration primary. The [inventory](data/lope_validation_inventory_original.csv) records the stack and product IDs so the case can be identified again. Each acquisition contributes a complex radar measurement and a local vertical wavenumber, which together define a particular TomoSAR sampling geometry.
- **Independent LiDAR-derived measurements:** the overlapping AfriSAR LVIS products include ground elevation, RH98 and RH100 relative-height metrics, canopy cover, shot counts and a validity mask, on 25 m grids. These provide a way to test whether radar-derived features relate to forest structure, rather than relying only on simulated scenes. See the [report, data section](docs/Handover%20Report.pdf#page=2) and the [AfriSAR LVIS product guide](https://daac.ornl.gov/AFRISAR/guides/Afrisar_LVIS_Biomass_VProfiles.html).
- **Existing analysis to build on:** the original 60 × 60 lookup-table crop yielded 2,833 locations with valid RH98/RH100 values, and a [2,500-row supervised table](data/tables/biomass_lvis_supervised_ml_dataset.csv) was prepared across five RH98 bins. These are useful for repeatable comparisons, although neighbouring rows share the same site and acquisitions and are not fully independent observations. The original spatial matching is approximate.

Lope is a benchmark opportunity, **not ground truth for the whole project**. The LVIS survey was in February–March 2016; the selected BIOMASS stack is from December 2025. Growth, disturbance, land-cover or seasonal changes could affect the comparison. LVIS and radar measure different physical properties and cover different spatial footprints, so an LVIS RH98 value is not automatically the same thing as a radar profile peak. These issues must be checked when interpreting any result; see [the report's limitations](docs/Handover%20Report.pdf#page=13).

The recovered raw Lope copy is incomplete, but the saved table and inventory are available. Recovering the original full stack is useful for reproducing that specific raw-data experiment; it is **not a prerequisite** for improving the code, using the saved table or studying a different suitable stack.

## Why progress to other files and sites?

A method that appears to work on one set of files may be learning the characteristics of that one location or acquisition. New datasets allow the project to separate a repeatable physical relationship from effects of geography, instrument geometry, data quality and the particular reference sample.

| Data to add | What it can test | What to check |
| --- | --- | --- |
| Another suitable BIOMASS stack over Lope | Whether conclusions hold for a different acquisition date or stack geometry at a familiar reference site. | Product compatibility, seasonal changes, reference age and the exact area covered. |
| BIOMASS stacks over other forests with independent height references | Whether a method transfers to different forests, terrain, canopy heights and acquisition geometries. | Overlap, reference quality and date, footprint size, coverage, access and licences. A reference need not be LVIS if its meaning and quality are documented. |
| Contrasting surfaces, such as water or bare terrain, and multiple sites per category | Whether extracted radar profiles change in sensible ways and whether apparent classification reflects scattering rather than site identity. | Verify labels and hold out entire sites; a water or desert case alone is not a forest-height validation. |
| Additional stacks without suitable reference heights | Whether the workflow can run across a wider range of scenes and where its assumptions or data-quality checks fail. | Unlabelled scenes can test processing and transfer of inputs, but cannot establish height accuracy by themselves. |

The earlier **Top Batch** is a separate exploratory seven-acquisition stack: useful for checking local processing, but not the Lope/LVIS reference case. Previous multi-site terrain tables also exist; their initial labels and source data have limitations, so they are exploratory evidence, not verified land-cover truth. See the [archive index](ARCHIVE.md) and [data guide](data/README.md).

**More sites do not automatically add more measurements to a single pixel's profile.** Different stacks supply additional examples and potentially different geometries. A profile reconstructed from seven acquisitions still has the information and limitations of its own seven measurements; the vertical-wavenumber distribution matters as well as the count. Do not combine acquisitions from unrelated stacks without verifying compatibility, coregistration and processing conventions.

## What the current results tell us

Synthetic single-scatterer examples check that the calculations behave as expected under an ideal model. They are not evidence of accuracy over real forest. The original Lope studies found weak agreement between simple profile peaks and LVIS heights, and the reported sparse methods were not a reliable canopy-height solution. The report also found that terrain classifiers could pick up acquisition geometry or site identity; a random pixel split alone can therefore give a misleading impression of transfer.

For one illustrative run of the [table baseline](scripts/run_baselines.py), using RH98 and one spatial-block split (seed 42), ridge regression with all available BIOMASS features had a mean absolute error of about **5.00 m**, versus **5.04 m** for the training-set mean baseline, on 566 held-out rows. This is one exploratory split on one derived site table—not a cross-site accuracy claim. Repeat the analysis, compare like-for-like test sets, report uncertainty and establish whether any improvement survives independent evaluation before drawing conclusions.

## Suggested next work

1. **Verify spatial and physical alignment.** Establish the documented relationship between image pixels and lookup-table coordinates, check phase/reference-height conventions, and compare predicted positions with independent controls over multiple locations. Match radar and reference footprints as carefully as possible and record uncertainty. The current proportional mapping is unvalidated; tuning offsets on the same evaluation points would not prove it correct.  
   *Useful outcome:* a documented, tested mapping and reproducible alignment diagnostics.
2. **Make a repeatable multi-point benchmark.** Extend the single-point workflow to process selected points, save provenance and quality flags, and compare with a suitable independent reference. Record product IDs, dates, processing version, stack/primary, polarisation, geometry, coordinates, reference date, scale and validity. Begin with the saved table or any suitable accessible stack.  
   *Useful outcome:* a repeatable results table and plots showing coverage, errors, bias and performance by height or quality group.
3. **Compare methods against meaningful baselines.** Use mean and ridge baselines first; then compare beamforming, Capon and selected profile features under identical splits. Use repeated spatial-block splits and, when enough labelled sites exist, hold out entire sites. Keep model selection separate from the final held-out evaluation and report MAE, RMSE, bias, sample counts and uncertainty.  
   *Useful outcome:* evidence showing when a method improves on a simple baseline, including cases where it does not.
4. **Test transfer with new data.** Add at least one independently referenced forest site and contrasting acquisition geometries; record any failures, date mismatches and domain differences. Use additional unlabelled scenes to test robustness of the processing workflow, not as a substitute for reference measurements.  
   *Useful outcome:* a site-by-site comparison showing what carries over, what fails and what data would be needed next.

The first two work packages fit naturally into a project on **geolocation and TomoSAR extraction**. The latter two could form a project on **height prediction and generalisation**, using existing tables for initial development and stronger reference data as they become available. The projects are connected: a prediction result is only as credible as the alignment and reference pairing behind it.

## Practical data access

Use the catalogue search in the [pipeline guide](PIPELINE_GUIDE.md) to discover candidate acquisitions. Save stable product identifiers and metadata with every experiment. Data availability, authentication, licences and quality need checking with the provider. The current authenticated remote mode has not yet been tested end to end and still caches lookup tables; full-image downloads are not always necessary for a local-window test, but remote access should not be assumed to work without verification.

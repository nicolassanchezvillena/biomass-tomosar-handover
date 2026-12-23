# Towards biomass estimates at regional scale

## What would be estimated?

The long-term goal is to investigate whether BIOMASS radar can help estimate **above-ground biomass**: the dry mass of living vegetation above the ground, commonly reported in tonnes per hectare (t/ha). A regional total is then a mass, in tonnes. Standing wood volume is a different quantity, usually in cubic metres per hectare; canopy space or the volume covered by a radar profile is not automatically wood volume or biomass. The target definition, forest mask, date and units must be stated before an experiment.

The current code produces exploratory single-location radar profiles and height-prediction baselines. It does **not** yet measure biomass, produce a validated biomass map or estimate a regional total. Earlier errors reported in metres concern height comparisons and cannot be interpreted as biomass errors in t/ha.

## From measurements to biomass

1. **Prepare and understand the radar measurements.** Work with suitable BIOMASS acquisitions, check their geometry and spatial alignment, and compute signal or profile features. A reconstructed TomoSAR profile describes radar scattering, not the physical mass in each height layer.
2. **Obtain biomass reference data.** Where available, forest plots can provide species, tree diameters and heights; published, appropriate allometric equations can turn these into estimated above-ground dry biomass. Airborne or spaceborne LiDAR can provide structural information or calibrated reference estimates. The plot measurements, equations and LiDAR products all have uncertainty and possible bias; none is automatically perfect ground truth.
3. **Match and compare.** Relate radar observations to reference areas with compatible coordinates, footprints and dates. Compare a direct radar-to-biomass model and a structure-based approach against simple baselines. Height or LiDAR-derived structure can be an intermediate feature, but there is no assumed one-to-one conversion from canopy height to biomass: trees of similar height can differ in trunk size, density and species.
4. **Validate and aggregate.** Evaluate on spatially independent plots and, where possible, entire sites not used for calibration or model selection. Report errors in t/ha, bias and uncertainty, including reference uncertainty. Only then investigate maps and area-weighted totals over suitable regions.

Lope is valuable for studying the connection between BIOMASS and independent LVIS-derived forest structure, but its available height references alone do not establish actual biomass. The LVIS reference and the selected BIOMASS observations also have a long time gap. Other well-documented biomass-reference plots and sites would be needed to assess transfer. See [the research roadmap](RESEARCH_ROADMAP.md) for the Lope data and measurement limitations.

## Why mean bias matters for a large area

For an area with estimated biomass density for each part, the estimated total is the **sum of density × area**. The relevant average is area-weighted and must use the intended geographic coverage, including how forest, non-forest, missing data and mixed pixels are handled.

For illustration, suppose the true mean over a defined 100,000-hectare area is 100 t/ha and a model consistently estimates 110 t/ha. The estimated total is **1 million tonnes too high**: a 10 t/ha shift across 100,000 ha. These are illustrative numbers, not results from this project or an ESA accuracy requirement.

When TomoSAR profiles are evaluated at ground locations tens or hundreds of metres apart, the observations do not automatically describe the areas between those locations. Forest structure can change across the gaps, so sparse or unrepresentative sampling and noisy estimates can make the regional mean uncertain even if the sample average looks reasonable. Record the locations and ground coverage, assess which forest types and conditions they represent, and evaluate how estimates between sampled points affect the total. The spacing of selected analysis points should not be confused with the native raster pixel spacing or physical resolution. Widely separated points can still share systematic errors from the same processing or reference data.

High local errors do not always make the area total equally inaccurate. If individual errors are unbiased, reasonably independent and the sampled areas are representative, positive and negative errors may partly cancel when aggregated. In practice, errors can be spatially correlated, affected by the same calibration or reference bias, and different across forest types, terrain or biomass ranges. They may therefore **not** cancel, and a large number of nearby pixels does not necessarily provide the same information as that many independent measurements. Quantify uncertainty for the actual aggregate rather than assuming that averaging removes it.

A model that always predicts one average could match the total in a region with a known, stable mean yet fail to map variation, detect change or transfer to a region with a different composition. An overall mean can also conceal positive and negative biases in different subregions. Evaluation should therefore report both **area-weighted total or mean bias** and local/subgroup performance on independent, representative data; check low and high biomass, forest type, terrain and site separately. References themselves can carry systematic errors into estimated bias and must be documented.

## Distinguishing forest from bare ground

There are two related but different questions:

- **Between locations:** can the method distinguish forest from water, bare ground, desert and other surfaces, including mixed or boundary pixels? False forest signals over bare ground can add spurious biomass across a large area; missed forest can remove biomass from the total.
- **Within a forest pixel:** can the radar contribution associated with ground be separated meaningfully from the contributions of trunks, branches and canopy? A forest pixel can include both. Correctly labelling a location as forest does not automatically separate those contributions or establish that two profile peaks represent ground and canopy.

Surface moisture, roughness, terrain, acquisition geometry, temporal variation and signal processing can affect both questions. Sharp or separated peaks are hypotheses, not proof of physically distinct layers. Profile peaks may be unstable, hit the limits of the chosen height grid or move substantially with the sampled image position. In the original work, a small image-offset test changed some reconstructed peak positions by tens of metres; this is a diagnostic of sensitivity, not proof of true forest-height change. See the [saved sensitivity table](data/tables/lut_to_image_mapping_sensitivity.csv) and [handover report](docs/Handover%20Report.pdf#page=13).

The original [multi-site terrain experiment](data/tables/multi_site_random_vs_loso_comparison.csv) is a starting point: it compared desert, forest and water across multiple sites and found weaker signal-only performance when whole sites were held out than in a random-pixel split. Site labels were based on selected areas rather than independently verified pixel-level classes, so the result does not establish a reliable forest detector. The [report](docs/Handover%20Report.pdf#page=11) discusses the geometry and site-identity confounding.

## Experiments that would move this forward

- **Test signal separation:** use independently checked forest and non-forest reference areas across multiple sites, including transitions. Compare signal-only, geometry-only and combined features against a simple class baseline. Hold out entire sites, and report a confusion matrix, forest omission and false-forest rates by site and condition.
- **Check profile stability:** quantify how peaks and features change with nearby image/LUT mapping, processing choices, phase convention and acquisition geometry. Record vertical heights and horizontal locations separately, include boundary hits, and compare with independent controls rather than tuning against the final evaluation data.
- **Test biomass prediction:** assemble suitable plot or calibrated biomass references, record the target's definition and provenance, then evaluate simple and radar-informed models on held-out plots and sites. Report reference uncertainty and performance across biomass ranges, including possible radar saturation.
- **Test aggregation:** form representative, area-weighted regional means and totals; compare against independently estimated totals, quantify bias and uncertainty at several spatial scales, and account for spatially correlated errors and missing coverage. A result that looks good only at one site or because of shared reference biases is not yet evidence of regional accuracy.

These are proposed investigations, not established project results. Details of current code and next research tasks are in the [pipeline guide](PIPELINE_GUIDE.md) and [research roadmap](RESEARCH_ROADMAP.md).

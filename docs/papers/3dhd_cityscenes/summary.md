# 3DHD CityScenes — High-Definition Maps in High-Density Point Clouds

**Citation**: Plachetka et al., *3DHD CityScenes: High-Definition Maps in High-Density Point Clouds*, IEEE ITSC 2022. [Zenodo dataset](https://zenodo.org/records/7085090) · [DevKit (read-only)](https://github.com/volkswagen/3DHD_devkit) · [Paper at IEEE Xplore (paywalled)](https://ieeexplore.ieee.org/document/9921866).

> **Paper PDF not included** — the ITSC 2022 paper is paywalled on IEEE Xplore and not freely available as a preprint. Summary below is compiled from the Zenodo / GitHub README, the project's existing data layer, and follow-up papers by the same authors.

## Dataset

- **Coverage**: 127 km of road in inner-city Hamburg, Germany. 467 km of individual lanes.
- **Format**: high-density LiDAR point clouds, globally referenced (UTM zone 32N — `EPSG:32632`). Includes ego-vehicle trajectories.
- **Annotation count**: 266,762 individual map elements.
- **Element types**: lane markings (per-class: solid / dashed / stop_line), polygon markings (10 classes incl. pedestrian crossings, arrows, chevrons), curbs / boundaries, lanes (centerlines), traffic signs, traffic lights, poles.
- **Sample density**: ~57k samples in train, ~5k in val, ~5k in test (per repo's split index).
- **Disk size**: ~1.2 TB generated (point clouds + BEVs + JSON GT).

## Sample structure (per the project's `loaders/`)

Each sample carries:

- **Point cloud** — `(N, 4)`-shaped binary `.bin` per tile (x, y, z, intensity).
- **BEV image** — pre-rendered 1024 × 1024 PNG at 0.05 m/px (intensity / max-z / min-z 3-channel).
- **Sample pose** — `SamplePose(x_utm, y_utm, yaw_deg, ...)`.
- **GT elements** — JSON files (per-class: `MarkingLines.json`, `Polygons.json`, `Boundaries.json`, `TrafficSigns.json`, etc.) carrying UTM polylines / polygons / points + per-element attributes (kind, validity flags, class labels).

The project's data layer (`src/loaders/three_dhd/`) reimplements parsing of all of these natively; the official VW DevKit is read-only inspiration only (CLAUDE.md rule 3).

## 3DHDNet (the baseline detection pipeline shipped with the DevKit)

- A multi-task LiDAR-based 3D detection network for traffic signs / lights / poles.
- Voxel encoder + per-class decoder heads.
- Designed for the 3D aerial elements specifically; ground markings are detected via a separate 2.5D BEV branch.
- Training: batch size 1 per GPU (effective 2 across 2 GPUs), ~2 days at 60m extent.

A follow-up paper, **Plachetka et al. *DNN-Based Map Deviation Detection in LiDAR Point Clouds* (IEEE Open Journal of Intelligent Transportation Systems, 2023)**, extends 3DHDNet to map deviation detection — comparing detected elements against an existing HD-map reference to flag NEW / MODIFIED / UNCHANGED / REMOVED.

## Coordinate frames

- **UTM** (zone 32N, EPSG:32632) — global frame for all GT and dataset poses.
- **VRF** (vehicle reference frame) — sample-local frame: origin at sample pose, +x = vehicle forward, +y = vehicle left. Implemented in `src/core/vrf.py`.

The project's heads predict in VRF and back-project to UTM at the boundary (`vrf_to_utm` in `_bev_bases.py:173`).

## License + access

- Dataset: **CC BY-NC-SA 4.0** (non-commercial, share-alike). Free download from Zenodo.
- DevKit: **MIT** (free use). Repo archived 2023-08-08.
- Paper: paywalled on IEEE Xplore; preprints not available.

## Relevance to this project

This is **the project's training and validation dataset**. Every config under `configs/datasets/3dhd.yaml` and every loader under `src/loaders/three_dhd/` exists to consume this dataset.

The project's `MapElement` schema is broadly compatible with 3DHD's element-class taxonomy (per-kind lane markings, polygon markings, curbs, lanes, signs/lights/poles), with adaptations:
- 3DHD's class names → our `ElementType` enum + `attributes.kind`.
- 3DHD's per-tile JSON files → our unified `Sample.gt_elements: list[MapElement]`.

**3DHDNet itself is not directly relevant to our head architecture** — it's a per-class voxel detector for 3D aerial elements only. Our 3D aerial branch (Phase-3) will likely revisit 3DHDNet's encoder design when it lands; until then, the relevance is dataset-only.

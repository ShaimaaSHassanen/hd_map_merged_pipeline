# HD Map Pipeline

End-to-end multi-modal HD map generation pipeline. Three modality branches (2.5D BEV ground, 3D LiDAR aerial, 2D RGB camera) feed a query-based fusion layer where per-head learnable queries cross-attend to the modalities each head needs, then decode directly to vector outputs (polylines, polygons, point + attributes, lane-graph edges). Outputs are routed through per-class confidence scoring; high-confidence elements export to Lanelet2 / NDS / OpenDRIVE; low-confidence elements queue for human review and feed an active-learning fine-tune loop.

The architecture below is the **target end state** reached across the phased roadmap (query fusion + cross-modal heads land in Phase 3; aerial + camera branches in Phase 4; change detection in Phase 9). The codebase today is a partial-state foundation — the [Roadmap](#roadmap) section below tracks how we get from here to there in dependency-ordered phases.

## Final-state architecture

```mermaid
graph LR
    %% Datasets
    subgraph "Data Ingestion"
        ThreeDHD[3DHD CityScenes<br/>LiDAR + GT HD map<br/>+ trajectories]
        Production[Production capture<br/>LiDAR + BEV + cameras<br/>no GT labels]
    end

    ThreeDHD & Production --> PreProc{Pre-processing}

    %% Modality preprocessing
    PreProc --> VoxelGen[3D Voxelization<br/>40 cm cubic voxels]
    PreProc --> BEVGen[2.5D BEV Generation<br/>intensity / max-z / min-z<br/>+ OSM / Trajectory features]
    PreProc --> CamPrep[Camera frames<br/>intrinsics + extrinsics]

    %% Per-modality backbones (inference data flow)
    subgraph "Feature Extraction (Backbones)"
        BEVGen --> GroundBackbone[SegFormer<br/>BEV Encoder]
        VoxelGen --> AerialBackbone[3D Voxel Encoder<br/>3D U-Net]
        CamPrep --> CamBackbone[2D image backbone<br/>ResNet / ViT]
    end

    %% Training-time pre-conditions (weight initialization, not runtime data flow)
    subgraph "Pre-training (training-time only)"
        SSL[SSL Pre-training<br/>MAE on unlabeled BEV crops]
        KD[Knowledge Distillation<br/>Teacher → Student on aerial GT]
        ImgNet[ImageNet pre-training]
    end

    SSL -.->|pretrained init| GroundBackbone
    KD -.->|pretrained init| AerialBackbone
    ImgNet -.->|pretrained init| CamBackbone

    %% Modality dropout & Fusion
    GroundBackbone & AerialBackbone & CamBackbone --> Dropout{Modality dropout}

    subgraph "Query-Based Fusion"
        Dropout --> QLane[Line marking queries<br/>attend: ground + cam]
        Dropout --> QCurb[Curb queries<br/>attend: ground + aerial + cam]
        Dropout --> QSign[Sign queries<br/>attend: aerial + cam]
        Dropout --> QLight[Light queries<br/>attend: aerial + cam]
        Dropout --> QPole[Pole queries<br/>attend: aerial + cam]
        Dropout --> QArrow[Polygon marking queries<br/>attend: ground + cam]
        Dropout --> QTopo[Road topology queries<br/>attend: ground + aerial]
    end

    %% Decoders, Exporting, and Fine-Tuning Subsection
    subgraph "Downstream: Decoders, Export & Fine-Tuning"
        %% Vector Decoders
        QLane & QCurb --> DecPoly[Polyline + Style Decoder]
        QArrow --> DecPolygon[Polygon + Class Decoder]
        QSign & QLight & QPole --> DecPoint[Point + Attributes Decoder]
        QTopo --> DecGraph[Lane-graph Edge Decoder]

        %% Confidence & Routing
        DecPoly & DecPolygon & DecPoint & DecGraph --> Conf{Confidence Check}

        %% Change Detection vs. existing HD map (new tile from scratch, or incremental update)
        ExistingMap[(Existing HD Map<br/>Lanelet2 / NDS<br/>optional)] -.-> ChangeDet{Change Detection<br/>NEW / MODIFIED /<br/>UNCHANGED / REMOVED}
        Conf -- High Conf --> ChangeDet

        %% Exporting
        ChangeDet --> Export[Multi-format Export<br/>Lanelet2 / NDS / OpenDRIVE<br/>full tile or incremental patch]

        %% Fine-Tuning Loop
        Conf -- Low Conf --> Review[Human Review Queue]
        Review --> FineTune[Per-Class Fine-Tune<br/>Modular Weights Update]
    end

    %% Styling
    style PreProc fill:#f9f,stroke:#333,stroke-width:2px
    style Dropout fill:#fcf,stroke:#333,stroke-width:2px
    style Conf fill:#f9f,stroke:#333,stroke-width:2px
    style ChangeDet fill:#f9f,stroke:#333,stroke-width:2px
    style FineTune fill:#bbf,stroke:#333,stroke-width:2px
    style SSL fill:#dfd,stroke:#333,stroke-width:2px
    style KD fill:#dfd,stroke:#333,stroke-width:2px
    style ImgNet fill:#dfd,stroke:#333,stroke-width:2px
```

## Two operating modes

| Mode | Input | Output | Purpose |
|---|---|---|---|
| Training/dev | 3DHD CityScenes (PC binaries + GT HD map + trajectories + optional BEVs) | Trained branch checkpoints | Develop and validate models |
| Production | Captured PC `.bin` tiles + BEV PNGs + camera frames (no GT) | Generated HD map (Lanelet2 / NDS / OpenDRIVE) | Real-world map generation |

The data layer abstracts both modes behind a single `Sample` schema — branches and downstream stages are agnostic to the source.

## System requirements

| Component | Minimum | Recommended |
|---|---|---|
| OS | Linux (tested on Ubuntu 22.04) | Linux |
| Python | 3.11 | 3.11 |
| GPU | NVIDIA, ≥ 8 GB VRAM, sm_61+ (GTX 10-series and newer) | ≥ 16 GB VRAM, Ampere (RTX 30-series) or newer |
| CUDA driver | 12.x (any minor — torch wheels are minor-version forward-compatible) | ≥ 12.4 |
| RAM | 16 GB (3DHD point clouds are 100M+ points per tile and load fully into RAM today) | 32 GB+ |
| Disk | 30 GB for the 3DHD CityScenes dataset, plus ~10 GB for checkpoints / logs | SSD strongly recommended |

### Tested setup

- Ubuntu 22.04 + NVIDIA driver 535 (CUDA 12.2 capability)
- GTX 1080 (Pascal, 8 GB) + Python 3.11.15 + torch 2.6.0+cu124

### GPU-specific notes

- **Pascal (GTX 10-series, 8 GB)** — supported but tight on VRAM. Pin `torch==2.6.0` (Pascal binaries get dropped in torch 2.7+) and use the OOM-tuned settings below. Without them the SegFormer + 6 heads OOM on an 8 GB card.

  **Per-box settings** in `.env`:
  ```bash
  HD_MAP_DEVICE=auto
  HD_MAP_MIXED_PRECISION=true       # fp16 autocast — halves activation memory
  ```

  **Model-architecture settings** in [configs/training/train_ground.yaml](configs/training/train_ground.yaml) (these change baseline numbers, so edit here, not in `.env`):
  ```yaml
  branch:
    backbone_variant: MiT-B0     # was MiT-B2 — ~1.2 GB smaller activations
    bev_crop_size_px: 512        # was 1024 — ~4× less self-attention memory; ±12.8 m FOV
  trainer:
    batch_size: 1
  ```

  Gradient checkpointing on the encoder is **always on** — no knob needed; it's free memory at a small compute cost and has zero impact on baseline numbers. If still tight, run training from a TTY (`sudo systemctl stop gdm`) to free the ~2 GB the desktop session takes. **Note**: any non-default `backbone_variant` / `bev_crop_size_px` values mean the resulting F1 numbers are *not* the canonical Phase 0 baseline — keep them as a separate experimental config and re-run with the defaults on a larger box for the apples-to-apples anchor.
- **Ampere or newer** — bump `batch_size` to 2 or 4 and consider switching `mixed_precision` to bf16 in the trainer (currently fp16 for Pascal compatibility).

## Prerequisites

1. **Conda** (Miniconda or Anaconda) — the project ships an `environment.yml` and is conda-only; there is no `pyproject.toml` / `pip install` path today.
2. **NVIDIA drivers** matching the GPU spec above. PyTorch wheels bundle their own CUDA runtime; only the host driver matters.
3. **3DHD CityScenes dataset** — for training/dev mode. Download from the [3DHD CityScenes project page](https://github.com/volkswagen/3DHD_devkit) (mirror; the canonical site moves). Unzip somewhere with ~30 GB free and point `HD_MAP_DATASET_ROOT` at it.
4. **Hugging Face cache** — the SegFormer encoder (`nvidia/mit-b2`, ~100 MB) auto-downloads on first run. Set `HF_HOME` if you want to control where it lands.

The full dataset isn't required to run tests (`pytest -q`) or smoke the training plumbing (`--max-iters 5 --dry-run`); only the end-to-end train + evaluate runs need the real data.

## Quickstart

```bash
# 1. Create env (conda)
conda env create -f environment.yml
conda activate hdmp

# 2. Configure dataset paths
cp .env.example .env
$EDITOR .env

# 3. Sanity-check the data layer
python scripts/prepare_dataset.py --config configs/dataset/3dhd_cityscenes.yaml --limit 5

# 4. Train a branch end-to-end on the 3DHD train split
python scripts/train_ground.py --config configs/training/train_ground.yaml
python scripts/train_aerial.py --config configs/training/train_aerial.yaml

# 5. Watch training live in TensorBoard (separate terminal, while step 4 runs)
tensorboard --logdir ${HD_MAP_LOG_DIR:-./logs}
# Then open http://localhost:6006 — see step §"TensorBoard logging" below for the scalar tags.

# 6. Run inference and emit Lanelet2 + NDS
python scripts/run_inference.py --dataset three_dhd  --split test --out outputs/run_001
python scripts/run_inference.py --dataset production --data-root /path/to/prod --out outputs/run_002

# 7. Re-ingest reviewed low-confidence elements
python scripts/ingest_review.py --reviewed outputs/run_001/review/reviewed.jsonl
```

## TensorBoard logging

Every training run writes scalars to a timestamped subdirectory under
`${HD_MAP_LOG_DIR:-./logs}/<branch_name>/<YYYYMMDD-HHMMSS>/`. Watch live:

```bash
tensorboard --logdir ${HD_MAP_LOG_DIR:-./logs}
```

Scalar tags emitted per run:

| Tag | Cadence | What it shows |
|---|---|---|
| `train/loss/total` | every step | Weighted sum of all per-head losses (the optimization target) |
| `train/loss/<head>` | every step | Per-head loss component, e.g. `train/loss/curbs`, `train/loss/road_topology` |
| `train/lr` | every step | Current learning rate |
| `val/val_loss/<head>` | every epoch | Per-head loss on the val split |
| `val/val_pr/<kind>` / `val_re/<kind>` / `val_f1/<kind>` | every epoch | Per-`kind` precision / recall / F1 (e.g. `val_f1/solid`, `val_f1/pedestrian_crossing`) — same numbers that go into the baseline doc tables |
| `val/val_pr/topology_<relation_type>` etc. | every epoch | Topology-edge metrics, namespaced under `topology_<relation_type>` so they don't collide with per-class kinds |
| `val/val_f1/macro` | every epoch | Mean F1 across all per-`kind` line/polygon/curb metrics — single summary scalar, easiest knob to watch for regressions over epochs |
| `val/val_f1/topology_macro` | every epoch | Mean F1 across topology relation_types — separate from `macro` so the weak-baseline topology score doesn't drag the overall summary down |
| `val/val_gt_count/<kind>` | every epoch | GT element count per `kind` on the val split (e.g. `val_gt_count/solid`). Mirrors the GT-count column of the baseline doc tables — useful when an F1 of 0 turns out to be "no GT in the val split" rather than a bug. |

Override the log directory per-box via `HD_MAP_LOG_DIR` in `.env`, or per-run via the
`trainer.tensorboard_dir` knob in [configs/training/train_ground.yaml](configs/training/train_ground.yaml). Set
`tensorboard_dir: null` (or unset `HD_MAP_LOG_DIR`) to disable logging entirely.

The trainer also prints `[tensorboard] writing to <path>` at startup so you can copy the path
straight into the `--logdir` argument if you have multiple branches running concurrently.

## Section deep-dives

The root README is intentionally brief. Each subsystem has its own README with the deep specifics:

| Section | Path | Covers |
|---|---|---|
| Core | [src/core/README.md](src/core/README.md) | `MapElement` schema, `UnifiedDescriptor`, registries, type catalog |
| Loaders | [src/loaders/README.md](src/loaders/README.md) | On-disk binary/JSON readers + CRS conversion; how to add a new file format |
| Data | [src/data/README.md](src/data/README.md) | `Sample` schema; 3DHD vs production dataset; **plug in your own data** |
| Branches | [src/branches/README.md](src/branches/README.md) | Branch / Head ABCs; **how to add a new head** |
| 2.5D ground branch | [src/branches/ground/README.md](src/branches/ground/README.md) | SegFormer + MAE + weakly-supervised + per-head decoders; **Phases 0, 2, 3 land here** (ground polish + extended channels). Phase 1 partially affects this branch via the `forward_features` refactor. |
| 3D aerial branch | [src/branches/aerial/README.md](src/branches/aerial/README.md) | Voxel encoder + 3D U-Net + KD; **lands under Phase 4** |
| 2D camera branch | [src/branches/camera/README.md](src/branches/camera/README.md) | Perspective RGB + 2D image backbone; **lands under Phase 4** |
| Training | [src/training/README.md](src/training/README.md) | Trainers, schedules, checkpoint conventions |
| Fusion | [src/fusion/README.md](src/fusion/README.md) | Cross-branch element merging + dedup |
| Confidence | [src/confidence/README.md](src/confidence/README.md) | Scoring + routing thresholds |
| Review | [src/review/README.md](src/review/README.md) | Human-review loop + training-DB feedback |
| Export | [src/export/README.md](src/export/README.md) | Lanelet2 / NDS mappings; **how to add a new exporter** |
| Change detection | [src/change_detection/README.md](src/change_detection/README.md) | Diff predictions vs existing HD map; full-tile or incremental-patch output (**Phase 9**) |
| Pipeline | [src/pipeline/README.md](src/pipeline/README.md) | Runner stages + extension points |
| Scripts | [scripts/README.md](scripts/README.md) | Every CLI script with example invocations |

## Reference papers

- Tang et al. (2022). *THMA: Tencent HD Map AI System for Creating HD Map Annotations.* arXiv:2212.11123.
- Plachetka et al. (2022). *3DHD CityScenes: High-Definition Maps in High-Density Point Clouds.*

## Roadmap

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

| # | Phase | Goal | Status | Related sub-folder READMEs |
|---|---|---|---|---|
| **0** | Ground-branch MVP on 3DHD | Trained-to-convergence ground branch with per-class metrics, plus a deliberately-weak `road_topology` floor that Phase 3 will improve on. | 🟡 | [branches/ground](src/branches/ground/README.md) · [training](src/training/README.md) |
| **1** | Query-based fusion + per-head cross-modal heads (foundational scaffold) | Lay the architectural foundation: per-head learnable queries with `attend_to: list[str]`, top-level `branches/heads/` package, learnable vector decoders. **Includes branch-declared data requirements** (`Branch.requires: list[str]` — e.g. `["bev_image"]` for ground, `["voxel_grid"]` for aerial — so the trainer auto-configures the dataset's `enable_*` flags and refuses to silently emit empty data for a field a branch declared it needs). Single-modality at this point — every head's `attend_to` is `["ground"]`. **Moved up so Phase 4 (Aerial + Camera) can be started in parallel with Phases 2 + 3.** | ⬜ | [fusion](src/fusion/README.md) · [branches](src/branches/README.md) · [branches/ground](src/branches/ground/README.md) · [pipeline](src/pipeline/README.md) · [training](src/training/README.md) · [export](src/export/README.md) |
| **2** | Vector outputs | Replace placeholder mask→rectangle outputs with proper polyline / polygon / point+(size,yaw) vectors across the board. Independent of multi-branch work. | ⬜ | [branches/ground](src/branches/ground/README.md) · [export](src/export/README.md) |
| **3** | 3DHD with extended BEV channels | Enrich the BEV input with OSM road + trajectory channels (3 → 7); verify the channels actually help, especially for `road_topology`. Independent of multi-branch work. | ⬜ | [loaders](src/loaders/README.md) · [branches/ground](src/branches/ground/README.md) |
| **4** | Aerial + Camera branches | Plug the two missing modality branches into the foundation as pure feature extractors; declare each branch's `requires` (mechanism landed in Phase 1); flip `attend_to` lists on relevant heads. Blocked only on Phase 1. | ⬜ | [branches/aerial](src/branches/aerial/README.md) · [branches/camera](src/branches/camera/README.md) · [branches](src/branches/README.md) · [data](src/data/README.md) · [training](src/training/README.md) |
| **5** | Modality dropout | Branches degrade gracefully when a modality is absent; mixed 3DHD (no camera) + production (with camera) batches train without crashing. | ⬜ | [training](src/training/README.md) · [data](src/data/README.md) · [fusion](src/fusion/README.md) · [branches/camera](src/branches/camera/README.md) |
| **6** | Production data ingestion + transfer eval | Run the 3DHD-trained model on production data, no GT labels — qualitative evaluation only. | ⬜ | [pipeline](src/pipeline/README.md) · [data](src/data/README.md) · [loaders](src/loaders/README.md) · [review](src/review/README.md) · [branches/camera](src/branches/camera/README.md) |
| **7** | Production fine-tuning loop | Close the active-learning loop — low-confidence detections → review queue → reviewed labels → per-head fine-tune that doesn't disturb other classes. | ⬜ | [review](src/review/README.md) · [pipeline](src/pipeline/README.md) |
| **8** | OpenDRIVE export | Add OpenDRIVE alongside Lanelet2 + NDS. Lowest priority — held until Lanelet2 + NDS are validated end-to-end on production data. | ⬜ | [export](src/export/README.md) |
| **9** | HD map change detection + incremental updates | Either construct a new HD map tile or update an existing one by emitting only the deltas (NEW / MODIFIED / UNCHANGED / REMOVED). When no existing map is supplied, every prediction is `NEW` and output is a full tile (Phase 8 behaviour). | ⬜ | [change_detection](src/change_detection/README.md) · [export](src/export/README.md) · [pipeline](src/pipeline/README.md) |

> **Phase numbering history:** the original ordering had Phase 1 = Vector outputs, Phase 2 = Extended BEV channels, Phase 3 = Query fusion, Phase 4 = Aerial + Camera. We swapped Phases 1 and 3 so that the multi-branch architectural foundation (the new Phase 1) lands as early as possible, unblocking parallel work on aerial + camera (Phase 4) alongside the ground-branch polish (Phases 2 + 3). Sub-folder `## Roadmap Tasks` sections use the new numbering.
# HD Map Pipeline

End-to-end multi-modal HD map generation pipeline. Three modality branches (2.5D BEV ground, 3D LiDAR aerial, 2D RGB camera) feed a query-based fusion layer where per-head learnable queries cross-attend to the modalities each head needs, then decode directly to vector outputs (polylines, polygons, point + attributes, lane-graph edges). Outputs are routed through per-class confidence scoring; high-confidence elements export to Lanelet2 / NDS / OpenDRIVE; low-confidence elements queue for human review and feed an active-learning fine-tune loop.

The architecture below is the **target end state** reached across the phased roadmap (query fusion + cross-modal heads landed in Phase 1; aerial + camera branches in Phase 3; change detection in Phase 7). The codebase today is a partial-state foundation — the [Roadmap](#roadmap) section below tracks how we get from here to there in dependency-ordered phases.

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

    %% Cross-modal fusion (with training-time modality dropout)
    GroundBackbone & AerialBackbone & CamBackbone --> Fusion{Multi-modal fusion}

    subgraph "Query-Based Fusion"
        Fusion --> QLane[Line marking queries<br/>attend: ground + cam]
        Fusion --> QCurb[Curb queries<br/>attend: ground + aerial + cam]
        Fusion --> QSign[Sign queries<br/>attend: aerial + cam]
        Fusion --> QLight[Light queries<br/>attend: aerial + cam]
        Fusion --> QPole[Pole queries<br/>attend: aerial + cam]
        Fusion --> QArrow[Polygon marking queries<br/>attend: ground + cam]
        Fusion --> QTopo[Road topology queries<br/>attend: ground + aerial]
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
    style Fusion fill:#fcf,stroke:#333,stroke-width:2px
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
| Disk | 30 GB for the 3DHD CityScenes dataset, plus ~10 GB per training run under `runs/` | SSD strongly recommended |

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

  **Model-architecture settings** in [configs/branches/ground.yaml](configs/branches/ground.yaml) (these change baseline numbers, so edit here, not in `.env`):
  ```yaml
  # configs/branches/ground.yaml
  backbone_variant: MiT-B0     # was MiT-B2 — ~1.2 GB smaller activations
  bev_crop_size_px: 512        # was 1024 — ~4× less self-attention memory; ±12.8 m FOV
  ```
  …and `batch_size: 1` under `trainer:` in [configs/training.yaml](configs/training.yaml).

  Gradient checkpointing on the encoder is **always on** — no knob needed; it's free memory at a small compute cost and has zero impact on baseline numbers. If still tight, run training from a TTY (`sudo systemctl stop gdm`) to free the ~2 GB the desktop session takes. **Note**: any non-default `backbone_variant` / `bev_crop_size_px` values mean the resulting F1 numbers are *not* the canonical Phase 0 baseline — keep them as a separate experimental config and re-run with the defaults on a larger box for the apples-to-apples anchor.
- **Ampere or newer** — bump `batch_size` to 2 or 4 and consider switching `mixed_precision` to bf16 in the trainer (currently fp16 for Pascal compatibility).

## Prerequisites

1. **Conda** (Miniconda or Anaconda) — the project ships an `environment.yml` and is conda-only; there is no `pyproject.toml` / `pip install` path today.
2. **NVIDIA drivers** matching the GPU spec above. PyTorch wheels bundle their own CUDA runtime; only the host driver matters.
3. **3DHD CityScenes dataset** — for training/dev mode. Download from the [3DHD CityScenes project page](https://github.com/volkswagen/3DHD_devkit) (mirror; the canonical site moves). Unzip somewhere with ~30 GB free and point `HD_MAP_DATASET_ROOT` at it.
4. **Hugging Face cache** — the SegFormer encoder (`nvidia/mit-b2`, ~100 MB) auto-downloads on first run. Set `HF_HOME` if you want to control where it lands.

The full dataset isn't required to run tests (`pytest -q`) or smoke the training plumbing (`--max-iters 5 --dry-run`); only the end-to-end train + evaluate runs need the real data.

## Quickstart

Three stages: **Setup** (one-time), **Training** (iterate per branch), **Inference** (deploy / evaluate).

### Setup

```bash
# 1. Create env (conda — no pip install path)
conda env create -f environment.yml
conda activate hdmp

# 2. Configure paths via .env (HD_MAP_DATASET_ROOT, HD_MAP_RUNS_DIR, HD_MAP_PHASE, etc.)
cp .env.example .env
$EDITOR .env

# 3. Sanity-check the data layer (verifies tile loading + BEV + voxelization on 5 samples)
python scripts/prepare_dataset.py --config configs/datasets/3dhd.yaml --limit 5
```

### Training

Two scripts:

- **`scripts/train.py`** — unified supervised training. Heads are top-level (`src/heads/`) and modality-agnostic, so the supervised path is shared across branches. `--branch <ground|aerial>` selects which one runs.
- **`scripts/pretrain_<branch>.py`** — branch-specific pre-training curricula that don't fit the unified shape (MAE on unlabeled BEV crops for ground; KD distillation for aerial — these have per-branch optimizer schedules and different loss surfaces).

Each script composes its effective config from `configs/training.yaml` (shared trainer defaults + augmentation) + `configs/branches/<branch>.yaml` (architecture + `enabled_heads` registry-key list) + `configs/datasets/3dhd.yaml` (dataset properties; `split` set to `train`/`val` at runtime) + per-head `configs/heads/<head_name>.yaml` (loss_weight + kwargs). The shared composition lives in `src/training/setup.py::build_trainer` — both `train.py` and `pretrain_*.py` call it.

```bash
# Branch-specific pre-training curricula (run before supervised training).
python scripts/pretrain_ground.py --phase mae --max-iters 20000
python scripts/pretrain_ground.py --phase weakly_supervised --max-iters 30000
python scripts/pretrain_aerial.py --phase distill --max-iters 30000

# Supervised training, ground branch. Lands in <runs_dir>/<phase>/<run_name>/ — phase groups
# runs that share an experiment label, run_name defaults to a UTC timestamp. Auto-resume
# picks up the most recent prior run in the same phase as cold-start weights, then writes
# fresh checkpoints into this run's own folder.
python scripts/train.py --branch ground --phase phase_b_dn --max-iters 50000

# Supervised training, aerial branch — Phase 3 wires up forward_features; today this is a
# smoke-only path.
python scripts/train.py --branch aerial --dry-run

# Override resume behaviour: `--no-resume` cold-starts every component;
# `--resume-from <run_name>` pins to a specific prior run.
python scripts/train.py --branch ground --phase phase_b_dn --no-resume

# Watch live in TensorBoard (separate terminal). See §"TensorBoard logging" for the scalar tags.
tensorboard --logdir ${HD_MAP_RUNS_DIR:-./logs}
```

**Run / checkpoint layout** (lands under `${HD_MAP_RUNS_DIR:-./logs}`):

```
runs/
└── <phase>/                          ← e.g. phase_a, phase_b_dn, current (default)
    └── <run_name>/                   ← UTC timestamp by default; --run-name overrides
        ├── tb/
        │   └── events.out.tfevents.… ← TensorBoard event files for this run
        └── checkpoints/
            ├── backbones/
            │   ├── ground_2_5d.pt          ← latest snapshot
            │   ├── ground_2_5d.best.pt     ← best on tracked metric
            │   └── ground_2_5d.json        ← metadata sibling
            ├── heads/
            │   ├── curbs.pt
            │   ├── road_topology.pt
            │   ├── marking_line_detector.pt
            │   ├── marking_line_classifier/   ← per-class subdirectory
            │   │   ├── solid.pt
            │   │   ├── dashed.pt
            │   │   └── stop_line.pt
            │   └── marking_polygon_classifier/
            │       ├── pedestrian_crossing.pt
            │       └── ...
            └── decoders/
                ├── polyline.pt
                └── polygon.pt
```

Per-class subdirectories are the key seam for the active-learning loop: re-train one class on review-fed data, ship just that single `.pt` file, leave the rest untouched.

### Inference

```bash
# Default: auto-load the latest checkpointed run under <runs_dir>/<phase>/ (phase falls
# back to $HD_MAP_PHASE, then to "current"), 3DHD test split, emit Lanelet2 + NDS to
# outputs/run_001 + a review queue for low-confidence elements.
python scripts/run_inference.py --config configs/pipeline.yaml --out outputs/run_001

# Pick a specific phase + run.
python scripts/run_inference.py \
    --config configs/pipeline.yaml \
    --phase phase_b_dn --from-run 20260509T184500 \
    --out outputs/run_002

# Production data (no GT, just predictions).
python scripts/run_inference.py \
    --dataset production --data-root /path/to/prod \
    --out outputs/run_003

# Mix-and-match per-class checkpoints (active-learning workflow): assemble a checkpoint
# directory by hand, point inference at it via the explicit `--checkpoint-dir` override
# (bypasses --phase / --from-run). Missing files cold-start.
mkdir -p inference_ckpts/{backbones,heads/marking_line_classifier}
cp runs/phase_a/20260501T120000/checkpoints/backbones/ground_2_5d.pt   inference_ckpts/backbones/
cp runs/phase_a/20260501T120000/checkpoints/heads/curbs.pt             inference_ckpts/heads/
cp runs/phase_a/20260501T120000/checkpoints/heads/marking_line_detector.pt   inference_ckpts/heads/
cp runs/phase_a/20260501T120000/checkpoints/heads/marking_line_classifier/solid.pt    inference_ckpts/heads/marking_line_classifier/
cp runs/phase_b/20260509T184500/checkpoints/heads/marking_line_classifier/dashed.pt   inference_ckpts/heads/marking_line_classifier/
cp runs/phase_b/20260509T184500/checkpoints/heads/marking_line_classifier/stop_line.pt   inference_ckpts/heads/marking_line_classifier/
python scripts/run_inference.py --config configs/pipeline.yaml --checkpoint-dir inference_ckpts/

# Smoke run: cap at 5 samples (no real exports written).
python scripts/run_inference.py --config configs/pipeline.yaml --max-samples 5
```

**Active-learning loop close**: re-ingest reviewed low-confidence elements back into the training database for the next per-class fine-tune.

```bash
python scripts/ingest_review.py --reviewed outputs/run_001/review/reviewed.jsonl
```

### Visualizing inference outputs

`scripts/visualize_inference.py` renders queue + exported elements over the BEV intensity image, color-coded **per `attributes["kind"]`** (lookup falls back to per-`ElementType` color when no `kind` is set) and alpha-weighted by confidence. The per-sample title carries `max_ext=<m>` — the largest VRF distance any vertex is from ego — so a degenerate head (sub-metre extents) is visible at a glance.

```bash
# Grid of 4 samples with BEV underlay, save to PNG.
python scripts/visualize_inference.py outputs/run_001 --grid 4 --out outputs/run_001/viz_grid.png

# A specific sample by id (the source.sample_id field on a queued element).
python scripts/visualize_inference.py outputs/run_001 --sample-id OP_1/001542 --out viz.png

# UTM-only global scatter, no dataset required (handy when data root isn't on the machine).
python scripts/visualize_inference.py outputs/run_001 --no-bev --out viz_global.png

# Stitch every sample's BEV intensity into one canvas + overlay all aggregated MapElements.
# Single-panel end-to-end map review (pairs with `aggregation.enabled: true`).
python scripts/visualize_inference.py outputs/run_001 --global-bev --out viz_global_bev.png
```

## TensorBoard logging

Every training run writes scalars to `${HD_MAP_RUNS_DIR:-./logs}/<phase>/<run_name>/tb/`,
co-located with that run's `checkpoints/` subfolder. Watch live:

```bash
tensorboard --logdir ${HD_MAP_RUNS_DIR:-./logs}
```

Scalar tags emitted per run:

| Tag | Cadence | What it shows |
|---|---|---|
| `train/loss/total` | every step | Weighted sum of all per-head losses (the optimization target) |
| `train/loss/<head>` | every step | Per-head loss component, e.g. `train/loss/curbs`, `train/loss/road_topology` |
| `train/lr` | every step | Current learning rate |
| `val/val_loss/<head>` | per full-val pass | Per-head loss on the val split |
| `val/val_pr/<kind>` / `val_re/<kind>` / `val_f1/<kind>` | per full-val pass | Per-`kind` precision / recall / F1 (e.g. `val_f1/solid`, `val_f1/pedestrian_crossing`) — same numbers that go into the baseline doc tables |
| `val/val_pr/topology_<relation_type>` etc. | per full-val pass | Topology-edge metrics, namespaced under `topology_<relation_type>` so they don't collide with per-class kinds |
| `val/val_f1/macro` | per full-val pass | Mean F1 across all per-`kind` line/polygon/curb metrics — single summary scalar, easiest knob to watch for regressions |
| `val/val_f1/topology_macro` | per full-val pass | Mean F1 across topology relation_types — separate from `macro` so the weak-baseline topology score doesn't drag the overall summary down |
| `val/val_gt_count/<kind>` | per full-val pass | GT element count per `kind` on the val split (e.g. `val_gt_count/solid`). Mirrors the GT-count column of the baseline doc tables — useful when an F1 of 0 turns out to be "no GT in the val split" rather than a bug |
| `val_subset/<same suffixes as val/*>` | every `val_every_n_steps_subset` | Cheap subset val (capped at `val_subset_size` samples) — live signal on long epochs without poisoning the canonical `val/*` series. Disabled when `val_every_n_steps_subset: null` |

Full val runs every `val_every_n_epochs` epochs **or** every `val_every_n_steps_full` steps (use the step cadence when an epoch is too long for end-of-epoch to be the only canonical signal); both paths drive `.best.pt` updates via `track_best_metric`. Subset val (`val_subset/*`) is the live-monitoring tier and is skipped on steps where step-based full val also fires. See [training/README.md#tiered-validation](src/training/README.md#tiered-validation).

Override the runs root per-box via `HD_MAP_RUNS_DIR` in `.env`, or per-run via the
`trainer.runs_dir` / `trainer.phase` / `trainer.run_name` knobs in
[configs/training.yaml](configs/training.yaml). TB events are always co-located with the
run's `checkpoints/` subfolder — no separate `tensorboard_dir` knob.

The trainer also prints `[trainer] run_dir=<path>` and `[tensorboard] writing to <path>`
at startup so you can copy the path straight into `--logdir` if you have multiple branches
running concurrently.

## Section deep-dives

The root README is intentionally brief. Each subsystem has its own README with the deep specifics:

| Section | Path | Covers |
|---|---|---|
| Core | [src/core/README.md](src/core/README.md) | `MapElement` schema, `UnifiedDescriptor`, registries, type catalog |
| Loaders | [src/loaders/README.md](src/loaders/README.md) | On-disk binary/JSON readers + CRS conversion; how to add a new file format |
| Data | [src/data/README.md](src/data/README.md) | `Sample` schema; 3DHD vs production dataset; **plug in your own data** |
| Branches | [src/branches/README.md](src/branches/README.md) | Branch / Head ABCs (`Branch`, `Head`, `QueryHead`); **how to add a new head** |
| Heads (top-level) | [src/heads/README.md](src/heads/README.md) | Cross-modal head package (sibling to `branches/`) — `QueryHead` subclasses + shared BEV scaffolds + per-class classifier. |
| Decoders (top-level) | [src/decoders/README.md](src/decoders/README.md) | Per-shape geometry decoders shared across heads (`PolylineDecoder`, `PolygonDecoder`); checkpointed independently under `<run_dir>/checkpoints/decoders/<name>.pt`. |
| 2.5D ground branch | [src/branches/ground/README.md](src/branches/ground/README.md) | SegFormer + MAE + weakly-supervised; **Phases 0, 2 land here** (ground polish + vector outputs). Phase 1's `forward_features` refactor lands on this branch; Phase 4's BEV-channel / backbone experiments revisit it. |
| 3D aerial branch | [src/branches/aerial/README.md](src/branches/aerial/README.md) | Voxel encoder + 3D U-Net + KD; **lands under Phase 3** |
| 2D camera branch | [src/branches/camera/README.md](src/branches/camera/README.md) | Perspective RGB + 2D image backbone; **lands under Phase 3** |
| Training | [src/training/README.md](src/training/README.md) | Trainers, schedules, checkpoint conventions |
| Fusion | [src/fusion/README.md](src/fusion/README.md) | Cross-branch element merging + dedup |
| Confidence | [src/confidence/README.md](src/confidence/README.md) | Scoring + routing thresholds |
| Review | [src/review/README.md](src/review/README.md) | Human-review loop + training-DB feedback |
| Export | [src/export/README.md](src/export/README.md) | Lanelet2 / NDS mappings; **how to add a new exporter** |
| Change detection | [src/change_detection/README.md](src/change_detection/README.md) | Diff predictions vs existing HD map; full-tile or incremental-patch output (**Phase 7**) |
| Pipeline | [src/pipeline/README.md](src/pipeline/README.md) | Runner stages + extension points |
| Aggregation | [src/aggregation/README.md](src/aggregation/README.md) | Multi-frame raster aggregation: splat per-sample dense head masks into a global UTM tile grid, skeletonize per tile, stitch across boundaries — one coherent `MapElement` per real-world feature instead of N parallel per-sample copies. The "deterministic road generation" thread of Phase 2. |
| Scripts | [scripts/README.md](scripts/README.md) | Every CLI script with example invocations |

## Concepts at a glance

Skim this once and the section deep-dives read more easily. Concepts are grouped by where they live in the pipeline, in flow order. All terms describe the **end state** of the roadmap; phase-specific implementation details live in section READMEs.

### Data ingestion

- **Modality** — one kind of input data: BEV image, 3D LiDAR voxel grid, RGB camera frame. The pipeline is multi-modal — the same physical location is observed through several at once.
- **`Sample`** — the unified per-frame data record. Holds pose + point cloud + voxel grid + BEV image + camera frames + (optional) GT labels. Both training data (3DHD CityScenes, with GT) and production data (raw captures, no GT) yield this same shape — branches and downstream stages don't care which.

### Feature extraction

- **Branch** — a per-modality feature extractor. A branch reads its modality from a `Sample`, runs a backbone, and outputs a feature tensor. Branches don't produce map elements directly — they produce features that heads consume. One branch per modality (`GroundBranch`, `AerialBranch`, `CameraBranch`). Each branch declares a `modality` alias (`"ground"`, `"aerial"`, `"camera"`) — the key heads see in `features_per_branch` and match against in `attend_to`. Decoupled from the registry name so heads' `attend_to` lists stay readable (`GroundBranch.name = "ground_2_5d"` but `modality = "ground"`).
- **Backbone** — the trainable network inside a branch (SegFormer for ground, 3D U-Net for aerial, ResNet/ViT for camera). Initialized from pre-training (see below) before supervised training.

### Pre-training (training-time only — initializes backbone weights, not part of inference flow)

- **SSL (Self-Supervised Learning)** — umbrella term for training methods that don't need GT labels. Used to bootstrap a backbone before supervised training.
- **MAE (Masked Auto-Encoder)** — concrete SSL technique: mask out patches of a BEV crop and train the network to reconstruct them. Pre-trains the ground backbone on unlabeled data.
- **KD (Knowledge Distillation)** — pre-training signal where a smaller "student" network learns to mimic a larger "teacher" network. Pre-trains the aerial branch.
- **ImageNet pre-training** — standard 2D image-classification weights used to initialize the camera backbone.

### Training cadence

- **Trainable component** — any parameter-bearing module the trainer manages: a branch's backbone, a head, a fusion module, a decoder. Each is identified by `(category, name)` and round-trips through `<run_dir>/checkpoints/<category>/<name>.{pt,best.pt,json}`. Branches own their backbone via `Branch.named_components()`; heads / fusion / decoders are top-level and registered through the trainer's `top_level_components` dict. See [training/README.md#checkpoint-conventions](src/training/README.md#checkpoint-conventions).
- **Iter-based termination** — `max_iters` is the primary stop condition; `epochs` defaults to a high sentinel (`10_000`) so per-run YAML or `--max-iters N` is what actually bounds the run.
- **Tiered validation** — full val (canonical `val/*` metrics, drives `.best.pt`) runs every `val_every_n_epochs` epochs; cheap subset val (`val_subset/*`, capped at `val_subset_size`) runs every `val_every_n_steps_subset` steps for live monitoring on long epochs.

### Fusion

- **Query** — a learnable vector representing "this is a slot for an instance of element-type X." Each head owns its own bank of queries (e.g. lane-marking head has 100 queries; sign head has 50). Queries are randomly initialized and learn during training to specialize on distinct instances of their element type.
- **Cross-attention** — the operation where queries pull information from branch feature tensors. Standard Transformer multi-head attention with queries as `Q` and branch features as `K` / `V`. After cross-attention, each query has absorbed context from the modalities its head selected.
- **Head** — a per-element-type detector. A head owns a bank of queries, picks which modalities those queries cross-attend to, runs the attention, then decodes the fused queries to `MapElement`s. Heads are modality-agnostic — adding a new element type means writing a new head + decoder, not touching any branch.
- **Fusion** — the umbrella term for the query-based cross-modal stage above + a final geometric dedup pass that catches the rare case of two heads producing colliding queries on the same physical object.

### Decoding

- **Decoder** — the module that converts a fused query vector into a structured `MapElement`. One per geometry kind:
  - Polyline decoder — lane markings, curbs.
  - Polygon decoder — crosswalks, arrows.
  - Point + attributes decoder — signs, lights, poles (point + size + yaw).
  - Lane-graph decoder — lane topology edges (predecessor / successor / merge / split).
- **`MapElement`** — the canonical detected-feature schema flowing through fusion → confidence routing → export. A polyline / polygon / point-with-attributes / graph edge tagged with an element type and confidence.

### Confidence routing

- **Confidence routing** — per-class threshold check on each `MapElement`. High-confidence elements pass to HD map export; low-confidence ones queue for human review.

### HD map export

- **HD map export** — writing the final `MapElement`s out as an industry-standard HD-map file. Each format has its own exporter that maps the canonical `MapElement` schema to that format's native types (e.g. `MARKING_LINE` → Lanelet2 `LineString`).
- **Lanelet2 / NDS / OpenDRIVE** — the three supported export formats. Lanelet2 + NDS are the primary targets; OpenDRIVE lands in Phase 6.
- **Change detection** — final-state-only behavior: when an existing HD map is supplied alongside the new predictions, export emits per-element diffs (`NEW` / `MODIFIED` / `UNCHANGED` / `REMOVED`) rather than a fresh tile from scratch. (Phase 7.)

### Active-learning loop

- **Active-learning loop** — the closed loop from confidence routing back into training. Low-confidence detections go to a human-review queue; reviewed labels become per-head training data; the next fine-tune updates only the head whose class was reviewed. No softmax coupling between classes, so fine-tuning one class can't disturb the others.

## Data flow in one paragraph

A `Sample` (BEV + voxel + camera frames, plus pose) lands in each branch in parallel; each branch's backbone produces a feature tensor for its modality. Every head's queries cross-attend to the subset of modality features that head needs and absorb their context. Each head's per-decoder converts those fused queries into structured `MapElement`s (polylines / polygons / points-with-attributes / graph edges). Fusion concatenates every head's `MapElement`s into one descriptor and does a final geometric dedup. Per-class confidence routes high-confidence elements through HD map export (Lanelet2 / NDS / OpenDRIVE — optionally as `NEW` / `MODIFIED` / `UNCHANGED` / `REMOVED` diffs against an existing map) and low-confidence ones to a human-review queue. Reviewed labels feed a per-head fine-tune that doesn't touch other classes' weights — closing the active-learning loop.

## References

Primary papers cited in the codebase / used as architectural reference. Each `docs/papers/<name>/` directory contains the original PDF + a `summary.md` that focuses on what's directly relevant to this project (algorithm specifics, defaults, where it fits / diverges from our design).

| Reference | Role for this project |
|---|---|
| [3DHD CityScenes](docs/papers/3dhd_cityscenes/summary.md) (Plachetka et al., ITSC 2022) | **Training + validation dataset.** Hamburg HD map in dense LiDAR. Drives every loader under `src/loaders/three_dhd/` and the dataset config at `configs/datasets/3dhd.yaml`. PDF paywalled. |
| [THMA](docs/papers/thma/summary.md) (Liu et al., AAAI 2023) | **System-level inspiration** — pre-training recipe (MAE + weakly-supervised), active-learning loop, SegFormer backbone choice. **Not** the head-architecture reference: THMA uses segmentation-then-vectorize, this project uses query-based DETR-style heads. |
| [MapTR](docs/papers/maptr/summary.md) (Liao et al., ICLR 2023) | **Foundational reference for query-based HD-map vectorization.** Permutation-equivariant point loss + edge-direction loss are wired into [`src/training/losses_perm.py`](src/training/losses_perm.py) and threaded through `fusion.hungarian` + `training.losses_set` via `geometry_kind`. Hierarchical point-level queries remain a possible refinement. |
| [VectorMapNet](docs/papers/vectormapnet/summary.md) (Liu et al., ICML 2023) | MapTR's predecessor — auto-regressive polyline generator. Reference only (don't build on it: auto-regressive decoders are slower to train and infer than MapTR's parallel approach). |
| [GlobalMapNet](docs/papers/globalmapnet/summary.md) (Shi et al., 2024) | **Multi-pass HD-map aggregation framework.** Stitches per-frame predictions (from MapTR-class backbones) into a globally-consistent map across multiple traversals. Phase-X extension for offline batch processing. |
| [DAB-DETR](docs/papers/dab_detr/summary.md) (Liu et al., ICLR 2022) | **Anchor-query reformulation** — queries as `(anchor, content)` pairs with sinusoidal positional encoding from anchor coordinates. Wired into `_QueryHeadScaffold` (`anchor_xy` + `content_query` + `pos_query_mlp`) and the multi-layer `fusion.DecoderLayer` stack. |
| [DN-DETR](docs/papers/dn_detr/summary.md) (Li et al., CVPR 2022) | **Denoising training** — feed noised GT as auxiliary queries, train the decoder to reconstruct. Implemented as the opt-in DN path in [`src/training/dn_training.py`](src/training/dn_training.py) (`DNConfig` per head; matching-only at inference). |
| [DINO](docs/papers/dino/summary.md) (Zhang et al., ICLR 2023) | **SOTA query-based detector aggregator** — DAB + DN + Deformable DETR + 3 new tricks (contrastive DN, mixed query selection, look-forward-twice). Long-term target if marginal gains over MapTR justify deformable-attention infrastructure. |

## Abbreviations

| Term | Meaning |
|---|---|
| **HD map** | High-Definition map — centimeter-accurate vector representation of the road environment (lane geometry, signs, signals, topology). The output of this pipeline. |
| **ABC** | Abstract Base Class — Python's `abc.ABC` mechanism for declaring an interface that subclasses must implement. Used throughout for `Branch`, `Head`, `QueryHead`, `Exporter`, `BaseDataset`. |
| **BEV** | Bird's-Eye View — top-down 2.5D rasterization of LiDAR + intensity + height channels. Input to the ground branch. |
| **LiDAR** | Light Detection And Ranging — the 3D point-cloud sensor whose output feeds the aerial branch. |
| **VRF** | Vehicle Reference Frame — coordinate frame centered on the ego-vehicle (x-forward, y-left). All branches operate in VRF; export converts back to UTM. |
| **UTM** | Universal Transverse Mercator — the absolute-world coordinate system the dataset and exports use. |
| **CRS** | Coordinate Reference System — generic term covering UTM, EPSG codes, etc. |
| **GT** | Ground Truth — the labeled HD map that supervised training targets. Present in 3DHD CityScenes; absent in production capture. |
| **PR / RE / F1** | Precision / Recall / F1-score — the per-class detection metrics tracked in `docs/baselines/phase_<N>.md` and TensorBoard. |
| **3DHD CityScenes** | The open-source training dataset (Volkswagen). LiDAR + GT HD map + ego trajectories. |
| **THMA** | Tencent HD Map AI System — the architectural reference paper this pipeline is modeled after. |
| **3DHDNet** | Plachetka et al.'s 3D-branch architecture — design inspiration for `AerialBranch`. |
| **MAE** | Masked Auto-Encoder — self-supervised pre-training of the ground backbone on unlabeled BEV crops. |
| **KD** | Knowledge Distillation — teacher-student pre-training of the aerial branch. |
| **SSL** | Self-Supervised Learning (umbrella term covering MAE). |
| **SegFormer / MiT** | The transformer-based segmentation backbone used for the ground branch. `MiT-B0`, `MiT-B2` etc. are size variants (B0 is smallest). |
| **OSM** | OpenStreetMap — used as an extended BEV channel for road context (Phase 3). |
| **Lanelet2** | Open-source HD-map format (one of the three export targets). |
| **NDS** | Navigation Data Standard — automotive HD-map format (export target). |
| **OpenDRIVE** | ASAM open road-network description format (export target, lands in Phase 6). |

## Roadmap

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

| # | Phase | Goal | Status | Related sub-folder READMEs |
|---|---|---|---|---|
| **0** | Ground-branch MVP on 3DHD | Trained-to-convergence ground branch with per-class metrics, plus a deliberately-weak `road_topology` floor that the Phase 3 architecture-refactor work will improve on. | ✅ | [branches/ground](src/branches/ground/README.md) · [training](src/training/README.md) |
| **1** | Query-based fusion + per-head cross-modal heads (foundational scaffold) | Architectural foundation: per-head learnable queries with `attend_to: list[str]`, top-level [`src/heads/`](src/heads/README.md) and [`src/decoders/`](src/decoders/) packages (siblings to `src/branches/`), shared geometry decoders. Includes branch-declared data requirements (`Branch.requires: list[str]` — e.g. `["bev_image"]` for ground, `["voxel_grid"]` for aerial — so the trainer auto-configures the dataset's `enable_*` flags and refuses to silently emit empty data for a field a branch declared it needs). Initial canonical map-schema superset (`MapElement` / `ElementType` covering the union of Lanelet2 + NDS + OpenDRIVE element taxonomies; final production lock-in is Phase 3). Single-modality at this point — every head's `attend_to` is `["ground"]`; aerial / camera branches scaffolded as pure feature extractors but their operational integration on production data is Phase 2. | ✅ | [fusion](src/fusion/README.md) · [branches](src/branches/README.md) · [heads](src/heads/README.md) · [branches/ground](src/branches/ground/README.md) · [branches/aerial](src/branches/aerial/README.md) · [branches/camera](src/branches/camera/README.md) · [pipeline](src/pipeline/README.md) · [training](src/training/README.md) · [export](src/export/README.md) · [core](src/core/README.md) |
| **2** | Corniche pilot — baseline HD map output, end-to-end | **First production-data milestone, scoped tight.** Get a complete HD map for the Corniche road through the pipeline: inference → fusion → confidence → deterministic road geometry → Lanelet2 export. Whatever architecture is simplest (currently unified-seg head + deterministic post-processing, validated working) is fine — the goal is *output quality on real data*, not architecture sophistication. Three concrete threads: (a) **fix up detection data** — taxonomy alignment with what the model can actually predict, kind-mismatch hardening, GT/prediction visual sanity; (b) **deterministic road generation** — turn raw per-class predictions into proper road shapes; the multi-frame raster [`aggregation`](src/aggregation/README.md) module is this thread's substrate (per-sample dense masks → global UTM tile raster → per-tile skeleton extraction → cross-tile stitching), with lane-into-road grouping / boundary closing / intersection inference layered on top; (c) **aerial 3D detections working for Corniche** — get the aerial branch producing usable point-cloud-based detections for the elements ground BEV can't see (poles, signs above lane height); first end-to-end exercise of the camera branch on production data. Element coverage stays at the schema-superset level shipped in Phase 1 (lanes, lane markings, curbs, basic signs, poles). Output is file-based (no DB yet, no per-class fine-tuning yet, no architecture refactor yet — those are all Phase 3). Goal: a usable Corniche HD map shipped end-to-end with whatever the current model produces. | 🟡 | [pipeline](src/pipeline/README.md) · [aggregation](src/aggregation/README.md) · [data](src/data/README.md) · [loaders](src/loaders/README.md) · [review](src/review/README.md) · [branches/ground](src/branches/ground/README.md) · [branches/aerial](src/branches/aerial/README.md) · [branches/camera](src/branches/camera/README.md) |
| **3** | West Bay expansion — architecture refactor + DB + schema lock + Qatar-specific labels | Expand coverage to West Bay area. Five threads bundled together because each one motivates the others: (a) **architecture refactor** — clean split into encoders / cross-modal heads / per-shape decoders the troubleshooting work in Phase 2 may have validated as needed (defer if Phase 2 baseline already meets target accuracy); per-class fine-tune seam landed here so individual heads can be updated without touching the shared encoder; (b) **DB-backed HD-map storage** — relational schema; exporters read from DB instead of flat files; natural integration point for `MapGroup` parent-stored inheritable attributes; (c) **HD map schema superset locked in and defined** — Phase 1 shipped the initial design pass; this is the production-lock-in pass after Corniche surfaced what real data needs; (d) **Qatar-specific training labels** — 3DHD covers Hamburg, doesn't cover the urban elements we need: intersection areas, crosswalks (as area), speed bumps, Qatar-specific sign types. Define the labelling schema, build the labelling tooling, ship a labelling effort; (e) **backbone fine-tuning experiments** — THMA-style MAE on unlabeled BEV + weakly-supervised pre-training (stubs in [trainer_ground.py](src/training/trainer_ground.py)) + encoder swap candidates + BEV channel enrichment (OSM road + trajectory-density channels). Production-data metrics from West Bay drive which experiments help. | ⬜ | [data](src/data/README.md) · [pipeline](src/pipeline/README.md) · [branches/ground](src/branches/ground/README.md) · [branches](src/branches/README.md) · [export](src/export/README.md) · [training](src/training/README.md) · [core](src/core/README.md) |
| **4** | 300 km ODD — full deployment + production fine-tuning foundation | Full operational design domain across all 300 km of mapped roads. Two parallel threads: (a) **element-coverage completion** — roundabouts, tunnels, bridges, multi-lane interchanges, bus-stop areas, restricted-area kinds (no-stopping, no-parking, detection); final `MapGroup` kinds (BUILDING_COMPOUND, ROAD, ROUTE) get their post-processors here; (b) **production fine-tuning foundation** — wire up the active-learning loop infrastructure (review queue → label ingest → per-head fine-tune trigger) so corrections from human reviewers actually flow back into the training database. Foundation only — the operational loop maturity is Phase 5. Production-volume scale validation. | ⬜ | [pipeline](src/pipeline/README.md) · [branches](src/branches/README.md) · [data](src/data/README.md) · [review](src/review/README.md) |
| **5** | Production fine-tuning loop — operational maturity | Close the active-learning loop on top of Phase 4's foundation — low-confidence detections → review queue → reviewed labels → per-head fine-tune that doesn't disturb other classes. **Runs in parallel with Phase 4's element-coverage thread** but documented sequentially since it depends on having low-confidence-element backlog (only available once Phase 2's Corniche pilot + Phase 3's West Bay expansion are producing predictions in volume). | ⬜ | [review](src/review/README.md) · [pipeline](src/pipeline/README.md) |
| **6** | Additional exporters (OpenDRIVE, NDS, CityGML) | Lanelet2 is the only exporter shipped during the production-pilot phases (Corniche / West Bay / 300 km). The remaining exporters land here in priority order: NDS first (automotive partners), OpenDRIVE second (CARLA / esmini consumers), CityGML third (infra-audit consumers). Each exporter is a deterministic projection from the schema superset locked in Phase 3. | ⬜ | [export](src/export/README.md) |
| **7** | HD map change detection + incremental updates | Either construct a new HD map tile or update an existing one by emitting only the deltas (NEW / MODIFIED / UNCHANGED / REMOVED). When no existing map is supplied, every prediction is `NEW` and output is a full tile. | ⬜ | [change_detection](src/change_detection/README.md) · [export](src/export/README.md) · [pipeline](src/pipeline/README.md) |

## Reference papers

- Tang et al. (2022). *THMA: Tencent HD Map AI System for Creating HD Map Annotations.* arXiv:2212.11123.
- Plachetka et al. (2022). *3DHD CityScenes: High-Definition Maps in High-Density Point Clouds.*
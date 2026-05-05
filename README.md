# HD Map Pipeline

End-to-end HD map generation pipeline modeled after Tencent's THMA system, with a 2.5D BEV branch (SegFormer-style) for ground elements and a 3D point-cloud branch (3DHDNet-inspired) for aerial elements. Outputs are routed through confidence scoring, with high-confidence elements exported as Lanelet2 / NDS HD maps and low-confidence elements queued for human review. Reviewed labels feed back into both the current export and the training database.

## Architecture

```mermaid
graph LR
    RawData[Raw 3DHD CityScenes LiDAR & Trajectory] --> PreProc{Pre-processing}

    PreProc --> VoxelGen[3D Voxelization<br/>40cm Cubic Voxels]
    PreProc --> BEVGen[2.5D BEV Generation: 3-Channel Image<br/>Intensity + Max Elev + Min Elev]

    subgraph "2.5D Ground Branch (SegFormer)"
        BEVGen --> SSL[Self-Supervised Pre-training<br/>Masked Autoencoder - MAE]
        SSL --> |Learn Road Geometry| SegBackbone[SegFormer Transformer Encoder]

        SegBackbone --> WeaklySupervised[Weakly Supervised Fine-Tuning<br/>Using Noisy 3DHD Map Data]

        WeaklySupervised --> Head25_1[Head 1: Lane Marking Types]
        WeaklySupervised --> Head25_2[Head 2: Marking Attributes/Color]
        WeaklySupervised --> Head25_3[Head 3: Stop Lines & Zebra Crossings]
    end

    subgraph "3D Aerial Branch (3DHDNet)"
        VoxelGen --> KD[Knowledge Distillation Training<br/>Teacher Model Refines Noisy GT]
        KD --> |Supervise Student| 3DBackbone[3DHDNet 3D Convolutions<br/>Preserves Vertical Dimension]

        3DBackbone --> Head3D_1[Head 4: Traffic Sign Detection]
        3DBackbone --> Head3D_2[Head 5: Pole-like Objects]
        3DBackbone --> Head3D_3[Head 6: Construction Obstacles]
    end

    subgraph "Modular Fine-Tuning & QA"
        Head25_1 & Head25_2 & Head25_3 --> GroundOut[Ground Annotations]
        Head3D_1 & Head3D_2 & Head3D_3 --> AerialOut[Aerial Annotations]

        GroundOut & AerialOut --> ConfCheck{Confidence Scoring}
        ConfCheck -- High Conf --> ProdLine[Production HD Map]
        ConfCheck -- Low Conf --> Expert[Human Expert Review]
        Expert --> FeedbackLoop[Targeted Fine-Tuning<br/>per Modular Head]
    end

    ProdLine --> FinalOutput[Final Compilation<br/>NDS / Lanelet2 / OpenDRIVE]

    style PreProc fill:#f9f,stroke:#333,stroke-width:2px
    style ConfCheck fill:#f9f,stroke:#333,stroke-width:2px
    style FeedbackLoop fill:#bbf,stroke:#333,stroke-width:2px
    style SSL fill:#dfd,stroke:#333,stroke-width:2px
    style KD fill:#dfd,stroke:#333,stroke-width:2px
    style WeaklySupervised fill:#dfd,stroke:#333,stroke-width:2px
```

## Two operating modes

| Mode | Input | Output | Purpose |
|---|---|---|---|
| Training/dev | 3DHD CityScenes (PC binaries + GT HD map + trajectories + optional BEVs) | Trained branch checkpoints | Develop and validate models |
| Production | Captured PC `.bin` tiles + BEV PNGs (no GT) | Generated HD map (Lanelet2 / NDS) | Real-world map generation |

The data layer abstracts both modes behind a single `Sample` schema — branches and downstream stages are agnostic to the source.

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
python scripts/train_2_5d.py --config configs/training/train_2_5d.yaml
python scripts/train_3d.py   --config configs/training/train_3d.yaml

# 5. Run inference and emit Lanelet2 + NDS
python scripts/run_inference.py --dataset three_dhd  --split test --out outputs/run_001
python scripts/run_inference.py --dataset production --data-root /path/to/prod --out outputs/run_002

# 6. Re-ingest reviewed low-confidence elements
python scripts/ingest_review.py --reviewed outputs/run_001/review/reviewed.jsonl
```

## Section deep-dives

The root README is intentionally brief. Each subsystem has its own README with the deep specifics:

| Section | Path | Covers |
|---|---|---|
| Core | [src/core/README.md](src/core/README.md) | `MapElement` schema, `UnifiedDescriptor`, registries, type catalog |
| Loaders | [src/loaders/README.md](src/loaders/README.md) | On-disk binary/JSON readers + CRS conversion; how to add a new file format |
| Data | [src/data/README.md](src/data/README.md) | `Sample` schema; 3DHD vs production dataset; **plug in your own data** |
| Branches | [src/branches/README.md](src/branches/README.md) | Branch / Head ABCs; **how to add a new head** |
| 2.5D branch | [src/branches/2_5d/README.md](src/branches/2_5d/README.md) | SegFormer + MAE + weakly-supervised + per-head decoders |
| 3D branch | [src/branches/3d/README.md](src/branches/3d/README.md) | Voxel encoder + 3D U-Net + knowledge distillation |
| Training | [src/training/README.md](src/training/README.md) | Trainers, schedules, checkpoint conventions |
| Fusion | [src/fusion/README.md](src/fusion/README.md) | Cross-branch element merging + dedup |
| Confidence | [src/confidence/README.md](src/confidence/README.md) | Scoring + routing thresholds |
| Review | [src/review/README.md](src/review/README.md) | Human-review loop + training-DB feedback |
| Export | [src/export/README.md](src/export/README.md) | Lanelet2 / NDS mappings; **how to add a new exporter** |
| Pipeline | [src/pipeline/README.md](src/pipeline/README.md) | Runner stages + extension points |
| Scripts | [scripts/README.md](scripts/README.md) | Every CLI script with example invocations |

## Status

Foundation only — data ingestion, pipeline orchestration, fusion / confidence / review / export skeletons, training/inference script entry points, and `.claude/` agentic-dev folder are all wired. The branch model code is intentionally left as `NotImplementedError`; see the per-branch READMEs for the implementation plan.

## Reference papers

- Tang et al. (2022). *THMA: Tencent HD Map AI System for Creating HD Map Annotations.* arXiv:2212.11123.
- Plachetka et al. (2022). *3DHD CityScenes: High-Definition Maps in High-Density Point Clouds.*

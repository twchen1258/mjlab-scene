# Custom Scene Tracking Guide

This guide explains the custom changes added for scene-aware G1 motion tracking,
and how to run/play/train with your own scene mesh assets.

## What Was Added

### 1) New scene-enabled task configs

- `src/mjlab/tasks/tracking/config/g1_scene/__init__.py`
  - Registers two new task IDs:
    - `Mjlab-Tracking-Flat-Unitree-G1-Scene`
    - `Mjlab-Tracking-Flat-Unitree-G1-Scene-No-State-Estimation`

- `src/mjlab/tasks/tracking/config/g1_scene/env_cfgs.py`
  - Wraps the existing G1 flat tracking config.
  - Injects a custom `scene` entity.
  - Disables default flat terrain (`cfg.scene.terrain = None`).
  - Increases contact buffers for mesh collisions:
    - `cfg.sim.nconmax = 400`
    - `cfg.sim.njmax = 4000`

### 2) New scene mesh entity with split visual/collision support

- `src/mjlab/tasks/tracking/scene_mesh_entity_cfg.py`
  - Adds `SceneMeshEntityCfg`, which supports:
    - One mesh for visual (`visual_obj`)
    - Separate mesh(es) for collision (`collision_obj` or `collision_parts_glob`)
  - In split mode:
    - visual geom is non-collidable (`contype=0`, `conaffinity=0`)
    - collision geoms are collidable (`contype`, `conaffinity` from config)

### 3) Mesh preprocessing script

- `scripts/tools/build_collision_meshes.py`
  - Builds:
    - decimated collision mesh (`scene_collision_dec.obj`)
    - VHACD convex decomposition (`scene_collision_vhacd.obj`)
    - per-part convex OBJ files (`scene_collision_parts/*.obj`)
  - Includes face reindexing logic so split parts are valid OBJ files for MuJoCo.

## Collision Asset Auto-Selection Logic

In `g1_scene/env_cfgs.py`, collision source is chosen automatically:

1. If `scene/scene_collision_parts/*.obj` exists -> use convex parts (best)
2. Else if `scene/scene_collision_dec.obj` exists -> use decimated single mesh
3. Else -> use raw `scene/scene.obj` (least stable)

This lets you keep one task ID and swap collision quality by asset availability.

## Scene File Layout

Expected paths under repo root:

- `scene/scene.obj` (raw visual mesh)
- Optional:
  - `scene/scene_collision_dec.obj`
  - `scene/scene_collision_vhacd.obj`
  - `scene/scene_collision_parts/*.obj`

## How To Build Collision Meshes

Use `uv run` (project standard):

```bash
uv run --with pymeshlab --with pybullet \
  python scripts/tools/build_collision_meshes.py \
  --input-obj scene/scene.obj \
  --target-faces 5000 \
  --vhacd-resolution 500000 \
  --vhacd-concavity 0.001 \
  --vhacd-max-verts 64
```

Tuning tips:

- More detailed convex fit:
  - lower `--vhacd-concavity` (e.g. `0.0025 -> 0.001 -> 0.0005`)
  - increase `--vhacd-resolution` (e.g. `200000 -> 500000 -> 1000000`)
- More aggressive decimation:
  - lower `--target-faces`

## How To Run (Reference Motion Playback)

```bash
uv run play Mjlab-Tracking-Flat-Unitree-G1-Scene \
  --agent zero \
  --registry-name <your-wandb-motion-artifact> \
  --viewer viser \
  --no-terminations True
```

Notes:

- Play mode forces deterministic reference start behavior (no RSI randomization in
  base G1 play config).
- Scene pose is controlled by:
  - `body_pos=(...)`
  - `body_quat=(w, x, y, z)`
  in `src/mjlab/tasks/tracking/config/g1_scene/env_cfgs.py`.

## How To Train

```bash
uv run train Mjlab-Tracking-Flat-Unitree-G1-Scene \
  --registry-name <your-wandb-motion-artifact> \
  --env.scene.num-envs 1024
```

Headless training is typically preferred for speed on servers/workstations.

## Important Behavior Notes

- The scene mesh does not auto-correct robot spawn height above local mesh surface.
  If needed, add positive z margin in motion reset (`pose_range["z"]`) for training.
- Raw reconstructed meshes are often non-watertight/non-convex; collision artifacts
  are common. Prefer convex parts for stable contact.
- Friction defaults are provided in `SceneMeshEntityCfg` and can be tuned if feet
  slip too much or stick too much.

## Quick File Map (Custom)

- `src/mjlab/tasks/tracking/config/g1_scene/__init__.py`
- `src/mjlab/tasks/tracking/config/g1_scene/env_cfgs.py`
- `src/mjlab/tasks/tracking/scene_mesh_entity_cfg.py`
- `scripts/tools/build_collision_meshes.py`

## Recommended Next Cleanup

- Add large generated mesh assets to Git LFS or regenerate locally from script.
- Ignore Windows metadata files (`*:Zone.Identifier`) in `.gitignore`.
- Keep `scene/scene.obj` + script in git; treat generated collision meshes as build
  artifacts when possible.

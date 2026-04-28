# Modal Training Guide (G1 Scene Tracking)

This guide covers the full flow:

1. Train on Modal with 2x H100
2. Monitor/check logs
3. Download checkpoints
4. Play a trained policy locally

All commands assume you are in the repo root:

```bash
cd /home/twchen1258/mjlab
```

## 0) One-time setup

Install Modal CLI and authenticate:

```bash
uv tool install modal
modal setup
```

Ensure W&B auth exists locally (used by the Modal image builder):

```bash
ls ~/.netrc
```

Your `scripts/cloud/modal_run.py` copies `~/.netrc` to `/root/.netrc` in the
container if present.

## 1) Launch training on Modal

Current script defaults are already tuned for 2x H100:

- GPU: `modal.gpu.H100(count=2)`
- CPU: `24`
- Memory: `128 GB`

Start training (recommended equivalent budget to 30k single-GPU iterations):

```bash
modal run scripts/cloud/modal_run.py \
  --task Mjlab-Tracking-Flat-Unitree-G1-Scene \
  --registry-name <your-entity>/<project>/<motion-artifact> \
  --num-envs 1024 \
  --max-iterations 15000 \
  --gpu-ids all
```

Notes:

- `--gpu-ids all` uses all GPUs Modal allocates.
- For tracking tasks, `--registry-name` is required unless you pass a local
  motion file override through extra args.

## 2) Optional: pass extra train flags

Use `--extra-args` to forward flags to `uv run train ...`:

```bash
modal run scripts/cloud/modal_run.py \
  --task Mjlab-Tracking-Flat-Unitree-G1-Scene \
  --registry-name <artifact> \
  --num-envs 1024 \
  --max-iterations 15000 \
  --gpu-ids all \
  --extra-args "--agent.save-interval 250 --video False"
```

## 3) Where checkpoints are saved

Inside the container, training writes:

```text
/root/project/logs/rsl_rl/{experiment_name}/{timestamp}/model_{iteration}.pt
```

That `logs` path is backed by Modal volume `mjlab-logs`, so in volume paths:

```text
rsl_rl/{experiment_name}/{timestamp}/model_{iteration}.pt
```

For this task, `experiment_name` is typically `g1_tracking`.

## 4) List and download checkpoints from Modal volume

List top-level volume contents:

```bash
modal volume ls mjlab-logs /
```

List runs for this experiment:

```bash
modal volume ls mjlab-logs rsl_rl/g1_tracking
```

List files in one run directory:

```bash
modal volume ls mjlab-logs rsl_rl/g1_tracking/<timestamp>
```

Download one checkpoint:

```bash
modal volume get \
  mjlab-logs \
  rsl_rl/g1_tracking/<timestamp>/model_15000.pt \
  ./model_15000.pt
```

Download full run folder:

```bash
modal volume get \
  mjlab-logs \
  rsl_rl/g1_tracking/<timestamp> \
  ./g1_tracking_run
```

## 5) Play locally with the downloaded checkpoint

Use your downloaded checkpoint and the same motion artifact:

```bash
uv run play Mjlab-Tracking-Flat-Unitree-G1-Scene \
  --agent trained \
  --checkpoint-file ./model_15000.pt \
  --motion-file <local_motion.npz> \
  --viewer viser \
  --num-envs 1
```

If you do not have a local motion file, play can also resolve motion from W&B
run metadata:

```bash
uv run play Mjlab-Tracking-Flat-Unitree-G1-Scene \
  --agent trained \
  --wandb-run-path <entity>/<project>/<run_id> \
  --checkpoint-file ./model_15000.pt \
  --viewer viser \
  --num-envs 1
```

## 6) Quick validation commands

Check available tasks:

```bash
uv run list_envs | rg G1-Scene
```

Check train/play help:

```bash
uv run train Mjlab-Tracking-Flat-Unitree-G1-Scene --help
uv run play Mjlab-Tracking-Flat-Unitree-G1-Scene --help
```

## 7) Common issues

- Missing motion artifact:
  - Ensure `--registry-name` is correct and your W&B credentials are valid.
- Scene mesh missing on cloud:
  - `modal_run.py` explicitly copies `scene/` into the image.
- Wrong number of GPUs used:
  - Confirm `@app.function(gpu=modal.gpu.H100(count=2))` and pass
    `--gpu-ids all`.
- Can not find checkpoint:
  - Check the actual experiment/timestamp path with `modal volume ls` before
    calling `modal volume get`.

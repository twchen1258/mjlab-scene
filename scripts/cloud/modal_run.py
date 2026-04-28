"""Launch mjlab training jobs on Modal.

Example:
  modal run scripts/cloud/modal_run.py \
    --task Mjlab-Tracking-Flat-Unitree-G1-Scene \
    --registry-name your-org/motions/motion-name \
    --num-envs 1024 \
    --max-iterations 30000
"""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path

import modal

APP_NAME = "mjlab-train"
PROJECT_DIR = "/root/project"
LOG_DIR = f"{PROJECT_DIR}/logs"
NETRC_PATH = Path("~/.netrc").expanduser()
if modal.is_local():
  LOCAL_PROJECT_ROOT = Path(__file__).resolve().parents[2]
else:
  # Remote imports execute from /root/modal_run.py.
  LOCAL_PROJECT_ROOT = Path("/root/project")
SCENE_DIR = LOCAL_PROJECT_ROOT / "scene"

# Use string form for broad Modal CLI compatibility.
DEFAULT_GPU = "H100:2"
DEFAULT_CPU = 24.0
DEFAULT_MEMORY_MB = 131072

# Persist training logs/checkpoints under logs/rsl_rl.
logs_volume = modal.Volume.from_name("mjlab-logs", create_if_missing=True)


def _load_gitignore_patterns() -> list[str]:
  """Translate .gitignore entries into Modal ignore globs.

  We intentionally keep scene patterns out so scene assets can be copied to the
  container for mesh-based tracking environments.
  """
  if not modal.is_local():
    return []

  gitignore_path = LOCAL_PROJECT_ROOT / ".gitignore"
  if not gitignore_path.is_file():
    return []

  keep_scene_names = {
    "scene/scene_collision_parts/",
    "scene/scene_collision_vhacd.obj",
    "scene/scene_collision_dec.obj",
    "scene/vhacd_log.txt",
    "scene/scene.obj",
  }
  patterns: list[str] = []
  for line in gitignore_path.read_text(encoding="utf-8").splitlines():
    entry = line.strip()
    if not entry or entry.startswith("#") or entry.startswith("!"):
      continue
    if entry in keep_scene_names:
      continue
    entry = entry.lstrip("/")
    if entry.endswith("/"):
      entry = entry.rstrip("/")
      patterns.append(f"**/{entry}/**")
    else:
      patterns.append(f"**/{entry}")
  return patterns


image = modal.Image.debian_slim(python_version="3.12").apt_install(
  "git", "libegl1", "libgl1", "libglib2.0-0"
)
if modal.is_local():
  image = image.add_local_dir(
    local_path=str(LOCAL_PROJECT_ROOT),
    remote_path=PROJECT_DIR,
    ignore=_load_gitignore_patterns(),
    copy=True,
  )
image = image.run_commands(
  " && ".join(
    [
      f"cd {PROJECT_DIR}",
      "uv sync --python 3.12 --no-dev --prerelease allow",
      "uv pip install --python 3.12 mujoco==3.7.0",
    ]
  )
)

# scene/ is gitignored in this repo; explicitly include it for scene training.
if SCENE_DIR.exists():
  image = image.add_local_dir(
    local_path=str(SCENE_DIR),
    remote_path=f"{PROJECT_DIR}/scene",
    copy=True,
  )

if NETRC_PATH.is_file():
  image = image.add_local_file(
    local_path=str(NETRC_PATH),
    remote_path="/root/.netrc",
    copy=True,
  )


app = modal.App(APP_NAME)


@app.function(
  image=image,
  gpu=DEFAULT_GPU,
  cpu=DEFAULT_CPU,
  memory=DEFAULT_MEMORY_MB,
  timeout=60 * 60 * 24,
  volumes={LOG_DIR: logs_volume},
  env={
    "MUJOCO_GL": "egl",
    "PYTHONUNBUFFERED": "1",
    "UV_PYTHON": "3.12",
  },
)
def train_remote(
  task: str,
  registry_name: str,
  num_envs: int = 1024,
  max_iterations: int = 30000,
  gpu_ids: str = "all",
  extra_args: str = "",
) -> None:
  """Run one mjlab training job remotely on Modal."""
  logs_volume.reload()
  command = [
    "uv",
    "run",
    "--no-sync",
    "--python",
    "3.12",
    "train",
    task,
    "--registry-name",
    registry_name,
    "--env.scene.num-envs",
    str(num_envs),
    "--agent.max-iterations",
    str(max_iterations),
    "--gpu-ids",
    gpu_ids,
  ]
  if extra_args.strip():
    command.extend(shlex.split(extra_args))

  subprocess.run(command, cwd=PROJECT_DIR, check=True)
  logs_volume.commit()


@app.local_entrypoint()
def main(
  task: str = "Mjlab-Tracking-Flat-Unitree-G1-Scene",
  registry_name: str = "",
  num_envs: int = 1024,
  max_iterations: int = 30000,
  gpu_ids: str = "all",
  extra_args: str = "",
) -> None:
  """CLI entrypoint for `modal run scripts/cloud/modal_run.py ...`."""
  if not registry_name:
    raise ValueError("Pass --registry-name <wandb-artifact> for tracking tasks.")

  train_remote.remote(
    task=task,
    registry_name=registry_name,
    num_envs=num_envs,
    max_iterations=max_iterations,
    gpu_ids=gpu_ids,
    extra_args=extra_args,
  )

"""Unitree G1 tracking environment configuration with scene mesh."""

from pathlib import Path

from mjlab.envs import ManagerBasedRlEnvCfg
from mjlab.tasks.tracking.config.g1.env_cfgs import unitree_g1_flat_tracking_env_cfg
from mjlab.tasks.tracking.scene_mesh_entity_cfg import SceneMeshEntityCfg


def unitree_g1_flat_tracking_scene_env_cfg(
  has_state_estimation: bool = True,
  play: bool = False,
) -> ManagerBasedRlEnvCfg:
  """Create Unitree G1 flat tracking config with scene mesh.

  Collision mode selection:
  1) Prefer convex decomposition parts in ``scene/scene_collision_parts/*.obj``.
  2) Else fall back to decimated single collision mesh ``scene/scene_collision_dec.obj``.
  3) Else use raw ``scene/scene.obj`` as collision (least stable).
  """
  cfg = unitree_g1_flat_tracking_env_cfg(
    has_state_estimation=has_state_estimation, play=play
  )

  collision_dec = Path("scene/scene_collision_dec.obj")
  collision_parts_glob = "scene/scene_collision_parts/*.obj"
  has_parts = len(list(Path(".").glob(collision_parts_glob))) > 0
  # has_parts = False
  # has_decimated = collision_dec.exists()
  has_decimated = False

  collision_obj: str | None = None
  collision_parts: str | None = None
  if has_parts:
    collision_parts = collision_parts_glob
  elif has_decimated:
    print("Using decimated collision mesh")
    collision_obj = str(collision_dec)
  else:
    # Raw collision fallback for quick experiments.
    collision_obj = "scene/scene.obj"

  cfg.scene.entities["scene"] = SceneMeshEntityCfg(
    visual_obj="scene/scene_collision_vhacd.obj",
    collision_obj=collision_obj,
    collision_parts_glob=collision_parts,
    body_name="scene",
    body_pos=(0, 0, -0.08),
    body_quat=(0.707, 0.707, 0, 0),
    rgba=(0.75, 0.75, 0.75, 1.0),
    visual_geom_group=3,
    collision_geom_group=4,
    # Collision settings for collision geoms.
    contype=1,
    conaffinity=1,
  )

  # Disable default flat terrain because scene mesh already has ground.
  cfg.scene.terrain = None

  # Increase contact/jacobian buffers for dense mesh collisions.
  cfg.sim.nconmax = 400
  cfg.sim.njmax = 4000

  return cfg

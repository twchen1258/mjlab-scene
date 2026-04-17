from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import mujoco

from mjlab.entity import Entity, EntityCfg
from mjlab.utils.os import update_assets


@dataclass
class SceneMeshEntityCfg(EntityCfg):
  """Static scene mesh entity with optional split visual/collision assets.

  Backward compatibility:
  - If only ``scene_obj`` is provided, behavior matches the old path: one mesh geom
    is created with the specified contact flags.
  - If ``visual_obj`` and collision inputs are provided, visual and collision meshes
    are split. Visual geom is always non-collidable; collision geoms are collidable.
  """

  # Legacy single-mesh input (still supported).
  scene_obj: str = "scene/scene.obj"
  # Preferred split inputs.
  visual_obj: str | None = None
  collision_obj: str | None = None
  collision_parts_glob: str | None = None

  body_name: str = "scene"
  visual_mesh_name: str = "scene_visual_mesh"
  visual_geom_name: str = "scene_visual_geom"
  collision_mesh_name: str = "scene_collision_mesh"
  collision_geom_name: str = "scene_collision_geom"

  body_pos: tuple[float, float, float] = (0.0, 0.0, 0.0)
  body_quat: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0)

  rgba: tuple[float, float, float, float] = (0.7, 0.7, 0.7, 1.0)
  visual_geom_group: int = 3
  collision_geom_group: int = 4

  # Collision settings (for single-mesh mode, or split collision geoms).
  contype: int = 0
  conaffinity: int = 0
  friction: tuple[float, float, float] = (1.0, 0.005, 0.0001)

  def _resolve_visual_path(self) -> Path:
    visual_path = self.visual_obj or self.scene_obj
    path = Path(visual_path).expanduser().resolve()
    if not path.exists():
      raise FileNotFoundError(f"Visual OBJ not found: {path}")
    return path

  def _resolve_collision_paths(self) -> list[Path]:
    paths: list[Path] = []
    if self.collision_parts_glob:
      parts = sorted(Path(".").glob(self.collision_parts_glob))
      paths.extend([p.expanduser().resolve() for p in parts if p.is_file()])
    if self.collision_obj:
      p = Path(self.collision_obj).expanduser().resolve()
      if not p.exists():
        raise FileNotFoundError(f"Collision OBJ not found: {p}")
      paths.append(p)
    return paths

  def _populate_assets(self, assets: dict[str, bytes], paths: Iterable[Path]) -> None:
    """Add mesh-sidecar files into spec assets."""
    for path in paths:
      update_assets(
        assets=assets,
        path=path.parent,
        meshdir="assets",
        glob="*",
        recursive=False,
      )

  def build(self) -> Entity:
    visual_path = self._resolve_visual_path()
    collision_paths = self._resolve_collision_paths()
    use_split = len(collision_paths) > 0

    def _spec_fn() -> mujoco.MjSpec:
      spec = mujoco.MjSpec()
      spec.meshdir = "assets"
      assets: dict[str, bytes] = {}
      self._populate_assets(assets, [visual_path, *collision_paths])
      spec.assets = assets

      body = spec.worldbody.add_body(
        name=self.body_name,
        pos=self.body_pos,
        quat=self.body_quat,
      )

      # Visual geom (always non-collidable in split mode).
      spec.add_mesh(name=self.visual_mesh_name, file=visual_path.name)
      body.add_geom(
        name=self.visual_geom_name,
        type=mujoco.mjtGeom.mjGEOM_MESH,
        meshname=self.visual_mesh_name,
        rgba=self.rgba,
        group=self.visual_geom_group,
        contype=0 if use_split else self.contype,
        conaffinity=0 if use_split else self.conaffinity,
        friction=self.friction,
      )

      # Optional collision geoms (single mesh or convex parts).
      if use_split:
        for i, path in enumerate(collision_paths):
          mesh_name = f"{self.collision_mesh_name}_{i}"
          geom_name = f"{self.collision_geom_name}_{i}"
          spec.add_mesh(name=mesh_name, file=path.name)
          body.add_geom(
            name=geom_name,
            type=mujoco.mjtGeom.mjGEOM_MESH,
            meshname=mesh_name,
            rgba=(0.7, 0.2, 0.2, 0.2),  # mostly hidden by geom group defaults
            group=self.collision_geom_group,
            contype=self.contype,
            conaffinity=self.conaffinity,
            friction=self.friction,
          )
      return spec

    return Entity(EntityCfg(spec_fn=_spec_fn))

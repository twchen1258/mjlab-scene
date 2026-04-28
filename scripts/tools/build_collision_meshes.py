"""Build collision meshes from a visual scene mesh.

This utility can produce:
1) A decimated single collision mesh (Option B quick pass)
2) VHACD convex decomposition parts (Option A robust collision path)

Example:
  uv run python scripts/tools/build_collision_meshes.py \
    --input-obj scene/scene.obj \
    --decimated-obj scene/scene_collision_dec.obj \
    --vhacd-obj scene/scene_collision_vhacd.obj \
    --vhacd-parts-dir scene/scene_collision_parts
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def _build_decimated_mesh(input_obj: Path, output_obj: Path, target_faces: int) -> None:
  try:
    import pymeshlab  # type: ignore
  except ImportError as exc:
    raise RuntimeError(
      "pymeshlab is required for decimation. Install with:\n"
      "  uv run pip install pymeshlab"
    ) from exc

  ms = pymeshlab.MeshSet()
  ms.load_new_mesh(str(input_obj))
  ms.meshing_remove_unreferenced_vertices()
  ms.meshing_merge_close_vertices(threshold=pymeshlab.PureValue(1e-7))
  ms.meshing_decimation_quadric_edge_collapse(
    targetfacenum=target_faces,
    preservenormal=True,
  )
  output_obj.parent.mkdir(parents=True, exist_ok=True)
  ms.save_current_mesh(str(output_obj))


def _run_vhacd(
  input_obj: Path,
  output_obj: Path,
  log_file: Path,
  resolution: int,
  max_vertices_per_ch: int,
  concavity: float,
  plane_downsampling: int = 1,
  convexhull_downsampling: int = 1,
  min_volume_per_ch: float = 0.00001,
) -> None:
  try:
    import pybullet as p  # type: ignore
  except ImportError as exc:
    raise RuntimeError(
      "pybullet is required for VHACD. Install with:\n  uv run pip install pybullet"
    ) from exc

  output_obj.parent.mkdir(parents=True, exist_ok=True)
  log_file.parent.mkdir(parents=True, exist_ok=True)

  cid = p.connect(p.DIRECT)
  try:
    p.vhacd(
      str(input_obj),
      str(output_obj),
      str(log_file),
      resolution=resolution,
      maxNumVerticesPerCH=max_vertices_per_ch,
      concavity=concavity,
      planeDownsampling=plane_downsampling,
      convexhullDownsampling=convexhull_downsampling,
      alpha=0.05,
      beta=0.05,
      pca=0,
      mode=0,
      minVolumePerCH=min_volume_per_ch,
    )
  finally:
    p.disconnect(cid)


def _split_vhacd_output_to_parts(vhacd_obj: Path, parts_dir: Path) -> int:
  """Split VHACD OBJ into valid per-part OBJ files with face reindexing."""
  lines = vhacd_obj.read_text().splitlines()

  global_vertices: list[str] = []
  for line in lines:
    if line.startswith("v "):
      global_vertices.append(line)

  groups: list[tuple[str, list[list[int]]]] = []
  current_name = "part_0000"
  current_faces: list[list[int]] = []
  part_idx = 0

  def _flush() -> None:
    nonlocal part_idx, current_faces, current_name
    if current_faces:
      groups.append((current_name, current_faces))
      part_idx += 1
      current_name = f"part_{part_idx:04d}"
      current_faces = []

  for line in lines:
    if line.startswith("o "):
      _flush()
      name = line[2:].strip()
      if name:
        current_name = name.replace(" ", "_")
      continue

    if line.startswith("f "):
      face: list[int] = []
      for token in line.split()[1:]:
        base = token.split("/")[0]
        if not base:
          continue
        vid = int(base)
        # OBJ negative indices are relative to the end of vertex list.
        if vid < 0:
          vid = len(global_vertices) + vid + 1
        face.append(vid)
      if len(face) >= 3:
        # Triangulate polygons as fan.
        for k in range(1, len(face) - 1):
          current_faces.append([face[0], face[k], face[k + 1]])

  _flush()

  if parts_dir.exists():
    shutil.rmtree(parts_dir)
  parts_dir.mkdir(parents=True, exist_ok=True)

  for i, (name, faces) in enumerate(groups):
    used_global = sorted({vid for tri in faces for vid in tri})
    global_to_local = {g: j + 1 for j, g in enumerate(used_global)}

    out_lines: list[str] = []
    for g in used_global:
      # OBJ indices are 1-based.
      out_lines.append(global_vertices[g - 1])

    for tri in faces:
      a = global_to_local[tri[0]]
      b = global_to_local[tri[1]]
      c = global_to_local[tri[2]]
      out_lines.append(f"f {a} {b} {c}")

    out = parts_dir / f"{i:04d}_{name}.obj"
    out.write_text("\n".join(out_lines) + "\n")
  return len(groups)


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument(
    "--input-obj",
    type=Path,
    default=Path("scene/scene.obj"),
    help="Input visual mesh OBJ",
  )
  parser.add_argument(
    "--decimated-obj",
    type=Path,
    default=Path("scene/scene_collision_dec.obj"),
    help="Output decimated collision OBJ",
  )
  parser.add_argument(
    "--target-faces",
    type=int,
    default=80,
    help="Target faces for decimated output",
  )
  parser.add_argument(
    "--vhacd-obj",
    type=Path,
    default=Path("scene/scene_collision_vhacd.obj"),
    help="Output VHACD OBJ (combined parts)",
  )
  parser.add_argument(
    "--vhacd-log",
    type=Path,
    default=Path("scene/vhacd_log.txt"),
    help="VHACD log file path",
  )
  parser.add_argument(
    "--vhacd-parts-dir",
    type=Path,
    default=Path("scene/scene_collision_parts"),
    help="Directory for split VHACD part OBJ files",
  )
  parser.add_argument(
    "--vhacd-resolution",
    type=int,
    default=500_000,
    help="VHACD voxel resolution",
  )
  parser.add_argument(
    "--vhacd-max-verts",
    type=int,
    default=64,
    help="VHACD max vertices per convex hull",
  )
  parser.add_argument(
    "--vhacd-concavity",
    type=float,
    default=0.0001,
    help="VHACD concavity threshold",
  )
  parser.add_argument(
    "--vhacd-plane-downsampling",
    type=int,
    default=2,
    help="VHACD plane downsampling (1=most accurate, 4=faster)",
  )
  parser.add_argument(
    "--vhacd-ch-downsampling",
    type=int,
    default=2,
    help="VHACD convex hull downsampling (1=most accurate, 4=faster)",
  )
  parser.add_argument(
    "--vhacd-min-volume",
    type=float,
    default=0.00001,
    help="VHACD min volume per convex hull (smaller = more hulls for tiny features)",
  )
  parser.add_argument(
    "--skip-decimate",
    action="store_true",
    help="Skip decimated mesh generation",
  )
  parser.add_argument(
    "--skip-vhacd",
    action="store_true",
    help="Skip VHACD generation",
  )

  args = parser.parse_args()
  if not args.input_obj.exists():
    raise FileNotFoundError(f"Input OBJ not found: {args.input_obj}")

  if not args.skip_decimate:
    print(
      f"[INFO] Decimating {args.input_obj} -> {args.decimated_obj} "
      f"(target_faces={args.target_faces})"
    )
    _build_decimated_mesh(args.input_obj, args.decimated_obj, args.target_faces)
    print("[INFO] Decimation done.")

  if not args.skip_vhacd:
    print(f"[INFO] Running VHACD on {args.input_obj} -> {args.vhacd_obj}")
    _run_vhacd(
      input_obj=args.input_obj,
      output_obj=args.vhacd_obj,
      log_file=args.vhacd_log,
      resolution=args.vhacd_resolution,
      max_vertices_per_ch=args.vhacd_max_verts,
      concavity=args.vhacd_concavity,
      plane_downsampling=args.vhacd_plane_downsampling,
      convexhull_downsampling=args.vhacd_ch_downsampling,
      min_volume_per_ch=args.vhacd_min_volume,
    )
    parts = _split_vhacd_output_to_parts(args.vhacd_obj, args.vhacd_parts_dir)
    print(f"[INFO] VHACD done. Split into {parts} parts at {args.vhacd_parts_dir}")


if __name__ == "__main__":
  main()

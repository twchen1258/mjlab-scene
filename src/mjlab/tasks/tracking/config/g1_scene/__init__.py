from mjlab.tasks.registry import register_mjlab_task
from mjlab.tasks.tracking.rl import MotionTrackingOnPolicyRunner

from ..g1.rl_cfg import unitree_g1_tracking_ppo_runner_cfg
from .env_cfgs import unitree_g1_flat_tracking_scene_env_cfg

register_mjlab_task(
  task_id="Mjlab-Tracking-Flat-Unitree-G1-Scene",
  env_cfg=unitree_g1_flat_tracking_scene_env_cfg(),
  play_env_cfg=unitree_g1_flat_tracking_scene_env_cfg(play=True),
  rl_cfg=unitree_g1_tracking_ppo_runner_cfg(),
  runner_cls=MotionTrackingOnPolicyRunner,
)

register_mjlab_task(
  task_id="Mjlab-Tracking-Flat-Unitree-G1-Scene-No-State-Estimation",
  env_cfg=unitree_g1_flat_tracking_scene_env_cfg(has_state_estimation=False),
  play_env_cfg=unitree_g1_flat_tracking_scene_env_cfg(
    has_state_estimation=False, play=True
  ),
  rl_cfg=unitree_g1_tracking_ppo_runner_cfg(),
  runner_cls=MotionTrackingOnPolicyRunner,
)

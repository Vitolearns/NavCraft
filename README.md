<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img alt="NavCraft" src="docs/images/logo-light.svg" width="320">
  </picture>
</p>

<h3 align="center">
Six-package ROS 2 Jazzy autonomy stack and fail-closed safety gate for warehouse AMRs
</h3>

<p align="center">
  <a href="#architecture">Architecture</a> |
  <a href="#validation">Validation</a> |
  <a href="#getting-started">Getting Started</a> |
  <a href="docs/validation.md">Validation Report</a> |
  <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <img src="docs/images/warehouse_mission_replay.gif" alt="Gazebo Harmonic 6-stop warehouse mission and online dynamic obstacle replanning" width="100%">
</p>

<p align="center">
  <i>Recorded Gazebo Harmonic 6-stop warehouse mission with online dynamic obstacle injection and replanning (27.19 m travel, 0.675 m min obstacle clearance, 0.202 m max endpoint error).</i>
</p>

## About

NavCraft is a single-robot autonomous mobile robot (AMR) navigation stack for **ROS 2 Jazzy** and **Gazebo Harmonic**. It pairs Nav2 planning and multi-sensor fusion with a deterministic mission state machine and a unified fail-closed velocity safety gate across navigation, manual SLAM mapping, and standalone path-tracking modes.

What it includes:

- **Six-package acyclic architecture**: strictly layered dependency chain (`navcraft_interfaces` → `navcraft_platform` → `navcraft_control` → `navcraft_autonomy` → `navcraft_mission` → `navcraft_bringup`) sharing one Gazebo warehouse robot, one static map generated from collision geometry, and one launch entry point.
- **Unified fail-closed safety gate (`navcraft_control`)**: sole final `/cmd_vel` publisher in every mode; enforces a `steady_clock` staleness watchdog, unified `/emergency_stop` latch, and `fault_supervisor_node` monitoring to clamp chassis velocity to zero on pause, timeout, or fault.
- **Multi-sensor localization & obstacle fusion**: wheel/IMU planar EKF publishes `/odom`, AMCL localizes against the static warehouse map, and both Nav2 costmaps fuse 2D lidar with forward RGB-D depth-derived scans to mark and clear low obstacles below the lidar plane.
- **Mission execution, SLAM & path tracking**: sequential waypoint Action runner (`pause` / `resume` / `cancel`), SLAM Toolbox or Cartographer keyboard mapping, and standalone Pure Pursuit / Stanley controllers with CSV/JSON tracking error telemetry.

## Architecture

<p align="center">
  <img src="docs/images/architecture-overview.en.svg" alt="NavCraft 6-package architecture and unified safety gate" width="100%">
</p>

The build generates the static occupancy map directly from the warehouse SDF collision geometry. In `navigation` mode, Nav2 plans and tracks paths while `navcraft_mission` manages waypoint sequencing and execution state; all velocity outputs pass through `navcraft_control/cmd_vel_safety_gate_node` before reaching the chassis. See [docs/architecture.md](docs/architecture.md) for package responsibilities, control chains, sensors, and TF layout.

## Validation

Verified on **Ubuntu 24.04**, **ROS 2 Jazzy**, and **Gazebo Harmonic** in isolated ROS domains. See [docs/validation.md](docs/validation.md) for the complete regression history and reproduction commands.

<p align="center">
  <img src="docs/images/benchmark_overview.png" alt="NavCraft 6-stop accuracy and multi-mode regression summary" width="100%">
</p>

| Suite | Checks | Key Recorded Result | Entry Point |
|---|---:|---|---|
| Workspace build | 6 / 6 pkgs | Clean 6-package Jazzy build + static map generation | `bash scripts/build_ws.sh` |
| Unit & fault injection | 156 / 156 | 119 colcon tests + 37 Action & safety-gate fault checks, 0 skipped | `bash scripts/test.sh` |
| Gazebo RGB-D + Nav2 | 21 / 21 | 30 cm low-box mark/clear in global & local costmaps; pause/resume/cancel | `python3 scripts/test_simulation.py` |
| **Gazebo 6-stop warehouse** | **26 / 26** | **27.193 m travel, 0.202 m max world error, 0.675 m min obstacle clearance** | `python3 scripts/test_warehouse.py` |
| Multi-mode & lifecycle | 49 / 49 | Lifecycle (11), SLAM Toolbox (199×199 grid), Pure Pursuit/Stanley, `ros2_control`, UDP, mock chassis | `scripts/test_lifecycle.py`, `scripts/test_modes.py` |

Six-stop Gazebo warehouse endpoint accuracy (`artifacts/navcraft-warehouse/result.json`, acceptance threshold `0.350 m`):

| Stop | Target `(x, y)` | World Error | Map (AMCL) Error | Status |
|---|---|---:|---:|---|
| `receiving` (with dynamic obstacle) | `(-3.2, 0.4)` | 0.195 m | 0.190 m | PASS |
| `storage_b` | `(-2.0, 3.0)` | 0.154 m | 0.205 m | PASS |
| `storage_a` | `(1.5, 2.6)` | 0.184 m | 0.196 m | PASS |
| `packing` | `(3.2, -2.0)` | 0.182 m | 0.190 m | PASS |
| `dock_approach` | `(-3.2, -3.2)` | 0.202 m | 0.177 m | PASS |
| `home` | `(0.0, 0.0)` | 0.170 m | 0.185 m | PASS |

In the closed-loop Gazebo interruption test below, Nav2 continues publishing non-zero requests on `/nav2_cmd_vel`, while `navcraft_control` immediately clamps `/cmd_vel` to `0.00 m/s` on both mission pause and `/emergency_stop` latch activation.

<p align="center">
  <img src="docs/images/safety_gate_replay.gif" alt="Gazebo closed-loop interruption test showing navcraft_control safety gate clamping velocity to zero" width="100%">
</p>

<p align="center">
  <i>Closed-loop Gazebo interruption test: navcraft_control clamps /cmd_vel to 0.00 m/s during PAUSED and unified /emergency_stop states while Nav2 keeps requesting motion.</i>
</p>

## Getting Started

### Build

Requires **Ubuntu 24.04** (native or WSL2) with **ROS 2 Jazzy**, **Gazebo Harmonic**, `rosdep`, `colcon`, and C++ build tools:

```bash
git clone https://github.com/Vitolearns/NavCraft.git navcraft
cd navcraft
source /opt/ros/jazzy/setup.bash
# First rosdep use on this machine: run sudo rosdep init once.
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro jazzy
bash scripts/build_ws.sh
```

### Run a Mode

Start **one mode at a time** from the repository root (`Ctrl+C` and wait for processes to exit before switching). Default `ROS_DOMAIN_ID=73`.

| Mode | Purpose | Launch Command |
|---|---|---|
| `navigation` (default) | Autonomous navigation, dynamic obstacle avoidance, waypoint missions | `bash scripts/demo.sh up mode:=navigation gui:=true use_rviz:=true` |
| `slam` | Manual teleop mapping (`slam_toolbox` or `cartographer`) | `bash scripts/demo.sh up mode:=slam slam_mode:=slam_toolbox gui:=true` |
| `tracking` | Standalone path tracking (`pure_pursuit` or `stanley`) | `bash scripts/demo.sh up mode:=tracking controller:=pure_pursuit gui:=true` |

Submit and control a six-stop warehouse mission in a second terminal (`bash scripts/demo.sh run` for a shorter 2-stop run):

```bash
bash scripts/demo.sh warehouse
bash scripts/demo.sh status    # watch mission state (Ctrl+C to stop)
bash scripts/demo.sh pause     # / resume / cancel
bash scripts/demo.sh estop     # unified /emergency_stop (/ release)
```

For SLAM teleop (`W`/`S` linear, `A`/`D` angular, `X`/`Space` stop, `Q` exit) and saving the built map:

```bash
source /opt/ros/jazzy/setup.bash
source install-navcraft/local_setup.bash
export ROS_DOMAIN_ID=73
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 run navcraft_control keyboard_teleop_node --ros-args -p topic:=/teleop_cmd_vel
bash scripts/save_map.sh my_map artifacts/maps
```

Path-tracking mode follows [src/navcraft_mission/paths/demo_path.txt](src/navcraft_mission/paths/demo_path.txt) in `odom` without global planning or obstacle avoidance, exporting samples to `/tmp/navcraft_tracking.csv` and summary stats to `/tmp/navcraft_tracking.json`.

### Reproduce Checks & Visuals

```bash
python3 scripts/check_docs.py
bash scripts/test.sh
python3 scripts/test_warehouse.py
python3 scripts/render_demos.py
```

## Documentation

| Guide | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | 6-package boundaries, control chains, sensors, and TF tree |
| [docs/development.md](docs/development.md) | Warehouse demo, parameters, optional backends (`ros2_control` / UDP / mock), troubleshooting |
| [docs/validation.md](docs/validation.md) | Full test matrix, reproduction commands, and acceptance scope |
| [docs/licensing.md](docs/licensing.md) | License scope, commercial permission, and third-party notices |

Detailed guides are in Chinese. Validation covers Gazebo simulation and software mocks; real-hardware performance, fleet scheduling, and charging workflows are outside the project scope.

## License

Source-available under [PolyForm Noncommercial 1.0.0](LICENSE). Uses outside the license permissions require separate written authorization. See [docs/licensing.md](docs/licensing.md) and [NOTICE](NOTICE) for third-party notices.

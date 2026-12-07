<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img alt="NavCraft" src="docs/images/logo-light.svg" width="300">
  </picture>
</p>

<p align="center"><strong>A ROS 2 Jazzy and Gazebo Harmonic warehouse robot stack for navigation, SLAM, and path tracking.</strong></p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#validation">Validation</a> ·
  <a href="docs/validation.md">Validation log</a> ·
  <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <img src="docs/images/warehouse_mission_replay.gif" alt="Gazebo Harmonic 6-stop warehouse mission and online dynamic obstacle replanning" width="100%">
</p>

<p align="center">
  <sub>Recorded Gazebo Harmonic 6-stop warehouse run with online obstacle injection and replanning (27.19 m travel, 0.675 m min obstacle center distance, 0.202 m max endpoint error).</sub>
</p>

## Quick start

Requires Ubuntu 24.04 (native or WSL2) with ROS 2 Jazzy, Gazebo Harmonic, `rosdep`, `colcon`, and C++ build tools.

```bash
git clone https://github.com/Vitolearns/NavCraft.git navcraft
cd navcraft
source /opt/ros/jazzy/setup.bash
# First time using rosdep on this machine: run sudo rosdep init once.
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro jazzy
bash scripts/build_ws.sh
```

Run **one mode at a time** from the repository root (`Ctrl+C` and wait for processes to exit before switching). Default `ROS_DOMAIN_ID=73`.

| Mode | What it runs | Command |
| --- | --- | --- |
| `navigation` (default) | Nav2 + AMCL + wheel/IMU EKF + RGB-D obstacle fusion + waypoint missions | `bash scripts/demo.sh up mode:=navigation gui:=true use_rviz:=true` |
| `slam` | Teleop mapping with `slam_toolbox` or `cartographer` | `bash scripts/demo.sh up mode:=slam slam_mode:=slam_toolbox gui:=true` |
| `tracking` | Standalone `pure_pursuit` or `stanley` path tracking in `odom` | `bash scripts/demo.sh up mode:=tracking controller:=pure_pursuit gui:=true` |

In `navigation` mode, send and control a 6-stop warehouse mission from a second terminal (`bash scripts/demo.sh run` runs a shorter 2-stop route):

```bash
bash scripts/demo.sh warehouse
bash scripts/demo.sh status    # watch mission state (Ctrl+C to stop)
bash scripts/demo.sh pause     # / resume / cancel
bash scripts/demo.sh estop     # / release
```

In `slam` mode, drive with keyboard teleop (`W`/`S` linear, `A`/`D` angular, `X`/`Space` stop, `Q` quit) and save the map:

```bash
source /opt/ros/jazzy/setup.bash
source install-navcraft/local_setup.bash
export ROS_DOMAIN_ID=73
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 run navcraft_control keyboard_teleop_node --ros-args -p topic:=/teleop_cmd_vel
bash scripts/save_map.sh my_map artifacts/maps
```

In `tracking` mode, the robot follows [src/navcraft_mission/paths/demo_path.txt](src/navcraft_mission/paths/demo_path.txt) in `odom` without global planning or obstacle avoidance, writing samples to `/tmp/navcraft_tracking.csv` and summary stats to `/tmp/navcraft_tracking.json`.

## Architecture

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-overview.en-dark.svg">
    <img src="docs/images/architecture-overview.en.svg" width="760" alt="NavCraft runtime architecture: navcraft_bringup runs navigation, slam, or tracking mode, routing all velocity commands through cmd_vel_safety_gate to the Gazebo differential base with sensor and EKF odometry feedback.">
  </picture>
</p>

The workspace is split into 6 layered packages (`navcraft_interfaces` → `navcraft_platform` → `navcraft_control` → `navcraft_autonomy` → `navcraft_mission` → `navcraft_bringup`), with the static map generated from the warehouse SDF collision geometry at build time. Across all three modes, `cmd_vel_safety_gate_node` is the only node publishing `/cmd_vel`, enforcing velocity clamping, a `steady_clock` staleness watchdog, and `/emergency_stop`.

[Package layout, sensors, and TF tree](docs/architecture.md)

## Validation

Verified on Ubuntu 24.04 with ROS 2 Jazzy and Gazebo Harmonic in isolated ROS domains.

| Suite | Checks | Recorded result | Entry point |
| --- | ---: | --- | --- |
| Workspace build | 6 / 6 pkgs | Clean Jazzy build and SDF-to-map generation | `bash scripts/build_ws.sh` |
| Unit & fault injection | 156 / 156 | 119 colcon tests + 37 Action and safety-gate fault checks | `bash scripts/test.sh` |
| Gazebo RGB-D + Nav2 | 21 / 21 | 30 cm low-box mark/clear in both costmaps; pause/resume/cancel | `python3 scripts/test_simulation.py` |
| Gazebo 6-stop warehouse | 26 / 26 | 27.193 m travel, 0.202 m max world error (limit 0.35 m), 0.675 m min obstacle center distance | `python3 scripts/test_warehouse.py` |
| Multi-mode & lifecycle | 49 / 49 | Lifecycle (11), SLAM Toolbox (199×199 grid), Pure Pursuit/Stanley, `ros2_control`, UDP, mock chassis | `scripts/test_lifecycle.py`, `scripts/test_modes.py` |

<p align="center">
  <img src="docs/images/safety_gate_replay.gif" alt="Gazebo closed-loop interruption test showing cmd_vel_safety_gate clamping velocity to zero during pause and e-stop" width="100%">
</p>

<p align="center">
  <sub>Closed-loop interruption test in Gazebo: during <code>PAUSED</code> and <code>/emergency_stop</code>, <code>cmd_vel_safety_gate</code> holds <code>/cmd_vel</code> at <code>0.00 m/s</code> even while Nav2 keeps requesting motion on <code>/nav2_cmd_vel</code>.</sub>
</p>

Run the checks locally:

```bash
python3 scripts/check_docs.py
bash scripts/test.sh
python3 scripts/test_warehouse.py
```

## Documentation

[Architecture & TF](docs/architecture.md) · [Development & troubleshooting](docs/development.md) · [Validation log](docs/validation.md) · [Licensing](docs/licensing.md)

Detailed guides are in Chinese. Validation covers Gazebo simulation and software mocks; real hardware, fleet scheduling, and docking/charging are out of scope.

## License

Source-available under [PolyForm Noncommercial 1.0.0](LICENSE). Uses outside the license permissions require separate written authorization. See [NOTICE](NOTICE) for third-party terms.

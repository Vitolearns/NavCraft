<h1 align="center"><img src="docs/images/warehouse-cover.svg" alt="NavCraft — warehouse map and six mission stops" width="100%"></h1>

<p align="center"><strong>Run a six-stop warehouse mission, map the aisles by hand, or compare two path-tracking controllers in Gazebo.</strong></p>

<p align="center">
  <a href="https://docs.ros.org/en/jazzy/"><img alt="ROS 2 Jazzy" src="docs/images/badge-ros.svg"></a>
  <a href="https://gazebosim.org/docs/harmonic/"><img alt="Gazebo Harmonic" src="docs/images/badge-gazebo.svg"></a>
  <a href="https://releases.ubuntu.com/24.04/"><img alt="Ubuntu 24.04" src="docs/images/badge-ubuntu.svg"></a>
  <a href="https://github.com/Vitolearns/NavCraft/tags"><img alt="NavCraft version" src="docs/images/badge-version.svg"></a>
  <a href="LICENSE"><img alt="PolyForm Noncommercial 1.0.0" src="docs/images/badge-license.svg"></a>
</p>

<p align="center"><a href="#build">Build</a> &nbsp;·&nbsp; <a href="#run">Run a mode</a> &nbsp;·&nbsp; <a href="#architecture">Architecture</a> &nbsp;·&nbsp; <a href="docs/validation.md">Validation</a> &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a></p>

Nav2 localizes the robot, plans a path to each stop, and follows it. NavCraft sends the goals in order and handles pause, resume, and cancel. When the mission is paused or velocity commands go stale, NavCraft's safety gate commands zero velocity.

## Architecture

<p align="center">
  <img src="docs/images/architecture-overview.en.svg" alt="NavCraft architecture. One mode at a time controls the shared Gazebo robot.">
</p>

The build generates the static map from the warehouse's collision geometry. During navigation, AMCL uses the map and live lidar scans to locate the robot. A planar EKF combines wheel odometry and IMU yaw rate to publish `/odom`. Both Nav2 costmaps use lidar scans and scans derived from the forward RGB-D camera to mark and clear obstacles. See the [data paths](docs/architecture.md).

In a [simulation test](docs/validation.md#默认导航传感器融合2026-11-12), the lidar scanned above a 30 cm-tall box. The depth camera detected it, and both costmaps marked the obstacle. Both cleared it after the box was removed.

## Build

Use **Ubuntu 24.04**, natively or in WSL2, with **ROS 2 Jazzy, Gazebo Harmonic, rosdep, colcon, and C++ build tools** installed. Run all commands in Bash:

```bash
git clone https://github.com/Vitolearns/NavCraft.git navcraft
cd navcraft
source /opt/ros/jazzy/setup.bash
# First rosdep use on this machine: run sudo rosdep init once.
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro jazzy
bash scripts/build_ws.sh
```

The script generates the warehouse map and builds all 6 packages. It writes to `build-navcraft/`, `install-navcraft/`, and `log-navcraft/`. If you already have a checkout, start in its root and skip the first two commands.

## Run

| Mode | Use it for | Main components |
|---|---|---|
| `navigation` (default) | Navigate an existing map, avoid obstacles, and execute waypoint missions | Wheel/IMU EKF + AMCL + Nav2 + mission executor |
| `slam` | Drive the robot manually to build a map | SLAM Toolbox or Cartographer + keyboard control |
| `tracking` | Follow a predefined path and record tracking errors | Standalone Pure Pursuit or Stanley |

Run commands from the project root. **Start one mode at a time.** Before switching, press Ctrl+C in the launch terminal and wait for the processes to exit. The default ROS domain is `73`. If you set `ROS_DOMAIN_ID` yourself, use the same value in every terminal. `demo.sh` loads the ROS environment and sets `GZ_PARTITION`.

### 1. Navigation

Start Gazebo and RViz in the first terminal.

```bash
bash scripts/demo.sh up mode:=navigation gui:=true use_rviz:=true
```

Once they are running, submit the six-stop mission in a second terminal.

```bash
bash scripts/demo.sh warehouse
```

**Starting the system does not submit a mission.** The route visits receiving, storage B, storage A, packing, dock approach, and home. Use `bash scripts/demo.sh run` for a shorter two-waypoint run.

| During a mission | Command |
|---|---|
| Pause / resume | `bash scripts/demo.sh pause` / `bash scripts/demo.sh resume` |
| Cancel | `bash scripts/demo.sh cancel` |
| Watch state | `bash scripts/demo.sh status` (Ctrl+C to stop watching) |

For headless operation, set `gui:=false use_rviz:=false`. Route coordinates, obstacle insertion, and emergency-stop commands are in the [operating guide](docs/development.md#仓库导航与障碍演示).

### 2. SLAM

Start SLAM in the first terminal. To use Cartographer, replace `slam_toolbox` with `cartographer`.

```bash
bash scripts/demo.sh up mode:=slam slam_mode:=slam_toolbox gui:=true
```

Load the environment and start keyboard control in a second terminal.

```bash
source /opt/ros/jazzy/setup.bash
source install-navcraft/local_setup.bash
export ROS_DOMAIN_ID=73
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 run navcraft_control keyboard_teleop_node --ros-args -p topic:=/teleop_cmd_vel
```

Use W and S to change forward speed, A and D to change turning speed, and X or Space to stop. Press Q to stop and exit. **Releasing a key does not stop the robot.** You drive the robot and steer around obstacles while SLAM builds the map. After exiting keyboard control, save the map in the same terminal while SLAM is still running.

```bash
bash scripts/save_map.sh my_map artifacts/maps
```

The script writes `my_map.yaml` and `my_map.pgm`. To use the saved map in Nav2, select it separately. Cartographer runs without IMU input in this configuration.

### 3. Path tracking

To run Stanley, change `pure_pursuit` to `stanley`.

```bash
bash scripts/demo.sh up mode:=tracking controller:=pure_pursuit gui:=true
```

The robot follows the bundled [demo path](src/navcraft_mission/paths/demo_path.txt) in the `odom` frame. This mode has **no global planning or laser-based obstacle avoidance**. The evaluator writes samples to `/tmp/navcraft_tracking.csv` and saves a summary to `/tmp/navcraft_tracking.json` on normal shutdown. See the [operating guide](docs/development.md#参数与入口) to change the path or output locations.

`use_rviz` applies only to navigation. All modes share the unified `/emergency_stop` service (`bash scripts/demo.sh estop` / `release`). See [mode controls](docs/development.md#模式与急停).

## Development and documentation

The ROS packages are in `src/`, and the build, demo, and test tools are in `scripts/`. After building, run the documentation and software checks.

```bash
python3 scripts/check_docs.py
bash scripts/test.sh
```

| Guide | Contents |
|---|---|
| [Architecture](docs/architecture.md) | Package responsibilities, control chains, sensors, and TF |
| [Development and operation](docs/development.md) | Warehouse demo, parameters, optional backends, and troubleshooting |
| [Validation](docs/validation.md) | How to rerun tests, what passed, and what they cover |
| [Licensing](docs/licensing.md) | License scope, commercial permission, and third-party notices |

The guides are in Chinese. The tests cover simulation and software mocks. Real-hardware performance, mapping accuracy, and controller rankings are outside the validation scope. NavCraft focuses on single-robot navigation. It does not schedule fleets, automate facilities, or manage charging workflows.

## License

NavCraft is source-available under [PolyForm Noncommercial 1.0.0](LICENSE). Uses outside the license's permissions require separate written authorization. See [licensing](docs/licensing.md) and [NOTICE](NOTICE); third-party components retain their own licenses.

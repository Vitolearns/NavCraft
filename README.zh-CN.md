<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img alt="NavCraft" src="docs/images/logo-light.svg" width="300">
  </picture>
</p>

<p align="center"><strong>基于 ROS 2 Jazzy 与 Gazebo Harmonic 的仓库机器人仿真工程，支持自主导航、建图和路径跟踪。</strong></p>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="#架构">架构</a> ·
  <a href="#实测验证">实测验证</a> ·
  <a href="docs/validation.md">验收记录</a> ·
  <a href="README.md">English</a>
</p>

<p align="center">
  <img src="docs/images/warehouse_mission_replay.gif" alt="Gazebo Harmonic 仓库六站导航与动态障碍在线重规划实录" width="100%">
</p>

<p align="center">
  <sub>Gazebo Harmonic 仓库六站任务与在线放障绕行实录（世界轨迹 27.19 m，动态障碍最小中心距 0.675 m，六站最大到点误差 0.202 m）。</sub>
</p>

## 快速开始

需要 Ubuntu 24.04（原生或 WSL2）、ROS 2 Jazzy、Gazebo Harmonic、`rosdep`、`colcon` 与 C++ 工具链。

```bash
git clone https://github.com/Vitolearns/NavCraft.git navcraft
cd navcraft
source /opt/ros/jazzy/setup.bash
# 本机首次使用 rosdep 时，先执行一次 sudo rosdep init。
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro jazzy
bash scripts/build_ws.sh
```

在仓库根目录启动，**一次只运行一种模式**（切换前按 `Ctrl+C` 等进程完全退出），默认 `ROS_DOMAIN_ID=73`。

| 模式 | 用途 | 启动命令 |
| --- | --- | --- |
| `navigation`（默认） | Nav2 自主导航、AMCL + 轮速/IMU EKF、RGB-D 避障与多站任务 | `bash scripts/demo.sh up mode:=navigation gui:=true use_rviz:=true` |
| `slam` | 键盘遥控建图（`slam_toolbox` 或 `cartographer`） | `bash scripts/demo.sh up mode:=slam slam_mode:=slam_toolbox gui:=true` |
| `tracking` | `odom` 坐标系下的独立路径跟踪（`pure_pursuit` 或 `stanley`） | `bash scripts/demo.sh up mode:=tracking controller:=pure_pursuit gui:=true` |

`navigation` 模式下，在第二个终端提交并控制六站任务（短距双航点用 `bash scripts/demo.sh run`）：

```bash
bash scripts/demo.sh warehouse
bash scripts/demo.sh status    # 实时观察任务状态（Ctrl+C 退出）
bash scripts/demo.sh pause     # / resume / cancel
bash scripts/demo.sh estop     # / release
```

`slam` 模式下启动键盘遥控（`W`/`S` 前进后退、`A`/`D` 转向、`X`/`空格` 停车、`Q` 退出）并保存地图：

```bash
source /opt/ros/jazzy/setup.bash
source install-navcraft/local_setup.bash
export ROS_DOMAIN_ID=73
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 run navcraft_control keyboard_teleop_node --ros-args -p topic:=/teleop_cmd_vel
bash scripts/save_map.sh my_map artifacts/maps
```

`tracking` 模式沿 `odom` 下的 [src/navcraft_mission/paths/demo_path.txt](src/navcraft_mission/paths/demo_path.txt) 行驶（不做全局规划和避障），采样输出到 `/tmp/navcraft_tracking.csv`，退出时汇总到 `/tmp/navcraft_tracking.json`。

## 架构

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-overview-dark.svg">
    <img src="docs/images/architecture-overview.svg" width="760" alt="NavCraft 运行架构：navcraft_bringup 按模式启动导航、建图或路径跟踪，所有速度指令都经过 cmd_vel_safety_gate 发给 Gazebo 差速底盘，传感器与 EKF 里程计回传到当前模式。">
  </picture>
</p>

工程按单向依赖拆分为 6 个包（`navcraft_interfaces` → `navcraft_platform` → `navcraft_control` → `navcraft_autonomy` → `navcraft_mission` → `navcraft_bringup`），静态地图在构建时直接由仓库 SDF 碰撞几何生成。三种模式共用同一个 Gazebo 仿真底盘，并统一由 `cmd_vel_safety_gate_node` 负责 `/cmd_vel` 输出、速度限幅、`steady_clock` 看门狗和 `/emergency_stop` 急停。

[包职责、传感器与 TF 树](docs/architecture.md)

## 实测验证

实测环境为 Ubuntu 24.04、ROS 2 Jazzy、Gazebo Harmonic，各测试在隔离 ROS 域下独立拉起并回收。

| 测试套件 | 通过项 | 实测结果 | 执行入口 |
| --- | ---: | --- | --- |
| 工作区构建 | 6 / 6 包 | 6 包编译通过并由 SDF 生成静态地图 | `bash scripts/build_ws.sh` |
| 单元与故障注入 | 156 / 156 | 119 项 colcon 单测 + 37 项 Action 与安全门故障检查 | `bash scripts/test.sh` |
| Gazebo RGB-D + Nav2 | 21 / 21 | 30 cm 矮箱双代价地图标记/清除，双航点与暂停/恢复/取消 | `python3 scripts/test_simulation.py` |
| Gazebo 仓库六站 | 26 / 26 | 轨迹 27.193 m，最大世界误差 0.202 m（阈值 0.35 m），动态障碍最小中心距 0.675 m | `python3 scripts/test_warehouse.py` |
| 多模式与生命周期 | 49 / 49 | 生命周期（11）、SLAM Toolbox（199×199 栅格）、Pure Pursuit/Stanley、`ros2_control`、UDP、mock 底盘 | `scripts/test_lifecycle.py`、`scripts/test_modes.py` |

<p align="center">
  <img src="docs/images/safety_gate_replay.gif" alt="Gazebo 闭环中断测试：任务暂停和急停期间 cmd_vel_safety_gate 将速度钳制为零" width="100%">
</p>

<p align="center">
  <sub>Gazebo 闭环中断实录：任务处于 <code>PAUSED</code> 或触发 <code>/emergency_stop</code> 时，即使 Nav2 仍在 <code>/nav2_cmd_vel</code> 请求速度，<code>cmd_vel_safety_gate</code> 也会将底盘 <code>/cmd_vel</code> 保持在 <code>0.00 m/s</code>。</sub>
</p>

本地复现验收：

```bash
python3 scripts/check_docs.py
bash scripts/test.sh
python3 scripts/test_warehouse.py
```

## 文档

[架构与 TF](docs/architecture.md) · [开发与排障](docs/development.md) · [验收记录](docs/validation.md) · [许可说明](docs/licensing.md)

验收覆盖 Gazebo 仿真与软件 mock；实车部署、车队调度和自动充电不在当前范围内。

## 许可证

采用 [PolyForm Noncommercial 1.0.0](LICENSE) 源码可见许可，超出许可范围的使用需另行书面授权。第三方组件条款见 [NOTICE](NOTICE)。

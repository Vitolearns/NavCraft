<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img alt="NavCraft" src="docs/images/logo-light.svg" width="320">
  </picture>
</p>

<h3 align="center">
面向仓储 AMR 的 ROS 2 Jazzy 六包分层自主导航栈与故障闭锁安全门
</h3>

<p align="center">
  <a href="#架构">架构</a> |
  <a href="#实测验证">实测验证</a> |
  <a href="#快速开始">快速开始</a> |
  <a href="docs/validation.md">验收报告</a> |
  <a href="README.md">English</a>
</p>

<p align="center">
  <img src="docs/images/warehouse_mission_replay.gif" alt="Gazebo Harmonic 仓库六站导航与动态障碍在线重规划实录" width="100%">
</p>

<p align="center">
  <i>Gazebo Harmonic 仓储六站任务与在线放障绕行实录（世界轨迹 27.19 m，动态障碍最小中心距 0.675 m，六站最大到点误差 0.202 m）。</i>
</p>

## 简介

NavCraft 是面向 **ROS 2 Jazzy** 与 **Gazebo Harmonic** 的单车仓储 AMR 自主导航工程。项目在 Nav2 规划与多传感器融合之上，构建了确定性的多站任务状态机与全模式统一的故障闭锁（fail-closed）速度安全门，同一套仿真底盘可切换运行自主导航、激光建图与独立路径跟踪三种模式。

主要内容：

- **六包严格单向分层架构**：`navcraft_interfaces` → `navcraft_platform` → `navcraft_control` → `navcraft_autonomy` → `navcraft_mission` → `navcraft_bringup`，共用同一 Gazebo 仓库底盘、同一由碰撞几何生成的静态地图与统一启动入口。
- **统一故障闭锁安全门（`navcraft_control`）**：所有模式下底盘 `/cmd_vel` 的唯一最终发布者；基于 `steady_clock` 看门狗、统一 `/emergency_stop` 急停锁存与 `fault_supervisor_node` 故障监督，在暂停、指令超时或急停时立即强制输出零速。
- **多传感器融合定位与代价地图**：轮速/IMU 二维 EKF 发布 `/odom`，AMCL 结合静态地图与激光定位，Nav2 全局/局部代价地图同时融合 2D 激光与前向 RGB-D 深度转换扫描（实测可稳定检出并清除位于激光扫描面以下的 30 cm 矮箱）。
- **任务执行、建图与路径跟踪**：支持暂停/恢复/取消的顺序航点 Action 执行器、SLAM Toolbox / Cartographer 键盘遥控建图，以及配套 CSV/JSON 误差遥测的独立 Pure Pursuit / Stanley 控制器。

## 架构

<p align="center">
  <img src="docs/images/architecture-overview.svg" alt="NavCraft 六包分层架构与统一安全门" width="100%">
</p>

构建阶段根据仓库 SDF 碰撞几何直接生成静态占据栅格地图。`navigation` 模式下由 Nav2 负责规划与跟踪、`navcraft_mission` 负责航点调度与执行状态管理，所有速度指令在到达底盘前均经 `navcraft_control/cmd_vel_safety_gate_node` 闭锁门控。各包职责、数据链路、传感器与 TF 详见 [docs/architecture.md](docs/architecture.md)。

## 实测验证

实测环境：**Ubuntu 24.04**、**ROS 2 Jazzy**、**Gazebo Harmonic**，全套脚本在隔离 ROS 域下自动拉起与回收进程。完整回归记录与复现细节见 [docs/validation.md](docs/validation.md)。

<p align="center">
  <img src="docs/images/benchmark_overview.png" alt="NavCraft 六站精度与全栈回归汇总" width="100%">
</p>

| 测试套件 | 通过项 | 核心实测结果 | 执行入口 |
|---|---:|---|---|
| 全新工作区构建 | 6 / 6 包 | 6 包分层架构编译通过并生成静态地图 | `bash scripts/build_ws.sh` |
| 单元与故障注入回归 | 156 / 156 | 119 项 colcon 单测 + 37 项 Action 与安全门故障注入检查，0 跳过 | `bash scripts/test.sh` |
| Gazebo RGB-D 与 Nav2 | 21 / 21 | 30 cm 矮箱双代价地图标记/清除，双航点及暂停/恢复/取消 | `python3 scripts/test_simulation.py` |
| **Gazebo 仓库六站与绕障** | **26 / 26** | **轨迹 27.193 m，世界最大误差 0.202 m，动态障碍最小中心距 0.675 m** | `python3 scripts/test_warehouse.py` |
| 多模式与生命周期矩阵 | 49 / 49 | 生命周期（11）、SLAM Toolbox（199×199 栅格）、Pure Pursuit/Stanley、`ros2_control`、UDP、mock 底盘 | `scripts/test_lifecycle.py`、`scripts/test_modes.py` |

仓库六站到点精度实录（`artifacts/navcraft-warehouse/result.json`，验收阈值 `0.350 m`）：

| 站点 | 目标坐标 `(x, y)` | 世界真值误差 | 地图定位误差 (AMCL) | 结果 |
|---|---|---:|---:|---|
| `receiving`（含在线放障绕行） | `(-3.2, 0.4)` | 0.195 m | 0.190 m | PASS |
| `storage_b` | `(-2.0, 3.0)` | 0.154 m | 0.205 m | PASS |
| `storage_a` | `(1.5, 2.6)` | 0.184 m | 0.196 m | PASS |
| `packing` | `(3.2, -2.0)` | 0.182 m | 0.190 m | PASS |
| `dock_approach` | `(-3.2, -3.2)` | 0.202 m | 0.177 m | PASS |
| `home` | `(0.0, 0.0)` | 0.170 m | 0.185 m | PASS |

在下方 Gazebo 闭环中断实录中，即使 Nav2 在 `/nav2_cmd_vel` 上持续发出非零速度请求，任务暂停（`PAUSED`）或触发统一 `/emergency_stop` 锁存后，`navcraft_control` 仍立即将底盘 `/cmd_vel` 钳制为 `0.00 m/s`。

<p align="center">
  <img src="docs/images/safety_gate_replay.gif" alt="Gazebo 闭环中断测试：navcraft_control 统一安全门零速钳制实录" width="100%">
</p>

<p align="center">
  <i>Gazebo 闭环中断实录：任务暂停与统一 /emergency_stop 锁存期间，navcraft_control 将底盘 /cmd_vel 立即钳制为 0.00 m/s。</i>
</p>

## 快速开始

### 构建

需 **Ubuntu 24.04**（原生或 WSL2）及 **ROS 2 Jazzy**、**Gazebo Harmonic**、`rosdep`、`colcon` 与 C++ 工具链：

```bash
git clone https://github.com/Vitolearns/NavCraft.git navcraft
cd navcraft
source /opt/ros/jazzy/setup.bash
# 本机首次使用 rosdep 时，先执行一次 sudo rosdep init。
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro jazzy
bash scripts/build_ws.sh
```

### 启动运行模式

在项目根目录执行，**一次只启动一种模式**（切换前按 `Ctrl+C` 等进程完全退出），默认 `ROS_DOMAIN_ID=73`。

| 模式 | 用途 | 启动命令 |
|---|---|---|
| `navigation`（默认） | 已有地图自主导航、动态避障与多站任务 | `bash scripts/demo.sh up mode:=navigation gui:=true use_rviz:=true` |
| `slam` | 键盘遥控建图（`slam_toolbox` 或 `cartographer`） | `bash scripts/demo.sh up mode:=slam slam_mode:=slam_toolbox gui:=true` |
| `tracking` | 独立路径跟踪与误差评估（`pure_pursuit` 或 `stanley`） | `bash scripts/demo.sh up mode:=tracking controller:=pure_pursuit gui:=true` |

在第二个终端提交并控制六站任务（短距双航点演示用 `bash scripts/demo.sh run`）：

```bash
bash scripts/demo.sh warehouse
bash scripts/demo.sh status    # 实时观察任务状态（Ctrl+C 退出）
bash scripts/demo.sh pause     # / resume / cancel
bash scripts/demo.sh estop     # 统一 /emergency_stop（/ release）
```

SLAM 模式下启动键盘遥控（`W`/`S` 前进/后退、`A`/`D` 转向、`X`/`空格` 停车、`Q` 退出）并保存地图：

```bash
source /opt/ros/jazzy/setup.bash
source install-navcraft/local_setup.bash
export ROS_DOMAIN_ID=73
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 run navcraft_control keyboard_teleop_node --ros-args -p topic:=/teleop_cmd_vel
bash scripts/save_map.sh my_map artifacts/maps
```

独立路径跟踪模式沿 `odom` 坐标系下的 [src/navcraft_mission/paths/demo_path.txt](src/navcraft_mission/paths/demo_path.txt) 行驶（无全局规划与避障），采样输出至 `/tmp/navcraft_tracking.csv`，正常退出时汇总至 `/tmp/navcraft_tracking.json`。

### 复现验收与可视化

```bash
python3 scripts/check_docs.py
bash scripts/test.sh
python3 scripts/test_warehouse.py
python3 scripts/render_demos.py
```

## 文档

| 文档 | 内容 |
|---|---|
| [docs/architecture.md](docs/architecture.md) | 6 包分层边界、控制链、传感器与 TF 树 |
| [docs/development.md](docs/development.md) | 仓库演示、参数、可选底盘（`ros2_control` / UDP / mock）与排障 |
| [docs/validation.md](docs/validation.md) | 完整验收矩阵、复现命令与测试覆盖范围 |
| [docs/licensing.md](docs/licensing.md) | 许可范围、商业授权与第三方通知 |

验收覆盖 Gazebo 仿真与软件 mock；实车性能、车队调度及自动充电流程不在项目范围内。

## 许可证

使用 [PolyForm Noncommercial 1.0.0](LICENSE) 源码可见许可。超出许可证允许范围的使用需单独书面授权。详见 [docs/licensing.md](docs/licensing.md) 与 [NOTICE](NOTICE)，第三方组件保留各自许可证。

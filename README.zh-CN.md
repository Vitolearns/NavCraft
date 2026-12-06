<h1 align="center"><img src="docs/images/warehouse-cover.svg" alt="NavCraft — 仓库地图与六个任务站点" width="100%"></h1>

<p align="center"><strong>在同一座 Gazebo 仓库中，运行六站导航任务、遥控建图，或比较两种路径跟踪器。</strong></p>

<p align="center">
  <a href="https://docs.ros.org/en/jazzy/"><img alt="ROS 2 Jazzy" src="docs/images/badge-ros.svg"></a>
  <a href="https://gazebosim.org/docs/harmonic/"><img alt="Gazebo Harmonic" src="docs/images/badge-gazebo.svg"></a>
  <a href="https://releases.ubuntu.com/24.04/"><img alt="Ubuntu 24.04" src="docs/images/badge-ubuntu.svg"></a>
  <a href="https://github.com/Vitolearns/NavCraft/tags"><img alt="NavCraft version" src="docs/images/badge-version.svg"></a>
  <a href="LICENSE"><img alt="PolyForm Noncommercial 1.0.0" src="docs/images/badge-license.svg"></a>
</p>

<p align="center"><a href="#构建项目">构建</a> &nbsp;·&nbsp; <a href="#三种运行模式">运行模式</a> &nbsp;·&nbsp; <a href="#总体架构">总体架构</a> &nbsp;·&nbsp; <a href="docs/validation.md">验收记录</a> &nbsp;·&nbsp; <a href="README.md">English</a></p>

Nav2 给小车定位，为每个站点规划路线，再控制小车沿路行驶。NavCraft 按顺序下发航点，处理暂停、恢复和取消。任务暂停或速度指令超时时，NavCraft 的速度保护节点会向底盘发送零速指令。

## 总体架构

<p align="center">
  <img src="docs/images/architecture-overview.svg" alt="NavCraft 总体架构。三种模式共用 Gazebo 底盘，每次只运行一种。">
</p>

构建时根据仓库场景的碰撞几何生成静态地图。导航时，AMCL 结合地图和实时激光扫描给小车定位。二维 EKF 融合轮式里程计和 IMU 偏航角速度，发布 `/odom`。前向 RGB-D 相机的深度图转成扫描数据，和激光扫描一起更新 Nav2 的全局和局部代价地图。见 [数据链路](docs/architecture.md)。

[仿真测试](docs/validation.md#默认导航传感器融合2026-11-12) 在车前放了一个 30 厘米高的箱子。激光从箱顶上方扫过，深度相机看到了箱子，两张代价地图都标记了障碍。移开箱子后，两张图都清除了标记。

## 构建项目

在 **Ubuntu 24.04**（原生或 WSL2）中安装 **ROS 2 Jazzy、Gazebo Harmonic、rosdep、colcon 和 C++ 构建工具**。用 Bash 执行下面的命令。

```bash
git clone https://github.com/Vitolearns/NavCraft.git navcraft
cd navcraft
source /opt/ros/jazzy/setup.bash
# 本机首次使用 rosdep 时，先执行一次 sudo rosdep init。
rosdep update
rosdep install --from-paths src --ignore-src -r -y --rosdistro jazzy
bash scripts/build_ws.sh
```

脚本生成仓库地图并编译全部 6 个包。输出目录是 `build-navcraft/`、`install-navcraft/` 和 `log-navcraft/`。如果已经克隆了项目，进入现有项目根目录，跳过开头两条命令。

## 三种运行模式

| 模式 | 用来做什么 | 主要组件 |
|---|---|---|
| `navigation`（默认） | 在已有地图中自主导航、避障和执行航点任务 | 轮速/IMU EKF + AMCL + Nav2 + 航点执行器 |
| `slam` | 用键盘开小车，边走边建图 | SLAM Toolbox 或 Cartographer + 键盘遥控 |
| `tracking` | 跟随预设路径，记录跟踪误差 | 独立 Pure Pursuit 或 Stanley |

在项目根目录执行命令。**一次只启动一种模式。** 切换前，在启动终端按 Ctrl+C，等进程退出。默认 `ROS_DOMAIN_ID=73`，自行设置时各终端要用同一个值。`demo.sh` 会加载 ROS 环境并设置 `GZ_PARTITION`。

### 1. 已有地图导航

先在第一个终端启动 Gazebo 和 RViz。

```bash
bash scripts/demo.sh up mode:=navigation gui:=true use_rviz:=true
```

启动后，在第二个终端提交仓库六站任务。

```bash
bash scripts/demo.sh warehouse
```

**启动系统不会自动下发任务。** 六站依次为 receiving、storage B、storage A、packing、dock 接近点和 home。短距离双航点演示使用 `bash scripts/demo.sh run`。

| 运行中操作 | 命令 |
|---|---|
| 暂停 / 恢复 | `bash scripts/demo.sh pause` / `bash scripts/demo.sh resume` |
| 取消任务 | `bash scripts/demo.sh cancel` |
| 查看状态 | `bash scripts/demo.sh status`（Ctrl+C 结束查看） |

无界面运行使用 `gui:=false use_rviz:=false`。站点坐标、障碍放置和急停操作见 [运行指南](docs/development.md#仓库导航与障碍演示)。

### 2. 激光建图

在第一个终端启动建图。要用 Cartographer，把 `slam_toolbox` 换成 `cartographer`。

```bash
bash scripts/demo.sh up mode:=slam slam_mode:=slam_toolbox gui:=true
```

在第二个终端加载环境，再启动键盘遥控。

```bash
source /opt/ros/jazzy/setup.bash
source install-navcraft/local_setup.bash
export ROS_DOMAIN_ID=73
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 run navcraft_control keyboard_teleop_node --ros-args -p topic:=/teleop_cmd_vel
```

W/S 调整前进速度，A/D 调整转向速度，X 或空格停车，Q 停车并退出。**松开按键不会自动停车。** SLAM 负责更新地图，开车和绕障由你操作。退出键盘遥控后，保持 SLAM 运行，在同一终端保存地图。

```bash
bash scripts/save_map.sh my_map artifacts/maps
```

脚本会写出 `my_map.yaml` 和 `my_map.pgm`。要在 Nav2 中使用新地图，需要另行指定。当前 Cartographer 配置关闭了 IMU 输入。

### 3. 独立路径跟踪

要运行 Stanley，把 `pure_pursuit` 换成 `stanley`。

```bash
bash scripts/demo.sh up mode:=tracking controller:=pure_pursuit gui:=true
```

小车沿 `odom` 坐标系下的 [预设路径](src/navcraft_mission/paths/demo_path.txt) 行驶。该模式**没有全局规划或激光避障**。评估节点把采样写到 `/tmp/navcraft_tracking.csv`，正常退出时把汇总写到 `/tmp/navcraft_tracking.json`。要替换预设路径或修改输出位置，见 [参数与入口](docs/development.md#参数与入口)。

`use_rviz` 只对导航生效。三种模式共用统一的 `/emergency_stop` 服务（`bash scripts/demo.sh estop` / `release`）。见 [模式与急停](docs/development.md#模式与急停)。

## 开发与文档

ROS 包在 `src/`，构建、演示和测试脚本在 `scripts/`。构建后可以运行文档检查和软件测试。

```bash
python3 scripts/check_docs.py
bash scripts/test.sh
```

| 文档 | 内容 |
|---|---|
| [架构](docs/architecture.md) | 包职责、控制链、传感器与 TF |
| [开发与运行](docs/development.md) | 仓库演示、参数、可选底盘与故障排查 |
| [验收记录](docs/validation.md) | 怎么复现、哪些测试通过、测了什么 |
| [许可说明](docs/licensing.md) | 许可范围、商业授权与第三方通知 |

验收覆盖仿真和软件 mock。实车性能、建图精度和控制器排名不在验收范围内。项目聚焦单车导航，不涉及车队调度、设施自动化或自动充电业务。

## 许可证

NavCraft 使用 [PolyForm Noncommercial 1.0.0](LICENSE) 源码可见许可。超出许可证允许范围的使用需单独书面授权。详见 [许可说明](docs/licensing.md) 与 [NOTICE](NOTICE)；第三方组件保留各自许可证。

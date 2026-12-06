# 运行与验收

环境：Ubuntu 24.04 / ROS 2 Jazzy / Gazebo Harmonic。构建使用 Jazzy underlay；生成目录为 `build-navcraft/`、`install-navcraft/`、`log-navcraft/` 和 `artifacts/`。

## 6 包分层架构与统一安全门重构（2026-12-06）

将原 13 个 `navcraft_*` 包收敛为严格单向依赖的 6 包架构（`navcraft_interfaces`、`navcraft_platform`、`navcraft_control`、`navcraft_autonomy`、`navcraft_mission`、`navcraft_bringup`），合并双轨安全门为统一 `navcraft_control/cmd_vel_safety_gate_node`（全模式使用 `steady_clock` 看门狗与唯一 `/emergency_stop` 服务，打通 `fault_supervisor_node`）。

| 验证 | 结果 |
|---|---|
| 文档与图完整性 | `python3 scripts/check_docs.py` 通过：6 份 Markdown、102 个本地链接、11 张可复现 SVG、27 处场景引用 / 28 个媒体依赖。 |
| 全新 6 包构建 | 清空旧 13 包构建产物后执行 `bash scripts/build_ws.sh`，6 包全部编译通过。 |
| 单元与故障注入回归 | 域 174 执行 `bash scripts/test.sh`：119 项 colcon 测试通过（含新增 4 项统一安全门单测），0 错误/失败/跳过；37 项 Action 与安全门故障注入检查全部通过。 |
| 底盘、监督与 mock 模式 | 域 182 `test_mock_chassis.py`（8 项）、域 183 `udp_sim_acceptance.sh`、域 184 `check_fault_supervisor.sh`（接入统一 `/emergency_stop`）、域 185 `test_modes.py ros2_control`（5 项）、域 186/187 `pure_pursuit` / `stanley`（各 6 项）全部通过。 |
| Gazebo 基础仿真与多模式 | 域 188 `test_simulation.py` 21 项通过（含 30 cm 深度障碍标记与清除、双航点、暂停/恢复/取消）；域 189 `slam_toolbox`（产出 199×199 占据栅格）通过；域 190 `gazebo_pure_pursuit` 6 项通过；域 191 `test_lifecycle.py` 11 项通过（首次运行遇到同域快速重启 FastDDS `/map_server/change_state` 响应偶发超时，复跑全部通过）。 |
| Gazebo 仓库六站与绕障 | 域 192 执行 `scripts/test_warehouse.py`，26 项全部通过。六站最大世界坐标误差 **0.202 m**、最大地图坐标误差 **0.205 m**（阈值 0.35 m），世界轨迹长 **27.193 m**，模型原点到动态障碍中心最近 **0.675 m**。 |

本轮未重跑 `cartographer`、`gazebo_stanley` 与远端 GitHub Actions CI / Docker。

## 跟踪评估修复（2026-11-12）

在 `cb03ac2` 基础上修正了两种独立跟踪器的实际速度记录，并为评估话题增加专用
`TrackingStatistics` 消息。`actual_speed` 取最新里程计的纵向测量速度，保留正负号；
到达终点并发出零指令时仍报告测量值。统计话题只报告样本数和带单位的误差均值，
不再把采样数、误差值解释成导航目标数、行程或耗时。接口迁移说明见
[跟踪评估数据](development.md#跟踪评估数据)。

- [速度回归](../src/navcraft_autonomy/test/test_tracking_speed.launch.py)：两种跟踪器均覆盖静止、前进、倒退，以及终点零指令与非零实测速度并存的情形。
- [统计与导出回归](../src/navcraft_mission/test/test_tracking_statistics.launch.py)：检查零样本状态、已知样本的计数和绝对误差均值，并核对正常退出后的 CSV 与 JSON。
- 13 包构建通过。域 211 执行 `scripts/test.sh`：115 项 colcon 测试通过，0 错误、失败或跳过；37 项任务与速度保护检查通过。
- 域 212 / 213 分别执行 `test_modes.py gazebo_pure_pursuit` / `gazebo_stanley`，各 6 项通过，包含运动、唯一最终速度发布者、急停指令与底盘停稳。

证据目录为 `artifacts/fix-tracking-metrics-20261112/`。本轮未重跑默认导航、SLAM 和完整底盘矩阵；未改动控制律及导航参数。

## 默认导航传感器融合（2026-11-12）

运行代码为 `021d129`。在本地 Jazzy / Gazebo Harmonic 环境使用隔离 ROS 域验证。

| 验证 | 结果 |
|---|---|
| 构建与软件回归 | 13 包编译通过。域 195 执行 `scripts/test.sh`，110 项 colcon 测试通过，0 跳过。37 项任务与速度保护检查、8 项 mock 底盘检查通过。 |
| 轮速与 IMU | [EKF 回归](../src/navcraft_platform/test/test_navigation_ekf.launch.py) 固定轮速，保持车轮报告的偏航角速度为零。陀螺仪输入从 +0.45 改为 −0.45 rad/s，滤波后的偏航角速度随之换向。 |
| RGB-D 障碍检测 | 域 193 的 [基础仿真](../scripts/test_simulation.py) 通过 21 项检查。在车前放入 30 cm 高的箱子，二维激光从箱顶上方扫过。相机深度让两张代价地图标记箱子，移开后两图均清除。双航点、暂停、恢复和取消均通过。 |
| 其他模式 | 域 196 的 SLAM Toolbox 生成占据栅格地图，域 197 的 Gazebo Stanley 跟踪通过运动与急停检查。 |

收货接近点从 `(-3.2, 0.0)` 移到 `(-3.2, 0.4)`，给低货箱旁的车体转向留出空间。更新后连续两次六站验收通过。最后一轮在域 199 执行 [仓库验收](../scripts/test_warehouse.py)，包括在线放障、重规划、六站到达和终点停车，共 26 项。六站最大世界坐标到点误差 **0.235 m**，地图坐标最大误差 **0.233 m**，两者的验收阈值均为 0.35 m。世界轨迹长 27.180 m，模型原点到动态障碍中心最近 0.647 m。

## 导航验收（2026-11-05）

以下记录来自已完成的运行验收，范围为仿真与软件 mock。原始运行日志不随 v0.1 源码快照保留；测试脚本可重新生成日志、轨迹和 JSON 报告。

| 验证 | 结果 | 执行入口 |
|---|---|---|
| Jazzy 构建 | 13 包通过，退出码 0 | `bash scripts/build_ws.sh` |
| colcon 与任务回归 | 108 项，0 错误/失败/跳过；37 项任务与速度保护检查通过 | `ROS_DOMAIN_ID=201 bash scripts/test.sh` |
| 基础 Gazebo 仿真 | 16 项通过，退出码 0 | 域 202，`python3 scripts/test_simulation.py` |
| 仓库六站与动态绕障 | 26 项通过，退出码 0 | 域 203，`python3 scripts/test_warehouse.py` |
| 文档与媒体完整性 | 四张 SVG 与图源一致，27 处场景引用和 28 个媒体依赖完整 | `python3 scripts/check_docs.py` |

仓库世界轨迹长 **27.680 米**；机器人模型原点到障碍中心最近 **0.689 米**，该值不是车体表面净间隙。

| 站点 | 世界坐标到目标误差（米） | 地图定位到目标误差（米） |
|---|---:|---:|
| receiving | 0.180 | 0.210 |
| storage B | 0.133 | 0.206 |
| storage A | 0.148 | 0.176 |
| packing | 0.242 | 0.198 |
| dock 接近点 | 0.218 | 0.206 |
| home | 0.205 | 0.192 |

六站世界与地图误差均低于 0.35 米。各站轮式 odom 与世界位置相差 0.99–2.79 米；到站成功不能视为里程计精度通过。滑移与里程计误差来源尚未逐项量化。

## 扩展模式验收（2026-11-04）

| 验证 | 已记录结果 |
|---|---|
| 软件与运行矩阵 | 12 组通过：单元/任务回归、底盘 mock、UDP、Gazebo 导航、ros2_control、两种 mock 跟踪、两种 Gazebo 跟踪、两套 SLAM、独立导航 |
| 启动生命周期 | 11 项通过：导航激活、重复启动拦截、退出释放域锁、同域重启、唯一最终速度发布者 |

扩展模式的结果早于上表导航验收，未在 2026-11-05 重新执行完整矩阵。完整入口 `validate.sh` 现包含生命周期检查，共 13 组；仓库专用验收另跑。

## 复现命令

从项目根目录运行。测试选择空闲 ROS 域，与交互演示隔离；每个运行期脚本回收自己启动的进程。

```bash
bash scripts/build_ws.sh
bash scripts/test.sh
source /opt/ros/jazzy/setup.bash
source install-navcraft/local_setup.bash
ROS_DOMAIN_ID=185 python3 scripts/test_simulation.py
ROS_DOMAIN_ID=186 python3 scripts/test_warehouse.py
ROS_DOMAIN_ID=187 python3 scripts/test_mock_chassis.py
ROS_DOMAIN_ID=188 python3 scripts/test_modes.py ros2_control
ROS_DOMAIN_ID=189 bash scripts/udp_sim_acceptance.sh
ROS_DOMAIN_ID=190 python3 scripts/test_lifecycle.py
```

完整矩阵：`bash scripts/validate.sh`。`test_modes.py` 还支持 `navigation`、`pure_pursuit`、`stanley`、`gazebo_pure_pursuit`、`gazebo_stanley`、`slam_toolbox` 和 `cartographer`。可用 `--output artifacts/v0.1/<模式>` 指定模式结果目录。

`test_warehouse.py` 自动启动无界面 Gazebo：先确认原始路径经过注入点，再在机器人开始移动且距注入点超过 0.9 米时放置障碍，检查代价地图、绕行、六站到达和最终停车。世界位姿以 20 Hz 采样，通过测试专用 `/warehouse_ground_truth` 桥接取得，不进入导航 `/tf`。每站检查数据新鲜度，要求世界坐标和地图坐标到目标的误差均低于 0.35 米；odom 偏差单独记录。障碍距离按模型原点到障碍中心计算，不是车身净间隙。脚本结束时清除障碍并回收仿真，失败不会保留旧成功报告。

仓库输出 `artifacts/navcraft-warehouse/result.json` 与 `observations.json`，基础仿真输出 `artifacts/navcraft-simulation/`，任务保护输出 `artifacts/navcraft-regression/`。这些目录由测试生成，不是发布包中的预置报告。

三模式共用统一急停服务 `/emergency_stop`。SLAM 遥控输入 `/teleop_cmd_vel`。详细操作见 [维护文档](development.md)。

## 发布检查（2026-11-05）

发布前重新执行 13 包构建、108 项 colcon 测试及 37 项任务与速度保护检查，均通过。文档检查覆盖 7 份 Markdown、61 个本地链接、4 张 SVG、27 处场景引用和 28 个媒体依赖；仅含公开文件的副本也通过检查。

本次发布检查未重跑 Gazebo、SLAM、跟踪及底盘运行矩阵；上文运行指标属于对应日期的验收。源码快照不包含本机构建、安装目录或运行日志，首次运行需先构建。

## CI 诊断复验（2026-11-05）

调整 CI 安装阶段和失败报告后，在已有 Jazzy 工作区执行 `ROS_DOMAIN_ID=187 bash scripts/test.sh`，退出码 0：108 项 colcon 测试和 37 项 Action/速度保护检查通过。同域执行 `python3 scripts/test_mock_chassis.py`，8 项检查通过，退出码 0。

另核验 Bash 语法、workflow YAML 与安装阶段时限；受控失败分别保留 colcon test 的退出码 17、test-result 的退出码 19，且两种失败都会打印结果、不继续运行 Action 回归。这次本地复验未重新构建或运行 Gazebo，不验证 GitHub runner 的网络与全新依赖安装。云端 CI 结论仍需查看对应提交的运行记录。

云端运行 `42055992430` 的安装与构建通过，Action 回归在延迟接收期间暂停后进入 FAULT。原测试把 0.4 秒接收等待和 0.25 秒取消收尾放在 0.7 秒取消期限内，仅余约 50 毫秒调度余量；本地额外注入 150 毫秒延迟可复现取消超时。现改为事件同步，确认暂停受理后才释放接收，保持原超时参数和故障断言。相同延迟下 37 项检查通过；随后 `ROS_DOMAIN_ID=188 bash scripts/test.sh` 的 108 项单元与 37 项 Action/速度保护检查全部通过，退出码 0。执行器和速度保护源码未改，修复后的云端结果仍以对应运行记录为准。

## 结果适用范围

建图验收检查 OccupancyGrid 生成，未评估全场景建图精度。跟踪验收检查运动、急停与唯一速度发布者，未完成公平算法性能比较。Serial、UDP 与 ros2_control 适配不代表实车验证；Docker 构建尚未验证；托管 CI 状态以 [Actions](https://github.com/Vitolearns/NavCraft/actions/workflows/ci.yml) 中对应提交的运行结果为准，覆盖构建、单元、任务故障注入和 mock 底盘，不覆盖 Gazebo 矩阵。仓库指标仅适用于指定路线、障碍和这次运行。

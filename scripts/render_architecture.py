#!/usr/bin/env python3
"""Generate the README cover and architecture diagrams with the standard library.

Coordinates are intentional: retain the reference's top-down, rounded blue boxes,
grey connectors and grouped modes. Labels are SVG text, not raster screenshots.
Dashed lines describe launch/optional relationships; solid lines carry runtime data.
Run from any directory; --check never writes files.
"""
import argparse
from html import escape
from pathlib import Path
import math
import unicodedata
import xml.etree.ElementTree as ET

from generate_map import obstacles
from warehouse_route import STATIONS

ROOT = Path(__file__).resolve().parents[1]
FONT = 'Noto Sans CJK SC,Microsoft YaHei,Droid Sans Fallback,DejaVu Sans,sans-serif'
BLUE, FILL, BORDER, LINE = '#00569b', '#e4f3ff', '#cfdae3', '#91999f'


def units(text):
    return sum(1 if unicodedata.east_asian_width(c) in 'WF' else .58 for c in text)


class Diagram:
    def __init__(self, width, height, title, subtitle):
        self.w, self.h = width, height
        self.groups, self.edges, self.nodes, self.labels = [], [], [], []
        self.title, self.subtitle = title, subtitle

    def text(self, x, y, text, size=22, bold=False, color=BLUE, anchor='middle'):
        return (f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" '
                f'font-weight="{700 if bold else 400}" fill="{color}" '
                f'text-anchor="{anchor}">{escape(text)}</text>')

    def group(self, x, y, w, h, title, fill='#f5f7f9'):
        self.groups.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                           f'rx="14" fill="{fill}" stroke="#d9dfe4" stroke-width="2"/>')
        self.labels.append(self.text(x+w/2, y+39, title, 25, True, '#3d5568'))

    def box(self, x, y, w, h, title, lines=(), small=False, optional=False):
        assert x >= 0 and y >= 0 and x+w <= self.w and y+h <= self.h
        titles = title.split('\n')
        lines = list(lines)
        leading = 32 if not small else 29
        total = len(titles)*leading + len(lines)*29 + (8 if lines else 0)
        assert total <= h-18, (title, h, total)
        self.nodes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="25" '
                          f'fill="{FILL}" stroke="{BORDER}" stroke-width="2"'
                          + (' stroke-dasharray="8 6"' if optional else '') + '/>')
        baseline = y+(h-total)/2+24
        for line in titles:
            size = min(25 if not small else 23, (w-32)/max(1,units(line)))
            self.nodes.append(self.text(x+w/2, baseline, line, size, True))
            baseline += leading
        if lines:
            baseline += 8
        for line in lines:
            size = min(21, (w-32)/max(1,units(line)))
            self.nodes.append(self.text(x+w/2, baseline, line, size))
            baseline += 29
        return x, y, w, h

    def pill(self, x, y, text, size=21, width=None):
        w = width or math.ceil(units(text)*size+34)
        self.labels.append(f'<rect x="{x-w/2:g}" y="{y-23:g}" width="{w:g}" height="38" '
                           'rx="19" fill="#f6fbff" stroke="#cfdeeb" stroke-width="1.7"/>')
        self.labels.append(self.text(x,y+3,text,size,True))

    def note(self, x, y, text, size=20):
        self.labels.append(self.text(x,y,text,size,False,'#536c7f'))

    def edge(self, points, dashed=False):
        # Rounded orthogonal polylines, drawn below nodes and edge labels.
        assert len(points) >= 2
        d = f'M {points[0][0]:g} {points[0][1]:g}'
        for i in range(1,len(points)-1):
            a,b,c = points[i-1], points[i], points[i+1]
            da,dc = math.dist(a,b),math.dist(b,c)
            if not da or not dc:
                continue
            r=min(13,da/2,dc/2)
            before=(b[0]+(a[0]-b[0])*r/da,b[1]+(a[1]-b[1])*r/da)
            after=(b[0]+(c[0]-b[0])*r/dc,b[1]+(c[1]-b[1])*r/dc)
            d+=f' L {before[0]:g} {before[1]:g} Q {b[0]:g} {b[1]:g} {after[0]:g} {after[1]:g}'
        d+=f' L {points[-1][0]:g} {points[-1][1]:g}'
        self.edges.append(f'<path d="{d}" fill="none" stroke="{LINE}" stroke-width="2.1" '
                          'stroke-linejoin="round" marker-end="url(#arrow)"'
                          + (' stroke-dasharray="9 7"' if dashed else '') + '/>')

    def svg(self, *, description=None, footer=True):
        description = description or f'{self.subtitle}。详细职责与源码见 docs/architecture.md。'
        body = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(self.title)}</title>',
            f'<desc id="desc">{escape(description)}</desc>',
            '<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="5" '
            'orient="auto" markerUnits="userSpaceOnUse"><path d="M 1 1 L 8 5 L 1 9" '
            f'fill="none" stroke="{LINE}" stroke-width="1.7"/></marker></defs>',
            f'<rect width="{self.w}" height="{self.h}" fill="#fcfdff"/>',
            f'<g font-family="{FONT}">',
            self.text(self.w/2,55,self.title,34,True),
            self.text(self.w/2,96,self.subtitle,21,False,'#536c7f'),
            *self.groups,*self.edges,*self.nodes,*self.labels,
        ]
        if footer:
            body.append(self.text(self.w/2,self.h-27,
                                  '实线：数据 / 控制流    ·    虚线：启动选择 / 可选关系    ·    依据当前 launch 与配置',
                                  18,False,'#64798b'))
        return '\n'.join([*body, '</g></svg>', ''])


def logo_svg(*, dark=False):
    """Minimalist light/dark wordmark logo for GitHub README <picture> headers."""
    bg = '#1E293B' if dark else '#0F172A'
    stroke = ' stroke="#334155" stroke-width="1.5"' if dark else ''
    text_main = '#F8FAFC' if dark else '#0F172A'
    text_accent = '#38BDF8' if dark else '#0284C7'
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 84" width="420" height="84" '
        'role="img" aria-label="NavCraft">\n'
        '  <g transform="translate(8, 10)">\n'
        f'    <rect x="0" y="0" width="64" height="64" rx="14" fill="{bg}"{stroke}/>\n'
        '    <rect x="12" y="13" width="11" height="16" rx="2" fill="#334155"/>\n'
        '    <rect x="41" y="35" width="11" height="16" rx="2" fill="#334155"/>\n'
        '    <path d="M 16 49 C 24 49, 26 32, 33 27 C 40 22, 43 18, 49 16" '
        'fill="none" stroke="#38BDF8" stroke-opacity="0.35" stroke-width="6.5" stroke-linecap="round"/>\n'
        '    <path d="M 16 49 C 24 49, 26 32, 33 27 C 40 22, 43 18, 49 16" '
        'fill="none" stroke="#22C55E" stroke-width="3.6" stroke-linecap="round"/>\n'
        '    <circle cx="16" cy="49" r="3.8" fill="#38BDF8"/>\n'
        '    <circle cx="33" cy="27" r="3.2" fill="#F97316"/>\n'
        '    <circle cx="49" cy="16" r="4.4" fill="#22C55E"/>\n'
        '  </g>\n'
        '  <text x="90" y="60" font-family="Inter, -apple-system, BlinkMacSystemFont, \'Segoe UI\', '
        f'Roboto, Helvetica, Arial, sans-serif" font-size="54" font-weight="800" letter-spacing="-1.6" '
        f'fill="{text_main}">Nav<tspan fill="{text_accent}">Craft</tspan></text>\n'
        '</svg>\n'
    )


def overview(*, english=False):
    """Wide-screen horizontal 6-package layered architecture diagram."""
    font = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, " + FONT
    mono = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    if english:
        t = {
            'aria': 'NavCraft 6-Package Layered Architecture',
            'top': 'navcraft_bringup (mode:=navigation | slam | tracking)  ·  navcraft_interfaces (shared .msg / .srv / .action)',
            'c1_tag': 'L4 · Mission & Eval',
            'c1_l1': 'Bounded Sequence FSM',
            'c1_l2': '6-Stop Route · Pause/Cancel',
            'c1_l3': 'CSV / JSON Evaluator',
            'c2_tag': 'L3 · Autonomy (1 Mode)',
            'c2_l1': 'navigation: AMCL + Nav2',
            'c2_l2': 'slam: Toolbox / Carto',
            'c2_l3': 'tracking: PP / Stanley',
            'c3_tag': 'L2 · Fail-Closed Safety Gate',
            'c3_l1': 'Single cmd_vel_safety_gate',
            'c3_l2': 'steady_clock · /emergency_stop',
            'c3_l3': 'twist_mux · fault_supervisor',
            'c3_pill': 'Unique /cmd_vel · ±0.5 m/s',
            'c4_tag': 'L1 · Platform HAL',
            'c4_l1': 'Gazebo + RGB-D + EKF',
            'c4_l2': 'Lidar / IMU Adapters',
            'c4_l3': 'ChassisBackend + ros2_control',
            'bypass_state': '/execution_state (RUNNING gate)',
            'feedback': 'Closed-Loop Feedback: /scan · /camera/scan · /imu/data · /odom · /tf',
        }
    else:
        t = {
            'aria': 'NavCraft 6 包单向分层架构',
            'top': 'navcraft_bringup（三模式互斥编排） · navcraft_interfaces（公共 .msg / .srv / .action 契约）',
            'c1_tag': 'L4 · 任务与评估',
            'c1_l1': '单线程有限航点状态机',
            'c1_l2': '六站路线 · 暂停 / 恢复 / 取消',
            'c1_l3': '跟踪误差评估（CSV / JSON）',
            'c2_tag': 'L3 · 自主算法（三选一）',
            'c2_l1': 'navigation：AMCL + Nav2',
            'c2_l2': 'slam：Toolbox / Cartographer',
            'c2_l3': 'tracking：Pure Pursuit / Stanley',
            'c3_tag': 'L2 · 统一故障安全门控',
            'c3_l1': '唯一 cmd_vel_safety_gate',
            'c3_l2': 'steady_clock · 统一 /emergency_stop',
            'c3_l3': 'twist_mux · 故障监督联动',
            'c3_pill': '唯一 /cmd_vel · ±0.5 m/s',
            'c4_tag': 'L1 · 平台与硬件抽象层',
            'c4_l1': 'Gazebo + RGB-D 深度 + EKF',
            'c4_l2': '激光 / IMU 传感器规范化',
            'c4_l3': 'ChassisBackend + ros2_control',
            'bypass_state': '/execution_state（仅 RUNNING 放行）',
            'feedback': '闭环观测反馈：/scan · /camera/scan · /imu/data · /odom · /tf',
        }

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 356" width="960" height="356" role="img" aria-label="{escape(t['aria'])}">
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#475569"/>
    </marker>
    <marker id="arrGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#16A34A"/>
    </marker>
    <marker id="arrOrange" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#EA580C"/>
    </marker>
  </defs>

  <rect x="1" y="1" width="958" height="354" rx="12" fill="#FFFFFF" stroke="#E2E8F0" stroke-width="1.5"/>

  <!-- Top Orchestration & Contract Banner -->
  <rect x="20" y="16" width="920" height="32" rx="16" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="1.2"/>
  <text x="480" y="37" text-anchor="middle" font-family="{font}" font-size="13" font-weight="700" fill="#334155">{escape(t['top'])}</text>

  <!-- Top bypass arrow: navcraft_mission -> navcraft_control (/execution_state) -->
  <path d="M 122 104 L 122 72 L 594 72 L 594 98" fill="none" stroke="#16A34A" stroke-width="1.8" stroke-dasharray="6 4" marker-end="url(#arrGreen)"/>
  <rect x="256" y="59" width="214" height="24" rx="12" fill="#F0FDF4" stroke="#86EFAC" stroke-width="1"/>
  <text x="363" y="75" text-anchor="middle" font-family="{font}" font-size="11.5" font-weight="700" fill="#15803D">{escape(t['bypass_state'])}</text>

  <!-- Block 1: navcraft_mission -->
  <g transform="translate(20, 104)">
    <rect x="0" y="0" width="204" height="176" rx="10" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.6"/>
    <text x="102" y="24" text-anchor="middle" font-family="{font}" font-size="11.5" font-weight="700" fill="#64748B">{escape(t['c1_tag'])}</text>
    <text x="102" y="48" text-anchor="middle" font-family="{mono}" font-size="14.5" font-weight="700" fill="#0F172A">navcraft_mission</text>
    <line x1="16" y1="60" x2="188" y2="60" stroke="#E2E8F0" stroke-width="1.2"/>
    <text x="102" y="88" text-anchor="middle" font-family="{font}" font-size="13" font-weight="600" fill="#334155">{escape(t['c1_l1'])}</text>
    <text x="102" y="116" text-anchor="middle" font-family="{font}" font-size="12.5" fill="#475569">{escape(t['c1_l2'])}</text>
    <text x="102" y="144" text-anchor="middle" font-family="{font}" font-size="12.5" fill="#475569">{escape(t['c1_l3'])}</text>
  </g>

  <!-- Arrow 1 -> 2 -->
  <line x1="224" y1="192" x2="250" y2="192" stroke="#475569" stroke-width="2.1" marker-end="url(#arr)"/>

  <!-- Block 2: navcraft_autonomy -->
  <g transform="translate(256, 104)">
    <rect x="0" y="0" width="212" height="176" rx="10" fill="#FFFFFF" stroke="#0284C7" stroke-width="1.7"/>
    <text x="106" y="24" text-anchor="middle" font-family="{font}" font-size="11.5" font-weight="700" fill="#0369A1">{escape(t['c2_tag'])}</text>
    <text x="106" y="48" text-anchor="middle" font-family="{mono}" font-size="14.5" font-weight="700" fill="#0F172A">navcraft_autonomy</text>
    <line x1="16" y1="60" x2="196" y2="60" stroke="#E2E8F0" stroke-width="1.2"/>
    <text x="106" y="88" text-anchor="middle" font-family="{font}" font-size="12.8" font-weight="700" fill="#0369A1">{escape(t['c2_l1'])}</text>
    <text x="106" y="116" text-anchor="middle" font-family="{font}" font-size="12.5" fill="#334155">{escape(t['c2_l2'])}</text>
    <text x="106" y="144" text-anchor="middle" font-family="{font}" font-size="12.5" fill="#334155">{escape(t['c2_l3'])}</text>
  </g>

  <!-- Arrow 2 -> 3 -->
  <line x1="468" y1="192" x2="494" y2="192" stroke="#475569" stroke-width="2.1" marker-end="url(#arr)"/>

  <!-- Block 3: navcraft_control (Highlighted Unified Safety Gate) -->
  <g transform="translate(500, 104)">
    <rect x="0" y="0" width="218" height="176" rx="10" fill="#F0FDF4" stroke="#16A34A" stroke-width="1.9"/>
    <text x="109" y="24" text-anchor="middle" font-family="{font}" font-size="11.5" font-weight="700" fill="#15803D">{escape(t['c3_tag'])}</text>
    <text x="109" y="48" text-anchor="middle" font-family="{mono}" font-size="14.5" font-weight="700" fill="#14532D">navcraft_control</text>
    <line x1="16" y1="60" x2="202" y2="60" stroke="#BBF7D0" stroke-width="1.2"/>
    <text x="109" y="84" text-anchor="middle" font-family="{font}" font-size="12.5" font-weight="700" fill="#166534">{escape(t['c3_l1'])}</text>
    <text x="109" y="106" text-anchor="middle" font-family="{font}" font-size="11.8" font-weight="600" fill="#166534">{escape(t['c3_l2'])}</text>
    <text x="109" y="128" text-anchor="middle" font-family="{font}" font-size="11.8" fill="#15803D">{escape(t['c3_l3'])}</text>
    <rect x="16" y="140" width="186" height="24" rx="12" fill="#14532D"/>
    <text x="109" y="156" text-anchor="middle" font-family="{mono}" font-size="11.2" font-weight="700" fill="#DCFCE7">{escape(t['c3_pill'])}</text>
  </g>

  <!-- Arrow 3 -> 4 -->
  <line x1="718" y1="192" x2="744" y2="192" stroke="#16A34A" stroke-width="2.2" marker-end="url(#arrGreen)"/>

  <!-- Block 4: navcraft_platform -->
  <g transform="translate(750, 104)">
    <rect x="0" y="0" width="190" height="176" rx="10" fill="#F8FAFC" stroke="#475569" stroke-width="1.6"/>
    <text x="95" y="24" text-anchor="middle" font-family="{font}" font-size="11.5" font-weight="700" fill="#475569">{escape(t['c4_tag'])}</text>
    <text x="95" y="48" text-anchor="middle" font-family="{mono}" font-size="14" font-weight="700" fill="#0F172A">navcraft_platform</text>
    <line x1="14" y1="60" x2="176" y2="60" stroke="#E2E8F0" stroke-width="1.2"/>
    <text x="95" y="88" text-anchor="middle" font-family="{font}" font-size="12.5" font-weight="600" fill="#334155">{escape(t['c4_l1'])}</text>
    <text x="95" y="116" text-anchor="middle" font-family="{font}" font-size="12.3" fill="#475569">{escape(t['c4_l2'])}</text>
    <text x="95" y="144" text-anchor="middle" font-family="{font}" font-size="11.6" fill="#475569">{escape(t['c4_l3'])}</text>
  </g>

  <!-- Bottom Feedback Arrow: navcraft_platform -> navcraft_autonomy -->
  <path d="M 845 280 L 845 322 L 362 322 L 362 286" fill="none" stroke="#EA580C" stroke-width="2.0" stroke-dasharray="6 4" marker-end="url(#arrOrange)"/>
  <rect x="408" y="307" width="394" height="30" rx="15" fill="#FFF7ED" stroke="#FDBA74" stroke-width="1.2"/>
  <text x="605" y="327" text-anchor="middle" font-family="{font}" font-size="12.5" font-weight="700" fill="#C2410C">{escape(t['feedback'])}</text>
</svg>
'''


def warehouse():
    d=Diagram(1800,2680,'NavCraft · 仓库导航、绕障与独立验收',
              '激光、深度与融合里程计 → 定位与代价地图 → Nav2 规划控制 → 速度保护 → Gazebo；真值只用于测量')
    d.box(80,155,320,120,'放置实体障碍',['obstacle block / clear','或 test_warehouse.py 自动注入'])
    d.box(1250,155,460,120,'warehouse 命令',['mission.py → /navigate_sequence'])
    d.box(80,380,320,145,'激光与前向深度',['/scan · /camera/scan','实时检测障碍表面'])
    d.box(480,380,350,145,'轮速 + IMU → EKF',['/odom：控制用运动估计','odom → base_footprint：定位输入'])
    d.box(900,380,300,145,'静态仓库地图',['map_server → /map','由场景碰撞几何生成'])
    d.box(1250,380,460,145,'六站路线 warehouse_route.py',
          ['receiving → storage B → storage A','packing → dock 接近点 → home'])
    d.edge([(240,275),(240,380)])
    d.pill(240,330,'障碍观测')
    d.edge([(1480,275),(1480,380)])
    d.box(50,690,400,190,'全局 / 局部代价地图',
          ['静态层 + 障碍层 + 膨胀层','激光与深度扫描共同更新','全局 map 帧；局部 odom 滚动窗口'])
    d.box(520,690,400,190,'AMCL 定位',
          ['仅 /scan 匹配已有地图','经 TF 获取里程计运动','输出 map → odom'])
    d.box(1150,690,560,200,'航点执行器 navcraft_mission',
          ['顺序派发 · 有限重试 · 超时处理','暂停 / 恢复 / 取消 · 迟到回调收尾','下层结果未知 → FAULT，拒绝新任务'])
    d.edge([(200,525),(200,690)])
    d.edge([(300,525),(300,590),(560,590),(560,690)])
    d.edge([(655,525),(655,690)])
    d.edge([(1020,525),(1020,610),(840,610),(840,690)])
    d.edge([(1100,525),(1100,570),(400,570),(400,690)])
    d.edge([(1480,525),(1480,690)])
    d.group(380,1100,1050,545,'Nav2 导航：BT 调度、全局规划、路径跟随与恢复')
    d.box(430,1185,570,155,'全局规划 planner_server',
          ['NavFn：Dijkstra 搜索（use_astar=false）','全局代价地图 → 可行路径 /plan'])
    d.box(1080,1185,300,155,'BT 导航调度',['bt_navigator','NavigateToPose Action'])
    d.box(430,1430,570,160,'路径跟随 controller_server',
          ['Regulated Pure Pursuit · 20 Hz','/plan + /odom + TF + 局部代价地图','速度调节与碰撞检测，目标速度 0.35 m/s'])
    d.box(1080,1430,300,160,'恢复行为',['behavior_server','旋转 / 后退 / 等待'])
    d.edge([(250,880),(250,1260),(430,1260)])
    d.edge([(310,880),(310,1510),(430,1510)])
    d.edge([(720,880),(720,1100)])
    d.pill(720,985,'地图中的机器人位姿：map → odom + odom TF',20)
    d.edge([(1350,890),(1350,1070),(1230,1070),(1230,1185)])
    d.pill(1350,985,'/navigate_to_pose',20)
    d.edge([(1080,1260),(1000,1260)])
    d.edge([(1080,1310),(1040,1310),(1040,1385),(940,1385),(940,1430)])
    d.pill(1030,1385,'FollowPath',18)
    d.edge([(1230,1340),(1230,1430)])
    d.edge([(715,1340),(715,1430)])
    d.pill(715,1387,'/plan',21)
    # /odom is a separate message path into Nav2; AMCL's input is TF.
    d.edge([(480,450),(465,450),(465,1025),(350,1025),(350,1558),(430,1558)])
    d.pill(460,1025,'/odom',20)
    d.box(650,1745,650,105,'Nav2 速度 /nav2_cmd_vel',['路径跟随或恢复行为产生 Twist'])
    d.edge([(715,1590),(715,1680),(850,1680),(850,1745)])
    d.edge([(1230,1590),(1230,1680),(1120,1680),(1120,1745)])
    d.box(1470,1745,260,105,'统一急停',['/emergency_stop'])
    d.box(620,1970,850,195,'navcraft_control · 统一速度安全门',
          ['仅 RUNNING 放行；状态心跳与速度各自 < 300 ms','锁存急停 · 拒绝非有限值 · 限幅 ±0.5 m/s、±1.2 rad/s','暂停 / 取消 / FAULT / 超时 → 零速；解除急停需要新速度'])
    d.edge([(975,1850),(975,1970)])
    d.edge([(1600,1850),(1600,1915),(1410,1915),(1410,1970)])
    d.edge([(1610,890),(1610,1705),(1760,1705),(1760,1885),(1320,1885),(1320,1970)])
    d.pill(1610,1620,'/execution_state',20)
    d.box(620,2290,520,130,'Gazebo 差速机器人',['/cmd_vel → bridge → DiffDrive','运动产生轮速、IMU、激光与深度观测'])
    d.edge([(1045,2165),(1045,2230),(880,2230),(880,2290)])
    d.pill(1045,2230,'唯一最终输出 /cmd_vel',20)
    d.box(1280,2290,450,130,'Gazebo 世界位姿',['PosePublisher · 20 Hz','/model/mobile_robot/pose'])
    d.edge([(1140,2355),(1280,2355)])
    d.box(620,2500,1110,125,'独立验收 test_warehouse.py',
          ['测试专用桥接 /warehouse_ground_truth；绝不注入导航 /tf','六站 map / world 误差 < 0.35 m；障碍中心距离 > 0.40 m；完结零速'])
    d.edge([(1505,2420),(1505,2500)])
    d.box(65,2310,400,280,'观测与验收边界',
          ['/plan：全局路径','/lookahead_collision_arc：碰撞弧','odom 误差单独记录','世界位姿不反馈给导航','warehouse 不自动放置障碍'],small=True)
    d.edge([(620,2355),(550,2355),(550,2240),(25,2240),(25,450),(80,450)])
    d.pill(260,2240,'运动后重新感知',20)
    return d.svg()


def sensor_dataflow():
    d=Diagram(1800,2180,'NavCraft · 逐条传感器与运动反馈数据链',
              '每一行独立表示来源、桥接、处理和实际消费者；频率为配置值')
    for x,label in [(215,'Gazebo / 数据来源'),(635,'ROS 桥接'),(1060,'处理或输出'),(1560,'实际用途 / 边界')]:
        d.note(x,165,label,24)
    rows=[
        ('激光雷达 gpu_lidar',['10 Hz · 360 样本','约 ±π · 0.08–12 m'],
         'ros_gz_bridge',['/sim/scan','sensor_msgs/LaserScan'],
         'laser_filter_node',['规范帧与无效距离 / 角度','/scan · lidar_link'],
         '定位、代价地图与建图',['AMCL / Nav2 / 两套 SLAM','也供 RViz 与仿真检查']),
        ('IMU',['100 Hz','姿态、角速度、线加速度'],
         'ros_gz_bridge',['/sim/imu','sensor_msgs/Imu'],
         'imu_filter_node',['规范帧，补全未知角速度方差','/imu/data · imu_link'],
         '默认导航 EKF',['偏航角速度 + 轮式速度','/odom 与 odom TF']),
        ('RGB-D 相机',['15 Hz · 640×480','水平 FOV 1.2 rad'],
         'ros_gz_bridge',['深度图 + CameraInfo','RGB 预览 /sim/camera/image'],
         'depthimage_to_laserscan',['中心扫描带 → /camera/scan','平面扫描帧 camera_link'],
         'Nav2 障碍层',['前向深度与激光共同更新','全局 / 局部代价地图']),
        ('轮式里程计 DiffDrive',['轮半径 0.075 m','轮距 0.43 m'],
         'ros_gz_bridge',['/model/mobile_robot/odometry','nav_msgs/Odometry'],
         'gazebo_odom_tf_node',['导航 → /wheel/odom → EKF','建图 / 跟踪 → /odom 与 TF'],
         '运动估计与坐标反馈',['Nav2 / Cartographer / 独立跟踪','AMCL、SLAM Toolbox 经 TF 使用']),
        ('仿真时钟',['Gazebo simulation time','非墙钟 / 非到站真值'],
         'ros_gz_bridge',['/clock','rosgraph_msgs/Clock'],
         'ROS 仿真时间',['use_sim_time=true 的节点','消息时间戳与仿真同步'],
         '时间基准',['导航门的新鲜度检查','另用 steady_clock 单调时钟']),
        ('世界位姿 PosePublisher',['20 Hz · 模型 mobile_robot','世界 indoor_room'],
         '仅验收时额外桥接',['/model/mobile_robot/pose','gz.msgs.Pose_V → TFMessage'],
         '/warehouse_ground_truth',['test_warehouse.py 启动桥接','与导航 /tf 完全分离'],
         '独立世界坐标验收',['六站到站 / 绕障中心距离','同时记录 map 与 odom 差异']),
    ]
    for i,row in enumerate(rows):
        y=210+i*275
        d.group(30,y-15,1740,220,'')
        for j,x in enumerate([50,460,880,1370]):
            d.box(x,y+15,[330,350,380,380][j],175,row[j*2],row[j*2+1],small=True)
        for a,b in [(380,460),(810,880),(1260,1370)]:d.edge([(a,y+102),(b,y+102)])
    d.box(200,1930,1400,155,'可选硬件入口 · hardware_ekf.launch.py',
          ['/wheel/odom + /imu/data → robot_localization/ekf_node → /odom 与 odom TF',
           '启用时关闭原始底盘 odom / TF 发布；不能与 Gazebo odom 适配叠加'],optional=True)
    return d.svg()


def tf_ownership():
    d=Diagram(1800,1930,'NavCraft · TF 树与发布责任',
              'TF 是坐标关系；每条动态变换只保留一个发布路径，世界真值不进入这棵树')
    d.box(650,165,500,135,'map',['导航：AMCL','建图：SLAM Toolbox / Cartographer'])
    d.box(650,440,500,110,'odom',['连续里程计参考系'])
    d.edge([(900,300),(900,440)])
    d.pill(900,367,'map → odom：定位 / 建图二选一',20)
    d.box(650,690,500,110,'base_footprint',['底盘在地面上的投影坐标系'])
    d.edge([(900,550),(900,690)])
    d.pill(900,617,'导航：navigation_ekf · 建图 / 跟踪：gazebo_odom_tf_node',20)
    d.box(650,940,500,110,'base_link',['机器人实体参考系'])
    d.edge([(900,800),(900,940)])
    d.pill(900,867,'robot_state_publisher · 固定 z = 0.075 m',20)
    children=[
        (45,310,'lidar_link',['xyz=(0.18, 0, 0.27) m','固定安装 · /tf_static']),
        (395,310,'imu_link',['xyz=(0, 0, 0.22) m','固定安装 · /tf_static']),
        (745,310,'camera_link',['xyz=(0.28, 0, 0.20) m','子帧 camera_optical_frame']),
        (1095,310,'caster_wheel',['xyz=(-0.20, 0, -0.035) m','固定安装 · /tf_static']),
        (1445,310,'left / right_wheel',['可动轮关节 · /tf','当前 joint_states 供显示']),
    ]
    for x,w,title,lines in children:
        d.box(x,1260,w,155,title,lines,small=True)
        d.edge([(900,1050),(900,1160),(x+w/2,1160),(x+w/2,1260)])
    d.pill(900,1160,'robot_state_publisher + URDF',21)
    d.note(900,1485,'安装 xyz 相对 base_link；joint_state_publisher 未接入 Gazebo 真实轮关节反馈',22)
    d.box(60,1595,800,220,'可选底盘：替换 odom 发布责任',
          ['直接驱动：底盘节点提供 odom 与 TF','EKF：关闭驱动发布，由 EKF 独占 odom TF',
           'ros2_control：差速控制器负责 odom TF','三者均为独立入口，不与默认 Gazebo 同开'],optional=True)
    d.box(940,1595,800,220,'与导航 TF 分开的关系',
          ['独立跟踪只用 odom，无需 map → odom','PosePublisher → /warehouse_ground_truth 仅验收',
           '绝不把 Gazebo 世界位置灌入 /tf','轮式 odom 偏离需单独评价，不能以真值替换'],optional=True)
    return d.svg()


def outputs():
    return {'logo-light.svg': logo_svg(dark=False),
            'logo-dark.svg': logo_svg(dark=True),
            'architecture-overview.svg':overview(),
            'architecture-overview.en.svg':overview(english=True),
            'warehouse-navigation.svg':warehouse(),
            'sensor-dataflow.svg':sensor_dataflow(),
            'tf-ownership.svg':tf_ownership()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='fail on missing/stale generated SVGs')
    args=parser.parse_args()
    folder=ROOT/'docs/images'
    if not args.check: folder.mkdir(parents=True,exist_ok=True)
    stale=[]
    for name,content in outputs().items():
        path=folder/name
        if args.check:
            if not path.is_file() or path.read_text(encoding='utf-8')!=content: stale.append(name)
        else: path.write_text(content,encoding='utf-8')
    if stale:
        print('Missing/stale SVGs: '+', '.join(stale))
        return 1
    print('PASS: documentation SVGs '+('match source.' if args.check else 'generated.'))
    return 0


if __name__=='__main__':
    raise SystemExit(main())

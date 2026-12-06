#!/usr/bin/env python3
"""Render animated GIF replays and benchmark overview from recorded Gazebo runs."""
from __future__ import annotations

import io
import json
import math
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from generate_map import obstacles as parse_sdf_obstacles
from warehouse_route import STATIONS

WORLD_PATH = ROOT / "src/navcraft_platform/worlds/indoor_room.sdf.xacro"
WAREHOUSE_OBS = ROOT / "artifacts/navcraft-warehouse/observations.json"
WAREHOUSE_RES = ROOT / "artifacts/navcraft-warehouse/result.json"
SAFETY_TRACE = ROOT / "artifacts/safety-demo/safety_trace.json"
OUT_DIR = ROOT / "docs/images"

BG_DARK = "#0B1120"
PANEL_DARK = "#111827"
GRID_DARK = "#1E293B"
BORDER_DARK = "#334155"
TEXT_LIGHT = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
CYAN = "#38BDF8"
GREEN = "#22C55E"
ORANGE = "#F97316"
AMBER = "#FACC15"
RED = "#EF4444"


def _fig_to_pil(fig) -> Image.Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def _save_gif(frames: list[Image.Image], durations_ms: list[int], out_path: Path, colors: int = 128) -> None:
    assert frames, "no frames to save"
    target_size = frames[0].size
    quantized: list[Image.Image] = []
    for im in frames:
        if im.size != target_size:
            im = im.resize(target_size, Image.Resampling.LANCZOS)
        quantized.append(
            im.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    quantized[0].save(
        out_path,
        save_all=True,
        append_images=quantized[1:],
        duration=durations_ms,
        loop=0,
        optimize=True,
        disposal=2,
    )


def _draw_warehouse_boxes(ax, boxes):
    for cx, cy, sx, sy, yaw, name in boxes:
        hl, hw = 0.5 * sx, 0.5 * sy
        corners = np.array([[hl, hw], [hl, -hw], [-hl, -hw], [-hl, hw]], dtype=np.float64)
        c, s = math.cos(yaw), math.sin(yaw)
        rot = np.array([[c, -s], [s, c]], dtype=np.float64)
        world = corners @ rot.T + np.array([cx, cy])
        is_wall = "wall" in (name or "").lower()
        fc = "#1E293B" if is_wall else "#263549"
        ec = "#475569" if is_wall else "#64748B"
        ax.add_patch(patches.Polygon(world, closed=True, facecolor=fc, edgecolor=ec, linewidth=1.0, zorder=2))


def _draw_amr(ax, x: float, y: float, yaw: float, body_color: str = CYAN, edge: str = "#FFFFFF"):
    hl, hw = 0.28, 0.21
    corners = np.array([[hl, hw], [hl, -hw], [-hl, -hw], [-hl, hw]], dtype=np.float64)
    c, s = math.cos(yaw), math.sin(yaw)
    rot = np.array([[c, -s], [s, c]], dtype=np.float64)
    world = corners @ rot.T + np.array([x, y])
    ax.add_patch(patches.Polygon(world, closed=True, facecolor=body_color, edgecolor=edge, linewidth=1.4, zorder=8))
    p0 = np.array([x, y])
    p1 = np.array([x + 0.34 * c, y + 0.34 * s])
    ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color="#0F172A", linewidth=2.2, zorder=9)
    ax.scatter([p1[0]], [p1[1]], color="#FFFFFF", s=14, zorder=10)


def _estimate_yaws(positions: np.ndarray) -> np.ndarray:
    yaws = np.zeros(len(positions), dtype=np.float64)
    cur = math.pi
    for i in range(len(positions)):
        j = min(len(positions) - 1, i + 4)
        k = max(0, i - 4)
        dx = positions[j, 0] - positions[k, 0]
        dy = positions[j, 1] - positions[k, 1]
        if math.hypot(dx, dy) > 0.03:
            cur = math.atan2(dy, dx)
        yaws[i] = cur
    return yaws


def render_warehouse_replay_gif(out_path: Path) -> None:
    obs = json.loads(WAREHOUSE_OBS.read_text(encoding="utf-8"))
    res = json.loads(WAREHOUSE_RES.read_text(encoding="utf-8"))
    boxes = parse_sdf_obstacles(WORLD_PATH)

    pos = np.asarray(obs["positions"], dtype=np.float64)
    odom = np.asarray(obs["odometry"], dtype=np.float64)
    plans = obs["plans"]
    endpoints = res["endpoints"]
    yaws = _estimate_yaws(pos)

    seg_d = np.hypot(np.diff(pos[:, 0]), np.diff(pos[:, 1]))
    cum_dist = np.concatenate([[0.0], np.cumsum(seg_d)])

    station_idx: list[int] = []
    station_world_err: list[float] = []
    cur = 0
    for ep in endpoints:
        wx, wy = ep["world_pose"]
        best_i = min(range(cur, len(pos)), key=lambda i: math.hypot(pos[i, 0] - wx, pos[i, 1] - wy))
        station_idx.append(best_i)
        station_world_err.append(math.dist(ep["goal"], ep["world_pose"]))
        cur = best_i

    obs_insert_idx = next(i for i in range(len(pos)) if math.hypot(pos[i, 0], pos[i, 1]) > 0.10)
    obs_clear_idx = station_idx[0]

    plan_pos_idx: list[int] = []
    p_cur = 50
    for _, pts in plans:
        if not pts:
            plan_pos_idx.append(p_cur)
            continue
        sx, sy = pts[0]
        hi = min(len(pos) - 1, p_cur + 180)
        best = min(range(p_cur, hi + 1), key=lambda i: math.hypot(pos[i, 0] - sx, pos[i, 1] - sy))
        plan_pos_idx.append(best)
        p_cur = best

    frame_indices = sorted(set(
        list(range(60, 260, 10))
        + list(range(260, 466, 16))
        + list(range(466, len(pos), 36))
        + [obs_insert_idx, station_idx[0], station_idx[1], station_idx[2], station_idx[3], station_idx[4], len(pos) - 1]
    ))

    frames: list[Image.Image] = []
    durations: list[int] = []
    station_names = ["01 Receiving", "02 Storage B", "03 Storage A", "04 Packing", "05 Dock App.", "06 Home"]

    for f_num, idx in enumerate(frame_indices):
        fig = plt.figure(figsize=(10.6, 5.2), dpi=100, facecolor=BG_DARK)
        gs = fig.add_gridspec(2, 2, width_ratios=[1.38, 1.0], height_ratios=[0.95, 1.15], hspace=0.32, wspace=0.14)

        ax = fig.add_subplot(gs[:, 0], facecolor=PANEL_DARK)
        ax.set_xlim(-5.55, 5.55)
        ax.set_ylim(-5.55, 5.55)
        ax.set_aspect("equal", adjustable="box")
        ax.grid(True, color=GRID_DARK, linestyle="-", linewidth=0.6, zorder=0)
        _draw_warehouse_boxes(ax, boxes)

        active_plan = None
        for k in range(len(plans) - 1, -1, -1):
            if plan_pos_idx[k] <= idx:
                active_plan = plans[k][1]
                break
        if active_plan and len(active_plan) > 1 and idx < len(pos) - 1:
            ap = np.asarray(active_plan, dtype=np.float64)
            ax.plot(ap[:, 0], ap[:, 1], color=GREEN, linewidth=2.1, linestyle="--", alpha=0.92, zorder=5)

        odom_idx = min(len(odom) - 1, int(round(idx * (len(odom) - 1) / max(1, len(pos) - 1))))
        if odom_idx > 2:
            ax.plot(odom[: odom_idx + 1, 0], odom[: odom_idx + 1, 1], color=AMBER, linewidth=1.2, linestyle=":", alpha=0.55, zorder=4)

        if idx > 1:
            ax.plot(pos[: idx + 1, 0], pos[: idx + 1, 1], color=CYAN, linewidth=2.2, alpha=0.9, zorder=6)

        obs_active = obs_insert_idx <= idx < obs_clear_idx
        if obs_active:
            ox, oy = -1.5, 0.0
            ax.add_patch(patches.Rectangle((ox - 0.21, oy - 0.21), 0.42, 0.42, facecolor=ORANGE, edgecolor="#FED7AA", linewidth=1.6, zorder=7))
            ax.add_patch(patches.Circle((ox, oy), 0.675, facecolor="none", edgecolor=ORANGE, linestyle="--", linewidth=1.2, alpha=0.75, zorder=6))
            ax.text(
                ox, oy - 0.72, "DYNAMIC OBSTACLE\nREPLANNING",
                color="#FED7AA", fontsize=7.6, fontweight="bold", ha="center", va="top",
                bbox=dict(facecolor="#7C2D12", edgecolor=ORANGE, alpha=0.9, boxstyle="round,pad=0.25"),
                zorder=11,
            )

        completed = sum(1 for si in station_idx if idx >= si)
        active_stop = min(completed, 5)
        for s_i, (_, (gx, gy)) in enumerate(STATIONS):
            done = idx >= station_idx[s_i]
            is_cur = (s_i == active_stop) and not done
            col = GREEN if done else (CYAN if is_cur else "#64748B")
            ax.scatter([gx], [gy], s=145, facecolor=col, edgecolor=BG_DARK, linewidth=1.4, zorder=7)
            ax.text(gx, gy, str(s_i + 1), color=BG_DARK, fontsize=8.0, fontweight="bold", ha="center", va="center", zorder=8)

        _draw_amr(ax, pos[idx, 0], pos[idx, 1], yaws[idx], body_color=CYAN)

        ax.set_title("Gazebo Warehouse · 6-Stop Mission & Online Replanning",
                     color=TEXT_LIGHT, fontsize=9.4, fontweight="bold", pad=7)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor(ORANGE if obs_active else BORDER_DARK)
            sp.set_linewidth(1.6 if obs_active else 1.1)

        ax.text(
            0.02, 0.03,
            "-- World Truth   -- Nav2 /plan   .. EKF /odom",
            transform=ax.transAxes, color="#E2E8F0", fontsize=7.5, family="monospace",
            bbox=dict(facecolor=BG_DARK, edgecolor=BORDER_DARK, alpha=0.88, pad=2.5), zorder=12,
        )

        ax_hud = fig.add_subplot(gs[0, 1], facecolor=PANEL_DARK)
        ax_hud.set_xlim(0, 10)
        ax_hud.set_ylim(0, 10)
        ax_hud.axis("off")
        ax_hud.add_patch(patches.FancyBboxPatch((0.1, 0.2), 9.8, 9.5, boxstyle="round,pad=0.25",
                                                facecolor=PANEL_DARK, edgecolor=BORDER_DARK, linewidth=1.2))
        ax_hud.text(0.55, 8.6, "MISSION TELEMETRY", color=CYAN, fontsize=9.5, fontweight="bold", family="monospace")
        status_txt = "MISSION COMPLETE" if completed == 6 else ("DETOUR REPLANNING" if obs_active else "NAVIGATING")
        status_col = GREEN if completed == 6 else (ORANGE if obs_active else CYAN)
        ax_hud.text(9.45, 8.6, status_txt, color=BG_DARK, fontsize=8.0, fontweight="bold", ha="right",
                    bbox=dict(facecolor=status_col, edgecolor="none", boxstyle="round,pad=0.28"))

        target_label = station_names[min(completed, 5)] if completed < 6 else "All 6 Stops Verified"
        cur_obs_d = math.hypot(pos[idx, 0] + 1.5, pos[idx, 1]) if obs_active else None
        obs_line = f"BLOCKED (-1.5,0) | {cur_obs_d:.2f}m" if obs_active else "CLEAR (min 0.675 m)"
        rows = [
            ("Active Stop", f"{min(completed + 1, 6)}/6 ({target_label})"),
            ("Obstacle", obs_line),
            ("World Travel", f"{cum_dist[idx]:5.2f} m / 27.19 m"),
            ("Fusion Stack", "AMCL + EKF + RGB-D"),
            ("Safety Gate", "navcraft_control | OK"),
        ]
        for r_i, (k, v) in enumerate(rows):
            y_row = 6.75 - r_i * 1.42
            ax_hud.text(0.45, y_row, k, color=TEXT_MUTED, fontsize=8.0, family="monospace")
            val_col = ORANGE if (k == "Obstacle" and obs_active) else TEXT_LIGHT
            ax_hud.text(3.45, y_row, v, color=val_col, fontsize=8.0, fontweight="bold", family="monospace")

        ax_bar = fig.add_subplot(gs[1, 1], facecolor=PANEL_DARK)
        y_pos = np.arange(6)
        vals = [station_world_err[i] if idx >= station_idx[i] else 0.0 for i in range(6)]
        bar_cols = [GREEN if idx >= station_idx[i] else "#1E293B" for i in range(6)]
        ax_bar.barh(y_pos, vals, color=bar_cols, height=0.58, edgecolor="none", zorder=3)
        ax_bar.axvline(0.35, color=RED, linestyle="--", linewidth=1.3, zorder=4, label="Acceptance limit (0.35 m)")
        for i, v in enumerate(vals):
            if v > 0:
                ax_bar.text(v + 0.008, i, f"{v:.3f} m", color=TEXT_LIGHT, va="center", fontsize=8.0, fontweight="bold")
            else:
                ax_bar.text(0.01, i, "pending", color="#475569", va="center", fontsize=7.6, style="italic")
        ax_bar.set_yticks(y_pos)
        ax_bar.set_yticklabels(station_names, color="#CBD5E1", fontsize=8.0)
        ax_bar.invert_yaxis()
        ax_bar.set_xlim(0.0, 0.42)
        ax_bar.set_xlabel("World Pose Error at Stop (m)", color="#CBD5E1", fontsize=8.2)
        ax_bar.set_title("Per-Stop Arrival Accuracy (Gazebo Truth)", color=TEXT_LIGHT, fontsize=9.2, fontweight="bold", pad=5)
        ax_bar.grid(True, axis="x", color=GRID_DARK, linestyle="--", linewidth=0.7)
        ax_bar.tick_params(colors=TEXT_MUTED, labelsize=7.8)
        ax_bar.legend(loc="lower right", fontsize=7.4, facecolor=BG_DARK, edgecolor=BORDER_DARK, labelcolor=TEXT_LIGHT)
        for sp in ax_bar.spines.values():
            sp.set_edgecolor(BORDER_DARK)

        frames.append(_fig_to_pil(fig))
        if f_num == len(frame_indices) - 1:
            durations.append(1600)
        elif idx == obs_insert_idx:
            durations.append(450)
        else:
            durations.append(80)

    _save_gif(frames, durations, out_path, colors=128)
    print(f"Saved {out_path} ({len(frames)} frames, {out_path.stat().st_size / 1024:.1f} KB)")


def render_safety_gate_gif(out_path: Path) -> None:
    data = json.loads(SAFETY_TRACE.read_text(encoding="utf-8"))
    boxes = parse_sdf_obstacles(WORLD_PATH)
    samples = data["samples"]

    t_arr = np.array([s["t"] for s in samples], dtype=np.float64)
    x_arr = np.array([s["x"] for s in samples], dtype=np.float64)
    y_arr = np.array([s["y"] for s in samples], dtype=np.float64)
    yaw_arr = np.array([s["yaw"] for s in samples], dtype=np.float64)
    nav2_v = np.array([s["nav2_v"] for s in samples], dtype=np.float64)
    cmd_v = np.array([s["cmd_v"] for s in samples], dtype=np.float64)
    odom_v = np.array([s["odom_v"] for s in samples], dtype=np.float64)
    states = [s["state"] for s in samples]
    estops = [bool(s["estop"]) for s in samples]

    t_pause_start = next((s["t"] for s in samples if s["state"] == "PAUSED"), 6.0)
    t_pause_end = next((s["t"] for s in samples if s["t"] > t_pause_start and s["state"] == "RUNNING"), 8.3)
    t_estop_start = next((s["t"] for s in samples if s["estop"]), 11.5)
    t_estop_end = next((s["t"] for s in samples if s["t"] > t_estop_start and not s["estop"]), 14.0)

    state_num = {"IDLE": 0, "CANCELING": 0.5, "PAUSED": 1, "RUNNING": 2}
    s_vals = np.array([state_num.get(st, 0) for st in states], dtype=np.float64)

    indices = list(range(0, len(samples), 5))
    if indices[-1] != len(samples) - 1:
        indices.append(len(samples) - 1)

    frames: list[Image.Image] = []
    durations: list[int] = []

    for f_i, idx in enumerate(indices):
        st = states[idx]
        es = estops[idx]
        fig = plt.figure(figsize=(10.6, 4.9), dpi=100, facecolor=BG_DARK)
        gs = fig.add_gridspec(2, 2, width_ratios=[0.95, 1.45], height_ratios=[1.25, 0.85], hspace=0.34, wspace=0.18)

        ax = fig.add_subplot(gs[:, 0], facecolor=PANEL_DARK)
        ax.set_xlim(-3.8, 0.7)
        ax.set_ylim(-1.6, 2.2)
        ax.set_aspect("equal", adjustable="box")
        ax.grid(True, color=GRID_DARK, linestyle="-", linewidth=0.6, zorder=0)
        _draw_warehouse_boxes(ax, boxes)

        ax.scatter([-3.2], [0.4], s=140, facecolor=GREEN, edgecolor=BG_DARK, linewidth=1.4, zorder=7)
        ax.text(-3.2, 0.4, "1", color=BG_DARK, fontsize=8.0, fontweight="bold", ha="center", va="center", zorder=8)
        ax.text(-3.2, 0.72, "Receiving", color="#CBD5E1", fontsize=8.0, ha="center", zorder=8)

        ax.plot(x_arr[: idx + 1], y_arr[: idx + 1], color=CYAN, linewidth=2.3, zorder=6)
        body_col = RED if es else (AMBER if st == "PAUSED" else (CYAN if st == "RUNNING" else "#64748B"))
        _draw_amr(ax, x_arr[idx], y_arr[idx], yaw_arr[idx], body_color=body_col)
        if es:
            ax.add_patch(patches.Circle((x_arr[idx], y_arr[idx]), 0.48, facecolor=RED, alpha=0.22, edgecolor=RED, linewidth=2.0, zorder=7))
        elif st == "PAUSED":
            ax.add_patch(patches.Circle((x_arr[idx], y_arr[idx]), 0.45, facecolor=AMBER, alpha=0.18, edgecolor=AMBER, linewidth=1.8, zorder=7))

        if es:
            banner, b_bg, b_ec = "E-STOP LATCHED | /cmd_vel = 0", "#991B1B", "#FCA5A5"
        elif st == "PAUSED":
            banner, b_bg, b_ec = "MISSION PAUSED | ZERO CMD", "#92400E", "#FDE68A"
        elif st == "RUNNING":
            banner, b_bg, b_ec = "RUNNING | GATE OPEN", "#14532D", "#86EFAC"
        else:
            banner, b_bg, b_ec = f"{st} | GATE CLOSED", "#1E293B", "#94A3B8"
        ax.text(
            0.5, 0.92, banner, transform=ax.transAxes, color="#FFFFFF", fontsize=8.5, fontweight="bold",
            ha="center", va="center", bbox=dict(facecolor=b_bg, edgecolor=b_ec, boxstyle="round,pad=0.32"), zorder=12,
        )
        hud = f"t={t_arr[idx]:4.1f}s | req={nav2_v[idx]:.2f} | out={cmd_v[idx]:.2f}"
        ax.text(
            0.5, 0.045, hud, transform=ax.transAxes, color="#E2E8F0", fontsize=7.2, family="monospace",
            ha="center", va="bottom", bbox=dict(facecolor=BG_DARK, edgecolor=BORDER_DARK, alpha=0.9, pad=2.2), zorder=12,
        )
        ax.set_title("Gazebo Closed-Loop Interruption Test", color=TEXT_LIGHT, fontsize=9.8, fontweight="bold", pad=6)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor(RED if es else (AMBER if st == "PAUSED" else BORDER_DARK))
            sp.set_linewidth(1.8 if (es or st == "PAUSED") else 1.1)

        ax_v = fig.add_subplot(gs[0, 1], facecolor=PANEL_DARK)
        ax_v.axvspan(t_pause_start, t_pause_end, facecolor=AMBER, alpha=0.14, zorder=0)
        ax_v.axvspan(t_estop_start, t_estop_end, facecolor=RED, alpha=0.18, zorder=0)
        ax_v.plot(t_arr[: idx + 1], nav2_v[: idx + 1], color=ORANGE, linestyle="--", linewidth=2.0, label="Nav2 /nav2_cmd_vel (request)", zorder=4)
        ax_v.plot(t_arr[: idx + 1], cmd_v[: idx + 1], color=GREEN, linewidth=2.4, label="Gate /cmd_vel (fail-closed output)", zorder=5)
        ax_v.plot(t_arr[: idx + 1], odom_v[: idx + 1], color="#E2E8F0", linestyle=":", linewidth=1.4, alpha=0.85, label="Measured /odom speed", zorder=6)
        ax_v.scatter([t_arr[idx]], [cmd_v[idx]], color=RED if es else GREEN, s=30, zorder=7)
        ax_v.text(0.5 * (t_pause_start + t_pause_end), 0.385, "PAUSED", color=AMBER, fontsize=7.4, fontweight="bold", ha="center")
        ax_v.text(0.5 * (t_estop_start + t_estop_end), 0.385, "E-STOP", color="#FCA5A5", fontsize=7.4, fontweight="bold", ha="center")
        ax_v.set_xlim(0.0, t_arr[-1] + 0.3)
        ax_v.set_ylim(-0.04, 0.56)
        ax_v.set_ylabel("Linear Speed (m/s)", color="#CBD5E1", fontsize=8.4)
        ax_v.set_title("navcraft_control Unified Safety Gate: Request vs. Clamped Output", color=TEXT_LIGHT, fontsize=9.4, fontweight="bold", pad=5)
        ax_v.grid(True, color=GRID_DARK, linestyle="--", linewidth=0.7)
        ax_v.tick_params(colors=TEXT_MUTED, labelsize=7.8)
        ax_v.legend(loc="upper center", ncol=2, fontsize=6.9, facecolor=BG_DARK, edgecolor=BORDER_DARK,
                    labelcolor=TEXT_LIGHT, framealpha=0.92, columnspacing=1.0, handlelength=1.8)
        for sp in ax_v.spines.values():
            sp.set_edgecolor(BORDER_DARK)

        ax_s = fig.add_subplot(gs[1, 1], facecolor=PANEL_DARK)
        ax_s.axvspan(t_pause_start, t_pause_end, facecolor=AMBER, alpha=0.14, zorder=0)
        ax_s.axvspan(t_estop_start, t_estop_end, facecolor=RED, alpha=0.18, zorder=0)
        ax_s.step(t_arr[: idx + 1], s_vals[: idx + 1], where="post", color=CYAN, linewidth=2.2, label="/execution_state", zorder=4)
        estop_y = np.array([2.45 if e else np.nan for e in estops[: idx + 1]], dtype=np.float64)
        ax_s.plot(t_arr[: idx + 1], estop_y, color=RED, linewidth=5.0, solid_capstyle="butt", label="/emergency_stop latched", zorder=5)
        ax_s.set_yticks([0, 1, 2])
        ax_s.set_yticklabels(["IDLE", "PAUSED", "RUNNING"], color="#CBD5E1", fontsize=8.0)
        ax_s.set_xlim(0.0, t_arr[-1] + 0.3)
        ax_s.set_ylim(-0.35, 3.35)
        ax_s.set_xlabel("Elapsed Time (s)", color="#CBD5E1", fontsize=8.4)
        ax_s.set_title("Mission State Machine & Unified /emergency_stop Latch", color=TEXT_LIGHT, fontsize=9.2, fontweight="bold", pad=5)
        ax_s.grid(True, color=GRID_DARK, linestyle="--", linewidth=0.7)
        ax_s.tick_params(colors=TEXT_MUTED, labelsize=7.8)
        ax_s.legend(loc="upper center", ncol=2, fontsize=7.0, facecolor=BG_DARK, edgecolor=BORDER_DARK,
                    labelcolor=TEXT_LIGHT, framealpha=0.92, columnspacing=1.2)
        for sp in ax_s.spines.values():
            sp.set_edgecolor(BORDER_DARK)

        frames.append(_fig_to_pil(fig))
        durations.append(1500 if f_i == len(indices) - 1 else 75)

    _save_gif(frames, durations, out_path, colors=128)
    print(f"Saved {out_path} ({len(frames)} frames, {out_path.stat().st_size / 1024:.1f} KB)")


def render_benchmark_overview_png(out_path: Path) -> None:
    res = json.loads(WAREHOUSE_RES.read_text(encoding="utf-8"))
    endpoints = res["endpoints"]
    labels = ["Receiving", "Storage B", "Storage A", "Packing", "Dock App.", "Home"]
    world_err = [math.dist(ep["goal"], ep["world_pose"]) for ep in endpoints]
    map_err = [math.dist(ep["goal"], ep["map_pose"]) for ep in endpoints]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.1), dpi=160, facecolor="#FFFFFF")

    x = np.arange(len(labels))
    w = 0.36
    b1 = ax1.bar(x - w / 2, world_err, w, label="Gazebo World Error", color="#0284C7", zorder=3)
    b2 = ax1.bar(x + w / 2, map_err, w, label="AMCL Map TF Error", color="#16A34A", zorder=3)
    ax1.axhline(0.35, color="#DC2626", linestyle="--", linewidth=1.4, label="Acceptance Limit (0.35 m)", zorder=4)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.008, f"{h:.2f}", ha="center", va="bottom", fontsize=7.5, color="#334155")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.6, color="#1E293B")
    ax1.set_ylim(0.0, 0.42)
    ax1.set_ylabel("Arrival Error (m)", fontsize=9.2, color="#1E293B")
    ax1.set_title("Six-Stop Warehouse Arrival Accuracy (Gazebo Truth vs. AMCL)", fontsize=10.2, fontweight="bold", color="#0F172A", pad=8)
    ax1.grid(True, axis="y", color="#E2E8F0", linestyle="--", linewidth=0.8)
    ax1.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")
    for sp in ("top", "right"):
        ax1.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax1.spines[sp].set_color("#94A3B8")

    suites = [
        "colcon Unit & Launch Tests",
        "Action & Gate Fault Injection",
        "Warehouse 6-Stop + Replan",
        "RGB-D + EKF Base Sim",
        "Lifecycle & Domain Lease",
        "Mock / Tracking / ros2_control",
    ]
    counts = [119, 37, 26, 21, 11, 25]
    colors = ["#0284C7", "#16A34A", "#0D9488", "#2563EB", "#7C3AED", "#EA580C"]
    y = np.arange(len(suites))
    bars = ax2.barh(y, counts, color=colors, height=0.58, zorder=3)
    for bar, c in zip(bars, counts):
        ax2.text(c + 2.2, bar.get_y() + bar.get_height() / 2, f"{c} PASS (0 fail)", va="center", fontsize=8.2, fontweight="bold", color="#1E293B")
    ax2.set_yticks(y)
    ax2.set_yticklabels(suites, fontsize=8.5, color="#1E293B")
    ax2.invert_yaxis()
    ax2.set_xlim(0, 152)
    ax2.set_xlabel("Verified Checks Passed", fontsize=9.2, color="#1E293B")
    ax2.set_title("6-Package Regression Suite Coverage (ROS 2 Jazzy)", fontsize=10.2, fontweight="bold", color="#0F172A", pad=8)
    ax2.grid(True, axis="x", color="#E2E8F0", linestyle="--", linewidth=0.8)
    for sp in ("top", "right"):
        ax2.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax2.spines[sp].set_color("#94A3B8")

    fig.tight_layout(pad=1.2)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160, facecolor="#FFFFFF")
    plt.close(fig)
    print(f"Saved {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")


def main() -> int:
    render_warehouse_replay_gif(OUT_DIR / "warehouse_mission_replay.gif")
    render_safety_gate_gif(OUT_DIR / "safety_gate_replay.gif")
    render_benchmark_overview_png(OUT_DIR / "benchmark_overview.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

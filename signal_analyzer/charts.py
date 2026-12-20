"""Custom interactive vector Tk Canvas visualizations for SignalScope."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from .analytics import AnalysisReport, ChannelStat, TimelinePoint
from .models import CHANNEL_LABELS, INITIATOR_LABELS, PLAN_OUTCOME_LABELS, WARMTH_LABELS
from .theme import Fonts, PALETTE, WARMTH_COLORS, score_color


class TimelineChart(tk.Canvas):
    """Interactive Warmth & Clarity timeline with rolling trendline, whiplash bands & tooltips."""

    def __init__(
        self,
        parent: tk.Misc,
        on_point_click: Optional[Callable[[int], None]] = None,
        height: int = 270,
    ) -> None:
        super().__init__(
            parent,
            height=height,
            bg=PALETTE["bg_card"],
            highlightthickness=0,
            bd=0,
        )
        self._points: list[TimelinePoint] = []
        self._coords: list[tuple[float, float, TimelinePoint]] = []
        self._on_point_click = on_point_click
        self._hovered_idx: Optional[int] = None
        self._resize_job: Optional[str] = None

        self.bind("<Configure>", self._schedule_redraw)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def set_data(self, points: list[TimelinePoint]) -> None:
        self._points = points
        self._hovered_idx = None
        self.redraw()

    def _schedule_redraw(self, _event=None) -> None:
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(30, self.redraw)

    def redraw(self) -> None:
        self._resize_job = None
        self.delete("all")
        self._coords = []

        w = max(self.winfo_width(), 420)
        h = max(self.winfo_height(), 230)

        if not self._points:
            self.create_text(
                w / 2,
                h / 2,
                text="Log interactions to visualize warmth swings, clarity, and hot-and-cold patterns",
                fill=PALETTE["text_muted"],
                font=Fonts.body(),
            )
            return

        pad_l, pad_r, pad_t, pad_b = 62, 24, 34, 42
        plot_w = max(60, w - pad_l - pad_r)
        plot_h = max(60, h - pad_t - pad_b)

        def y_for(val: float) -> float:
            return pad_t + plot_h * (1.0 - (val - 1.0) / 4.0)

        n = len(self._points)

        def x_for(idx: int) -> float:
            if n == 1:
                return pad_l + plot_w / 2.0
            return pad_l + plot_w * (idx / (n - 1))

        # Legend at top
        legend_items = [
            ("Warmth", PALETTE["accent"], "solid"),
            ("3-pt Avg", PALETTE["amber"], "solid"),
            ("Clarity", PALETTE["purple"], "dashed"),
            ("Whiplash (≥2 swing)", PALETTE["rose"], "box"),
        ]
        lx = pad_l
        for label, color, kind in legend_items:
            if kind == "box":
                self.create_rectangle(lx, 10, lx + 11, 20, fill=PALETTE["rose_soft"], outline=color)
            elif kind == "dashed":
                self.create_line(lx, 15, lx + 16, 15, fill=color, width=2, dash=(4, 3))
            else:
                self.create_line(lx, 15, lx + 16, 15, fill=color, width=2.5)
            txt_id = self.create_text(
                lx + 21, 15, text=label, fill=PALETTE["text_secondary"], font=Fonts.tiny(), anchor="w"
            )
            bbox = self.bbox(txt_id)
            lx = (bbox[2] if bbox else lx + 70) + 16

        # Horizontal gridlines + Y labels
        y_tags = {1: "1 Cold", 2: "2 Cool", 3: "3 Neut", 4: "4 Warm", 5: "5 Hot"}
        for level in range(1, 6):
            y = y_for(level)
            self.create_line(pad_l, y, w - pad_r, y, fill=PALETTE["border_subtle"], dash=(2, 4))
            self.create_text(
                pad_l - 8,
                y,
                text=y_tags[level],
                fill=PALETTE["text_muted"],
                font=Fonts.tiny(),
                anchor="e",
            )

        # Highlight whiplash intervals
        for idx, pt in enumerate(self._points):
            if pt.is_whiplash and idx > 0:
                x0 = x_for(idx - 1)
                x1 = x_for(idx)
                self.create_rectangle(
                    x0,
                    pad_t,
                    x1,
                    pad_t + plot_h,
                    fill=PALETTE["rose_soft"],
                    outline="",
                    stipple="gray25",
                )

        # Clarity dashed line
        if n >= 2:
            clarity_pts: list[float] = []
            for idx, pt in enumerate(self._points):
                clarity_pts.extend([x_for(idx), y_for(pt.interaction.clarity)])
            self.create_line(
                *clarity_pts,
                fill=PALETTE["purple"],
                width=1.8,
                dash=(5, 4),
            )

        # Rolling average line
        if n >= 3:
            roll_pts: list[float] = []
            for idx, pt in enumerate(self._points):
                roll_pts.extend([x_for(idx), y_for(pt.rolling_warmth)])
            self.create_line(
                *roll_pts,
                fill=PALETTE["amber"],
                width=2.0,
                smooth=True,
            )

        # Warmth main line
        if n >= 2:
            warm_pts: list[float] = []
            for idx, pt in enumerate(self._points):
                warm_pts.extend([x_for(idx), y_for(pt.interaction.warmth)])
            self.create_line(*warm_pts, fill=PALETTE["accent"], width=2.8)

        # Points + X-axis labels
        max_labels = max(2, int(plot_w // 78))
        step = max(1, (n + max_labels - 1) // max_labels)
        for idx, pt in enumerate(self._points):
            x = x_for(idx)
            y = y_for(pt.interaction.warmth)
            dot_color = WARMTH_COLORS.get(pt.interaction.warmth, PALETTE["accent"])
            r = 6 if idx == self._hovered_idx else 5

            # Outer ring on whiplash or hover
            if pt.is_whiplash or idx == self._hovered_idx:
                ring_color = PALETTE["white"] if idx == self._hovered_idx else PALETTE["rose"]
                self.create_oval(x - r - 3, y - r - 3, x + r + 3, y + r + 3, outline=ring_color, width=1.8)

            self.create_oval(
                x - r, y - r, x + r, y + r, fill=dot_color, outline=PALETTE["bg_card"], width=1.5
            )
            self._coords.append((x, y, pt))

            if idx % step == 0 or idx == n - 1:
                date_str = pt.dt.strftime("%b %d")
                self.create_text(
                    x,
                    h - pad_b + 16,
                    text=date_str,
                    fill=PALETTE["text_muted"],
                    font=Fonts.tiny(),
                )

        # Hint at bottom right
        self.create_text(
            w - pad_r,
            h - 8,
            text="Hover for details • Click any point to inspect/edit",
            fill=PALETTE["text_muted"],
            font=Fonts.tiny(),
            anchor="se",
        )

        if self._hovered_idx is not None and 0 <= self._hovered_idx < len(self._coords):
            self._draw_tooltip(self._hovered_idx, w, h)

    def _draw_tooltip(self, idx: int, w: int, h: int) -> None:
        x, y, pt = self._coords[idx]
        it = pt.interaction
        ch = CHANNEL_LABELS.get(it.channel, it.channel)
        init = INITIATOR_LABELS.get(it.initiator, it.initiator)
        lines = [
            f"{it.title[:40]}{'…' if len(it.title) > 40 else ''}",
            f"{it.timestamp}  •  {ch}  •  Init: {init}",
            f"Warmth: {it.warmth}/5 ({WARMTH_LABELS.get(it.warmth, '')})   Clarity: {it.clarity}/5",
        ]
        if it.plan_outcome and it.plan_outcome != "na":
            lines.append(f"Plan: {PLAN_OUTCOME_LABELS.get(it.plan_outcome, it.plan_outcome)}")
        if pt.is_whiplash:
            arrow = "+" if pt.step_delta > 0 else ""
            lines.append(f"⚡ Whiplash swing: {arrow}{pt.step_delta} vs previous")
        if it.tags:
            tag_preview = ", ".join(it.tags[:3]) + ("…" if len(it.tags) > 3 else "")
            lines.append(f"Tags: {tag_preview}")

        text = "\n".join(lines)
        box_w = 290
        box_h = 20 + 16 * len(lines)
        tx = x + 14 if x + 14 + box_w < w - 8 else max(8, x - box_w - 14)
        ty = y - box_h / 2
        ty = max(8, min(h - box_h - 8, ty))

        self.create_rectangle(
            tx,
            ty,
            tx + box_w,
            ty + box_h,
            fill=PALETTE["bg_sidebar"],
            outline=PALETTE["accent"],
            width=1.2,
            tags="tooltip",
        )
        self.create_text(
            tx + 10,
            ty + 10,
            text=text,
            fill=PALETTE["text_primary"],
            font=Fonts.tiny(),
            anchor="nw",
            width=box_w - 20,
            tags="tooltip",
        )

    def _find_nearest(self, mx: float, my: float) -> Optional[int]:
        best_idx = None
        best_dist = 24.0
        for idx, (x, y, _pt) in enumerate(self._coords):
            dist = ((mx - x) ** 2 + (my - y) ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best_idx = idx
        return best_idx

    def _on_motion(self, event) -> None:
        nearest = self._find_nearest(event.x, event.y)
        self.configure(cursor="hand2" if nearest is not None else "")
        if nearest != self._hovered_idx:
            self._hovered_idx = nearest
            self.redraw()

    def _on_leave(self, _event) -> None:
        if self._hovered_idx is not None:
            self._hovered_idx = None
            self.configure(cursor="")
            self.redraw()

    def _on_click(self, event) -> None:
        if not self._on_point_click:
            return
        nearest = self._find_nearest(event.x, event.y)
        if nearest is not None:
            it_id = self._coords[nearest][2].interaction.id
            if it_id is not None:
                self._on_point_click(it_id)


class HorizontalBarChart(tk.Canvas):
    """Reusable horizontal bar chart for Channel Breakdown or Mixed-Signal Drivers."""

    def __init__(self, parent: tk.Misc, height: int = 210) -> None:
        super().__init__(
            parent,
            height=height,
            bg=PALETTE["bg_card"],
            highlightthickness=0,
            bd=0,
        )
        self._rows: list[tuple[str, float, float, str, str]] = []  # label, value, max_val, value_text, color
        self._empty_msg = "No data yet"
        self._resize_job: Optional[str] = None
        self.bind("<Configure>", self._schedule_redraw)

    def set_channel_stats(self, stats: list[ChannelStat]) -> None:
        self._rows = [
            (
                f"{s.label} (n={s.count})",
                s.avg_warmth,
                5.0,
                f"{s.avg_warmth:.1f}/5  •  clarity {s.avg_clarity:.1f}",
                WARMTH_COLORS.get(int(round(s.avg_warmth)), PALETTE["accent"]),
            )
            for s in stats
        ]
        self._empty_msg = "Log interactions across channels (in-person, text, plans) to compare"
        self.configure(height=max(110, 34 * max(1, len(self._rows)) + 20))
        self.redraw()

    def set_mixed_drivers(self, components: dict[str, int]) -> None:
        ordered = sorted(components.items(), key=lambda kv: -kv[1])
        self._rows = [
            (name, float(val), 100.0, f"{val}/100", score_color(val, invert=True))
            for name, val in ordered
        ]
        self._empty_msg = "Log interactions to see what drives the Mixed Signal Index"
        self.configure(height=max(110, 34 * max(1, len(self._rows)) + 20))
        self.redraw()

    def set_custom_rows(
        self,
        rows: list[tuple[str, float, float, str, str]],
        empty_msg: str = "No data yet",
    ) -> None:
        self._rows = rows
        self._empty_msg = empty_msg
        self.configure(height=max(100, 32 * max(1, len(self._rows)) + 18))
        self.redraw()

    def _schedule_redraw(self, _event=None) -> None:
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(30, self.redraw)

    def redraw(self) -> None:
        self._resize_job = None
        self.delete("all")
        w = max(self.winfo_width(), 300)
        h = max(self.winfo_height(), 90)

        if not self._rows:
            self.create_text(
                w / 2,
                h / 2,
                text=self._empty_msg,
                fill=PALETTE["text_muted"],
                font=Fonts.small(),
                width=w - 30,
                justify="center",
            )
            return

        label_w = min(185, int(w * 0.36))
        max_val_chars = max((len(r[3]) for r in self._rows), default=8)
        right_pad = min(170, max(62, max_val_chars * 7 + 16))
        bar_x0 = label_w + 10
        bar_max_w = max(45, w - bar_x0 - right_pad)

        y = 14
        row_h = 32
        for label, val, max_val, val_text, color in self._rows:
            self.create_text(
                label_w,
                y + 10,
                text=label,
                fill=PALETTE["text_primary"],
                font=Fonts.small(),
                anchor="e",
            )
            # Track
            self.create_rectangle(
                bar_x0,
                y + 3,
                bar_x0 + bar_max_w,
                y + 17,
                fill=PALETTE["bg_input"],
                outline="",
            )
            frac = max(0.0, min(1.0, val / max_val if max_val else 0.0))
            fill_w = max(4, bar_max_w * frac) if frac > 0 else 0
            if fill_w > 0:
                self.create_rectangle(
                    bar_x0,
                    y + 3,
                    bar_x0 + fill_w,
                    y + 17,
                    fill=color,
                    outline="",
                )
            self.create_text(
                bar_x0 + bar_max_w + 10,
                y + 10,
                text=val_text,
                fill=PALETTE["text_secondary"],
                font=Fonts.tiny(),
                anchor="w",
            )
            y += row_h


class StackedSplitBar(tk.Canvas):
    """Compact proportional stacked bar with auto-wrapping legend underneath."""

    def __init__(self, parent: tk.Misc, height: int = 66) -> None:
        super().__init__(
            parent,
            height=height,
            bg=PALETTE["bg_card"],
            highlightthickness=0,
            bd=0,
        )
        self._segments: list[tuple[str, int, str]] = []
        self._empty_msg = "No data yet"
        self._resize_job: Optional[str] = None
        self.bind("<Configure>", self._schedule_redraw)

    def set_segments(self, segments: list[tuple[str, int, str]], empty_msg: str = "No data yet") -> None:
        self._segments = segments
        self._empty_msg = empty_msg
        self.redraw()

    def _schedule_redraw(self, _event=None) -> None:
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(30, self.redraw)

    def redraw(self) -> None:
        self._resize_job = None
        self.delete("all")
        w = max(self.winfo_width(), 220)
        total = sum(v for _, v, _ in self._segments)
        if total <= 0:
            self.create_rectangle(4, 10, w - 4, 24, fill=PALETTE["bg_input"], outline="")
            self.create_text(
                w / 2, 42, text=self._empty_msg, fill=PALETTE["text_muted"], font=Fonts.tiny()
            )
            return

        x = 4.0
        usable_w = max(40.0, w - 8.0)
        for _label, val, color in self._segments:
            if val <= 0:
                continue
            seg_w = usable_w * (val / total)
            self.create_rectangle(x, 10, x + seg_w, 24, fill=color, outline=PALETTE["bg_card"], width=1)
            x += seg_w

        lx = 6
        ly = 40
        for label, val, color in self._segments:
            pct = int(round(100.0 * val / total))
            txt = f"{label}: {val} ({pct}%)"
            est_w = len(txt) * 6 + 24
            if lx > 6 and lx + est_w > w - 6:
                lx = 6
                ly += 18
            self.create_oval(lx, ly - 4, lx + 8, ly + 4, fill=color, outline="")
            tid = self.create_text(
                lx + 12,
                ly,
                text=txt,
                fill=PALETTE["text_secondary"],
                font=Fonts.tiny(),
                anchor="w",
            )
            bbox = self.bbox(tid)
            lx = (bbox[2] if bbox else lx + est_w) + 14

        needed_h = max(58, ly + 16)
        if abs(int(float(self.cget("height"))) - needed_h) > 4:
            self.configure(height=needed_h)


class ComparePeopleChart(tk.Canvas):
    """Side-by-side grouped bar chart comparing Interest, Mixed Signal Index, and Consistency."""

    def __init__(
        self,
        parent: tk.Misc,
        on_select_person: Optional[Callable[[int], None]] = None,
        height: int = 240,
    ) -> None:
        super().__init__(
            parent,
            height=height,
            bg=PALETTE["bg_card"],
            highlightthickness=0,
            bd=0,
        )
        self._reports: list[AnalysisReport] = []
        self._hitboxes: list[tuple[float, float, int]] = []
        self._on_select = on_select_person
        self._resize_job: Optional[str] = None
        self.bind("<Configure>", self._schedule_redraw)
        self.bind("<Button-1>", self._on_click)

    def set_reports(self, reports: list[AnalysisReport]) -> None:
        self._reports = [r for r in reports if r.total_count > 0]
        self.configure(height=max(160, 74 * max(1, len(self._reports)) + 44))
        self.redraw()

    def _schedule_redraw(self, _event=None) -> None:
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(30, self.redraw)

    def redraw(self) -> None:
        self._resize_job = None
        self.delete("all")
        self._hitboxes = []
        w = max(self.winfo_width(), 420)
        h = max(self.winfo_height(), 160)

        if not self._reports:
            self.create_text(
                w / 2,
                h / 2,
                text="Log interactions for at least one person to compare patterns side-by-side",
                fill=PALETTE["text_muted"],
                font=Fonts.body(),
            )
            return

        # Legend
        lx = 16
        for name, color in (
            ("Interest Signal", PALETTE["accent"]),
            ("Mixed Signal Index", PALETTE["rose"]),
            ("Consistency", PALETTE["green"]),
        ):
            self.create_rectangle(lx, 10, lx + 12, 20, fill=color, outline="")
            tid = self.create_text(
                lx + 17, 15, text=name, fill=PALETTE["text_secondary"], font=Fonts.tiny(), anchor="w"
            )
            bbox = self.bbox(tid)
            lx = (bbox[2] if bbox else lx + 90) + 18

        label_w = min(190, int(w * 0.30))
        bar_x0 = label_w + 14
        bar_max_w = max(80, w - bar_x0 - 68)

        y = 38
        for rep in self._reports:
            row_top = y
            star = "★ " if rep.person.is_primary else ""
            tag = " [Baseline]" if rep.person.is_baseline else ""
            self.create_text(
                label_w,
                y + 18,
                text=f"{star}{rep.person.name}{tag}",
                fill=PALETTE["text_primary"],
                font=Fonts.body_bold(),
                anchor="e",
            )
            self.create_text(
                label_w,
                y + 36,
                text=f"{rep.total_count} logs • {rep.avg_warmth:.1f}/5 warmth",
                fill=PALETTE["text_muted"],
                font=Fonts.tiny(),
                anchor="e",
            )

            bars = [
                (rep.interest_score, PALETTE["accent"]),
                (rep.mixed_signal_index, PALETTE["rose"]),
                (rep.consistency_score, PALETTE["green"]),
            ]
            by = y + 4
            for val, color in bars:
                self.create_rectangle(
                    bar_x0, by, bar_x0 + bar_max_w, by + 11, fill=PALETTE["bg_input"], outline=""
                )
                fw = max(3, bar_max_w * (val / 100.0)) if val > 0 else 0
                if fw:
                    self.create_rectangle(bar_x0, by, bar_x0 + fw, by + 11, fill=color, outline="")
                self.create_text(
                    bar_x0 + bar_max_w + 8,
                    by + 5,
                    text=f"{val}",
                    fill=PALETTE["text_secondary"],
                    font=Fonts.tiny(),
                    anchor="w",
                )
                by += 16

            row_bottom = y + 60
            self.create_line(12, row_bottom + 6, w - 12, row_bottom + 6, fill=PALETTE["border_subtle"])
            if rep.person.id is not None:
                self._hitboxes.append((row_top, row_bottom, rep.person.id))
            y += 72

    def _on_click(self, event) -> None:
        if not self._on_select:
            return
        for y0, y1, pid in self._hitboxes:
            if y0 <= event.y <= y1:
                self._on_select(pid)
                return

"""Main desktop GUI application for SignalScope (Mixed Signals Analyzer)."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from .analytics import AnalysisReport, analyze_person
from .charts import (
    ComparePeopleChart,
    HorizontalBarChart,
    StackedSplitBar,
    TimelineChart,
)
from .dialogs import InteractionDialog, PersonDialog
from .models import (
    CHANNELS,
    CHANNEL_LABELS,
    INITIATOR_LABELS,
    Interaction,
    PLAN_OUTCOME_LABELS,
    Person,
    REPLY_DELAY_LABELS,
    USER_STATE_LABELS,
    WARMTH_LABELS,
)
from .storage import DEFAULT_DB_PATH, Storage
from .theme import (
    Card,
    Fonts,
    PALETTE,
    ScrollableFrame,
    WARMTH_COLORS,
    WrappingLabel,
    apply_theme,
    make_button,
    score_color,
)


class SignalScopeApp:
    """Offline desktop application for journaling & analyzing mixed signals."""

    def __init__(self, root: tk.Tk, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.root = root
        self.storage = Storage(db_path)

        self.people: list[Person] = []
        self.reports: dict[int, AnalysisReport] = {}
        self.selected_person_id: Optional[int] = None
        self.active_tab: str = "dashboard"
        self._current_log_items: dict[str, Interaction] = {}

        self._configure_window()
        apply_theme(self.root)
        self._build_layout()
        self._bind_shortcuts()
        self.refresh_all()

    def _configure_window(self) -> None:
        self.root.title("SignalScope — Mixed Signals Analyzer")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w = min(1320, max(1060, sw - 120))
        h = min(840, max(700, sh - 100))
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2)
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(1020, 660)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-n>", lambda _e: self.open_add_interaction())
        self.root.bind("<Control-p>", lambda _e: self.open_add_person())

    # ── Top-Level Shell Layout ───────────────────────────────────────────

    def _build_layout(self) -> None:
        shell = tk.Frame(self.root, bg=PALETTE["bg_root"])
        shell.pack(fill="both", expand=True)

        # Left sidebar
        self.sidebar = tk.Frame(shell, bg=PALETTE["bg_sidebar"], width=265)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # Divider
        tk.Frame(shell, bg=PALETTE["border_subtle"], width=1).pack(side="left", fill="y")

        # Main workspace
        self.workspace = tk.Frame(shell, bg=PALETTE["bg_root"])
        self.workspace.pack(side="left", fill="both", expand=True)

        self._build_sidebar()
        self._build_header()

        # Content host where active view renders
        self.view_host = tk.Frame(self.workspace, bg=PALETTE["bg_root"])
        self.view_host.pack(fill="both", expand=True)

    def _build_sidebar(self) -> None:
        pad = tk.Frame(self.sidebar, bg=PALETTE["bg_sidebar"], padx=14, pady=16)
        pad.pack(fill="both", expand=True)

        # Brand
        tk.Label(
            pad,
            text="SignalScope",
            bg=PALETTE["bg_sidebar"],
            fg=PALETTE["text_primary"],
            font=Fonts.h1(),
        ).pack(anchor="w")
        tk.Label(
            pad,
            text="Mixed Signals Journal • 100% Local",
            bg=PALETTE["bg_sidebar"],
            fg=PALETTE["text_muted"],
            font=Fonts.tiny(),
        ).pack(anchor="w", pady=(2, 14))

        # Primary CTA
        self.log_cta = make_button(
            pad,
            "+ Log Interaction  (Ctrl+N)",
            self.open_add_interaction,
            variant="primary",
            pady=9,
            font_tuple=Fonts.body_bold(),
        )
        self.log_cta.pack(fill="x", pady=(0, 16))

        # Navigation
        tk.Label(
            pad, text="VIEWS", bg=PALETTE["bg_sidebar"], fg=PALETTE["text_muted"], font=Fonts.tiny()
        ).pack(anchor="w", pady=(0, 6))

        self._nav_buttons: dict[str, tk.Button] = {}
        nav_items = [
            ("dashboard", "◉  Dashboard"),
            ("log", "☰  Interaction Log"),
            ("patterns", "◈  Deep Patterns"),
            ("compare", "⇄  Compare People"),
        ]
        for key, label in nav_items:
            btn = tk.Button(
                pad,
                text=label,
                command=lambda k=key: self.switch_tab(k),
                bg=PALETTE["bg_sidebar"],
                fg=PALETTE["text_secondary"],
                activebackground=PALETTE["bg_card"],
                activeforeground=PALETTE["text_primary"],
                relief="flat",
                bd=0,
                anchor="w",
                padx=10,
                pady=8,
                cursor="hand2",
                font=Fonts.body_bold(),
            )
            btn.pack(fill="x", pady=2)
            self._nav_buttons[key] = btn

        # Separator
        tk.Frame(pad, bg=PALETTE["border_subtle"], height=1).pack(fill="x", pady=14)

        # People header + Add button
        ppl_hdr = tk.Frame(pad, bg=PALETTE["bg_sidebar"])
        ppl_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(
            ppl_hdr,
            text="TRACKED PEOPLE",
            bg=PALETTE["bg_sidebar"],
            fg=PALETTE["text_muted"],
            font=Fonts.tiny(),
        ).pack(side="left")
        add_lbl = tk.Label(
            ppl_hdr,
            text="+ Add",
            bg=PALETTE["bg_sidebar"],
            fg=PALETTE["accent"],
            font=Fonts.small_bold(),
            cursor="hand2",
        )
        add_lbl.pack(side="right")
        add_lbl.bind("<Button-1>", lambda _e: self.open_add_person())

        # People list container (scrollable)
        self.people_scroll = ScrollableFrame(pad, bg=PALETTE["bg_sidebar"])
        self.people_scroll.pack(fill="both", expand=True, pady=(0, 10))

        # People quick actions
        ppl_actions = tk.Frame(pad, bg=PALETTE["bg_sidebar"])
        ppl_actions.pack(fill="x", pady=(0, 10))
        make_button(ppl_actions, "Edit", self.open_edit_person, variant="secondary", padx=8, pady=5).pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        make_button(ppl_actions, "★ Pin", self.pin_selected_person, variant="secondary", padx=8, pady=5).pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        make_button(ppl_actions, "Delete", self.delete_selected_person, variant="danger", padx=8, pady=5).pack(
            side="left", fill="x", expand=True
        )

        # Bottom tools
        tk.Frame(pad, bg=PALETTE["border_subtle"], height=1).pack(fill="x", pady=(4, 10))

        self.demo_btn = make_button(
            pad, "Load Sample Demo", self.toggle_demo_data, variant="secondary", pady=6
        )
        self.demo_btn.pack(fill="x", pady=(0, 6))

        exp_row = tk.Frame(pad, bg=PALETTE["bg_sidebar"])
        exp_row.pack(fill="x")
        make_button(exp_row, "Export JSON", self.export_json, variant="secondary", padx=6, pady=5).pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        make_button(exp_row, "Export CSV", self.export_csv, variant="secondary", padx=6, pady=5).pack(
            side="left", fill="x", expand=True
        )

        tk.Label(
            pad,
            text=f"DB: {self.storage.db_path.name} (offline)",
            bg=PALETTE["bg_sidebar"],
            fg=PALETTE["text_muted"],
            font=Fonts.tiny(),
        ).pack(anchor="w", pady=(8, 0))

    def _build_header(self) -> None:
        self.header = tk.Frame(self.workspace, bg=PALETTE["bg_root"], padx=22, pady=14)
        self.header.pack(fill="x")
        tk.Frame(self.workspace, bg=PALETTE["border_subtle"], height=1).pack(fill="x")

        left = tk.Frame(self.header, bg=PALETTE["bg_root"])
        left.pack(side="left", fill="x", expand=True)

        title_row = tk.Frame(left, bg=PALETTE["bg_root"])
        title_row.pack(anchor="w")
        self.header_title = tk.Label(
            title_row,
            text="Welcome to SignalScope",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_primary"],
            font=Fonts.h1(),
        )
        self.header_title.pack(side="left")

        self.header_badges = tk.Frame(title_row, bg=PALETTE["bg_root"])
        self.header_badges.pack(side="left", padx=(10, 0))

        self.header_subtitle = tk.Label(
            left,
            text="",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small(),
        )
        self.header_subtitle.pack(anchor="w", pady=(2, 0))

        right = tk.Frame(self.header, bg=PALETTE["bg_root"])
        right.pack(side="right")
        self.header_add_btn = make_button(
            right, "+ Log Event", self.open_add_interaction, variant="primary", padx=12, pady=7
        )
        self.header_add_btn.pack(side="right")

    # ── Data Refresh & Navigation ────────────────────────────────────────

    def refresh_all(self) -> None:
        self.people = self.storage.list_people()
        self.reports = {}
        for p in self.people:
            if p.id is not None:
                items = self.storage.list_interactions(p.id, descending=False)
                self.reports[p.id] = analyze_person(p, items)

        valid_ids = {p.id for p in self.people}
        if self.selected_person_id not in valid_ids:
            self.selected_person_id = self.people[0].id if self.people else None

        # Update demo toggle button
        if self.storage.has_demo_data():
            self.demo_btn.configure(text="Remove Demo Profiles")
        else:
            self.demo_btn.configure(text="Load Sample Demo")

        self._render_sidebar_people()
        self._update_nav_styles()
        self._render_header()
        self._render_active_view()

    def switch_tab(self, tab: str) -> None:
        self.active_tab = tab
        self._update_nav_styles()
        self._render_header()
        self._render_active_view()

    def select_person(self, person_id: int, go_dashboard: bool = False) -> None:
        self.selected_person_id = person_id
        if go_dashboard:
            self.active_tab = "dashboard"
        self._render_sidebar_people()
        self._update_nav_styles()
        self._render_header()
        self._render_active_view()

    def _update_nav_styles(self) -> None:
        for key, btn in self._nav_buttons.items():
            if key == self.active_tab:
                btn.configure(bg=PALETTE["accent_soft"], fg=PALETTE["accent"])
            else:
                btn.configure(bg=PALETTE["bg_sidebar"], fg=PALETTE["text_secondary"])

    def _render_sidebar_people(self) -> None:
        for child in self.people_scroll.body.winfo_children():
            child.destroy()

        if not self.people:
            tk.Label(
                self.people_scroll.body,
                text="No one tracked yet.\nClick '+ Add' or load demo data.",
                bg=PALETTE["bg_sidebar"],
                fg=PALETTE["text_muted"],
                font=Fonts.tiny(),
                justify="left",
            ).pack(anchor="w", padx=4, pady=8)
            return

        for p in self.people:
            if p.id is None:
                continue
            selected = p.id == self.selected_person_id
            rep = self.reports.get(p.id)
            row_bg = PALETTE["bg_card"] if selected else PALETTE["bg_sidebar"]
            border_col = PALETTE["accent"] if selected else PALETTE["bg_sidebar"]

            row = tk.Frame(
                self.people_scroll.body,
                bg=row_bg,
                highlightthickness=1,
                highlightbackground=border_col,
                cursor="hand2",
                padx=9,
                pady=7,
            )
            row.pack(fill="x", pady=3)

            top = tk.Frame(row, bg=row_bg)
            top.pack(fill="x")
            prefix = "★ " if p.is_primary else ""
            name_lbl = tk.Label(
                top,
                text=f"{prefix}{p.name}",
                bg=row_bg,
                fg=PALETTE["text_primary"] if selected else PALETTE["text_secondary"],
                font=Fonts.small_bold(),
                anchor="w",
            )
            name_lbl.pack(side="left", fill="x", expand=True)

            if rep and rep.total_count > 0:
                ms_col = score_color(rep.mixed_signal_index, invert=True)
                pill = tk.Label(
                    top,
                    text=f"MS {rep.mixed_signal_index}",
                    bg=PALETTE["bg_input"],
                    fg=ms_col,
                    font=Fonts.tiny(),
                    padx=5,
                    pady=1,
                )
                pill.pack(side="right")
                pill.bind("<Button-1>", lambda _e, pid=p.id: self.select_person(pid))

            count = rep.total_count if rep else 0
            sub_parts = [f"{count} log{'s' if count != 1 else ''}"]
            if rep and rep.total_count > 0:
                sub_parts.append(f"avg {rep.avg_warmth:.1f}/5")
            if p.is_baseline:
                sub_parts.append("baseline")
            sub_lbl = tk.Label(
                row,
                text=" • ".join(sub_parts),
                bg=row_bg,
                fg=PALETTE["text_muted"],
                font=Fonts.tiny(),
                anchor="w",
            )
            sub_lbl.pack(fill="x", pady=(2, 0))

            for w in (row, top, name_lbl, sub_lbl):
                w.bind("<Button-1>", lambda _e, pid=p.id: self.select_person(pid))

    def _render_header(self) -> None:
        for child in self.header_badges.winfo_children():
            child.destroy()

        if self.active_tab == "compare":
            self.header_title.configure(text="Compare People")
            self.header_subtitle.configure(
                text="Side-by-side comparison of warmth, mixed-signal volatility, and consistency"
            )
            return

        person = self._selected_person()
        if person is None:
            self.header_title.configure(text="Welcome to SignalScope")
            self.header_subtitle.configure(
                text="Private, offline interaction journal to cut through mixed signals with real data"
            )
            return

        self.header_title.configure(text=person.name)
        badges: list[tuple[str, str, str]] = []
        if person.is_primary:
            badges.append(("★ Primary Focus", PALETTE["accent_soft"], PALETTE["accent"]))
        if person.is_baseline:
            badges.append(("Baseline", PALETTE["green_soft"], PALETTE["green"]))
        if person.is_demo:
            badges.append(("Demo Profile", PALETTE["purple_soft"], PALETTE["purple"]))

        for text, bg, fg in badges:
            tk.Label(
                self.header_badges, text=text, bg=bg, fg=fg, font=Fonts.tiny(), padx=7, pady=2
            ).pack(side="left", padx=(0, 6))

        rep = self.reports.get(person.id) if person.id is not None else None
        sub = person.relationship_context or "No context note yet"
        if rep and rep.total_count > 0:
            span = f"{int(round(rep.date_span_days))}d span" if rep.date_span_days >= 1 else "same day"
            sub = f"{sub}  •  {rep.total_count} interactions logged ({span})"
        self.header_subtitle.configure(text=sub)

    def _selected_person(self) -> Optional[Person]:
        if self.selected_person_id is None:
            return None
        for p in self.people:
            if p.id == self.selected_person_id:
                return p
        return None

    def _selected_report(self) -> Optional[AnalysisReport]:
        if self.selected_person_id is None:
            return None
        return self.reports.get(self.selected_person_id)

    def _clear_view(self) -> None:
        for child in self.view_host.winfo_children():
            child.destroy()

    def _render_active_view(self) -> None:
        self._clear_view()

        if self.active_tab == "compare":
            self._render_compare_view()
            return

        if not self.people or self._selected_report() is None:
            self._render_empty_welcome()
            return

        if self.active_tab == "dashboard":
            self._render_dashboard_view(self._selected_report())  # type: ignore[arg-type]
        elif self.active_tab == "log":
            self._render_log_view(self._selected_report())  # type: ignore[arg-type]
        elif self.active_tab == "patterns":
            self._render_patterns_view(self._selected_report())  # type: ignore[arg-type]

    # ── Empty Welcome View ───────────────────────────────────────────────

    def _render_empty_welcome(self) -> None:
        wrap = tk.Frame(self.view_host, bg=PALETTE["bg_root"])
        wrap.pack(fill="both", expand=True)

        card = Card(wrap, pad=28)
        card.place(relx=0.5, rely=0.45, anchor="center", width=560)

        tk.Label(
            card.inner,
            text="Cut through mixed signals with real patterns",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_primary"],
            font=Fonts.h2(),
        ).pack(anchor="w")

        tk.Label(
            card.inner,
            text=(
                "Log brief entries after hangouts, texts, or plans. SignalScope stays 100% private and offline "
                "on your computer, tracking warmth volatility (hot-and-cold swings), in-person vs. text gaps, "
                "initiation balance, plan follow-through, and overthinking bias."
            ),
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_secondary"],
            font=Fonts.body(),
            wraplength=500,
            justify="left",
        ).pack(anchor="w", pady=(10, 18))

        btns = tk.Frame(card.inner, bg=PALETTE["bg_card"])
        btns.pack(anchor="w")
        make_button(
            btns, "+ Add First Person", self.open_add_person, variant="primary", padx=16, pady=9
        ).pack(side="left", padx=(0, 10))
        make_button(
            btns, "Explore with Sample Demo Data", self.toggle_demo_data, variant="secondary", padx=14, pady=9
        ).pack(side="left")

    # ── View 1: Dashboard ────────────────────────────────────────────────

    def _render_dashboard_view(self, rep: AnalysisReport) -> None:
        scroll = ScrollableFrame(self.view_host, bg=PALETTE["bg_root"])
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.body, bg=PALETTE["bg_root"], padx=22, pady=18)
        body.pack(fill="both", expand=True)

        # Row 1: 4 KPI Cards
        kpi_row = tk.Frame(body, bg=PALETTE["bg_root"])
        kpi_row.pack(fill="x", pady=(0, 14))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1, uniform="kpi")

        has_data = rep.total_count > 0
        interest_val = f"{rep.interest_score}" if has_data else "—"
        interest_sub = (
            f"Avg warmth {rep.avg_warmth:.1f}/5 • {rep.trend_label}"
            if has_data
            else "Log events to compute"
        )
        self._make_kpi_card(
            kpi_row,
            0,
            "INTEREST SIGNAL",
            interest_val,
            "/100" if has_data else "",
            interest_sub,
            score_color(rep.interest_score) if has_data else PALETTE["text_muted"],
        )

        mixed_val = f"{rep.mixed_signal_index}" if has_data else "—"
        mixed_sub = rep.mixed_signal_label if has_data else "No data yet"
        self._make_kpi_card(
            kpi_row,
            1,
            "MIXED SIGNAL INDEX",
            mixed_val,
            "/100" if has_data else "",
            mixed_sub,
            score_color(rep.mixed_signal_index, invert=True) if has_data else PALETTE["text_muted"],
        )

        cons_val = f"{rep.consistency_score}" if has_data else "—"
        if has_data and rep.plan_stats.follow_through_rate is not None:
            cons_sub = f"Plan follow-through: {rep.plan_stats.follow_through_rate:.0f}% ({rep.plan_stats.positive}/{rep.plan_stats.positive + rep.plan_stats.negative})"
        elif has_data:
            cons_sub = f"Warmth std dev: {rep.warmth_std:.2f} • Clarity: {rep.avg_clarity:.1f}/5"
        else:
            cons_sub = "Volatility + plans + clarity"
        self._make_kpi_card(
            kpi_row,
            2,
            "CONSISTENCY",
            cons_val,
            "/100" if has_data else "",
            cons_sub,
            score_color(rep.consistency_score) if has_data else PALETTE["text_muted"],
        )

        if rep.initiation_her_pct is not None:
            init_val = f"{rep.initiation_her_pct:.0f}%"
            init_suffix = " Her"
            init_sub = (
                f"Her: {rep.initiation_counts['her']} • Me: {rep.initiation_counts['me']} "
                f"• Mutual: {rep.initiation_counts['mutual']}"
            )
            init_col = (
                PALETTE["green"]
                if rep.initiation_her_pct >= 38
                else (PALETTE["amber"] if rep.initiation_her_pct >= 22 else PALETTE["rose"])
            )
        else:
            init_val = "—"
            init_suffix = ""
            init_sub = f"Mutual/coincidence: {rep.initiation_counts['mutual']}" if has_data else "Her vs Me starts"
            init_col = PALETTE["text_muted"]
        self._make_kpi_card(kpi_row, 3, "INITIATION BALANCE", init_val, init_suffix, init_sub, init_col)

        # Row 2: Grounded Bottom-Line Read
        read_card = Card(body, pad=16)
        read_card.pack(fill="x", pady=(0, 14))
        read_accent = (
            score_color(rep.mixed_signal_index, invert=True)
            if rep.total_count >= 3
            else PALETTE["accent"]
        )

        wrap_read = tk.Frame(read_card.inner, bg=PALETTE["bg_card"])
        wrap_read.pack(fill="x")
        tk.Frame(wrap_read, bg=read_accent, width=4).pack(side="left", fill="y", padx=(0, 14))

        txt_col = tk.Frame(wrap_read, bg=PALETTE["bg_card"])
        txt_col.pack(side="left", fill="both", expand=True)

        tk.Label(
            txt_col,
            text="GROUNDED PATTERN READ",
            bg=PALETTE["bg_card"],
            fg=read_accent,
            font=Fonts.tiny(),
        ).pack(anchor="w")
        tk.Label(
            txt_col,
            text=rep.bottom_line_headline,
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_primary"],
            font=Fonts.h2(),
        ).pack(anchor="w", pady=(2, 4))
        WrappingLabel(
            txt_col,
            text=rep.bottom_line_summary,
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_secondary"],
            font=Fonts.body(),
        ).pack(fill="x", pady=(0, 8))

        step_box = tk.Frame(txt_col, bg=PALETTE["bg_card_alt"], padx=10, pady=7)
        step_box.pack(fill="x")
        WrappingLabel(
            step_box,
            text=f"Practical Next Step:  {rep.suggested_next_step}",
            bg=PALETTE["bg_card_alt"],
            fg=PALETTE["text_primary"],
            font=Fonts.small(),
        ).pack(fill="x")

        # Row 3: Interactive Warmth & Clarity Timeline
        chart_card = Card(body, pad=14)
        chart_card.pack(fill="x", pady=(0, 14))
        ch_hdr = tk.Frame(chart_card.inner, bg=PALETTE["bg_card"])
        ch_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(
            ch_hdr,
            text="Warmth & Clarity Timeline",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_primary"],
            font=Fonts.h3(),
        ).pack(side="left")
        if rep.total_count >= 2:
            tk.Label(
                ch_hdr,
                text=f"Avg step swing: {rep.avg_step_swing:.1f}  •  Hot↔Cold reversals: {rep.reversal_count}",
                bg=PALETTE["bg_card"],
                fg=PALETTE["text_secondary"],
                font=Fonts.small(),
            ).pack(side="right")

        timeline = TimelineChart(
            chart_card.inner,
            on_point_click=self.open_edit_interaction_by_id,
            height=265,
        )
        timeline.pack(fill="x", expand=True)
        timeline.set_data(rep.timeline_points)

        # Row 4: Insights + Quick Drivers side-by-side
        bottom_row = tk.Frame(body, bg=PALETTE["bg_root"])
        bottom_row.pack(fill="x")
        bottom_row.columnconfigure(0, weight=3)
        bottom_row.columnconfigure(1, weight=2)

        # Left: Pattern Insights
        ins_card = Card(bottom_row, pad=14)
        ins_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Label(
            ins_card.inner,
            text="Detected Patterns & Signals",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_primary"],
            font=Fonts.h3(),
        ).pack(anchor="w", pady=(0, 10))

        sev_style = {
            "positive": (PALETTE["green"], PALETTE["green_soft"], "✓"),
            "mixed": (PALETTE["amber"], PALETTE["amber_soft"], "◐"),
            "caution": (PALETTE["rose"], PALETTE["rose_soft"], "!"),
            "info": (PALETTE["accent"], PALETTE["accent_soft"], "i"),
        }
        for ins in rep.insights:
            fg, soft_bg, icon = sev_style.get(ins.severity, sev_style["info"])
            item_box = tk.Frame(ins_card.inner, bg=PALETTE["bg_card_alt"], padx=10, pady=8)
            item_box.pack(fill="x", pady=(0, 8))

            hdr = tk.Frame(item_box, bg=PALETTE["bg_card_alt"])
            hdr.pack(fill="x")
            tk.Label(
                hdr, text=icon, bg=soft_bg, fg=fg, font=Fonts.tiny(), width=2, pady=1
            ).pack(side="left", padx=(0, 8))
            tk.Label(
                hdr, text=ins.title, bg=PALETTE["bg_card_alt"], fg=fg, font=Fonts.small_bold()
            ).pack(side="left")

            WrappingLabel(
                item_box,
                text=ins.detail,
                bg=PALETTE["bg_card_alt"],
                fg=PALETTE["text_secondary"],
                font=Fonts.small(),
            ).pack(fill="x", pady=(4, 0))

        # Right: Mixed Signal Score Drivers
        drv_card = Card(bottom_row, pad=14)
        drv_card.grid(row=0, column=1, sticky="nsew")
        tk.Label(
            drv_card.inner,
            text="What Drives the Mixed Signal Index?",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_primary"],
            font=Fonts.h3(),
        ).pack(anchor="w", pady=(0, 4))
        tk.Label(
            drv_card.inner,
            text="Transparent breakdown of each contributing factor (0–100)",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
            font=Fonts.tiny(),
        ).pack(anchor="w", pady=(0, 8))

        drv_chart = HorizontalBarChart(drv_card.inner, height=180)
        drv_chart.pack(fill="x", expand=True)
        drv_chart.set_mixed_drivers(rep.mixed_components)

        if rep.total_count > 0:
            tk.Frame(drv_card.inner, bg=PALETTE["border_subtle"], height=1).pack(fill="x", pady=10)
            tk.Label(
                drv_card.inner,
                text="Tag Polarity Mix",
                bg=PALETTE["bg_card"],
                fg=PALETTE["text_secondary"],
                font=Fonts.small_bold(),
            ).pack(anchor="w", pady=(0, 2))
            tag_bar = StackedSplitBar(drv_card.inner)
            tag_bar.pack(fill="x")
            tag_bar.set_segments(
                [
                    ("Warm", rep.tag_summary.warm_count, PALETTE["green"]),
                    ("Mixed", rep.tag_summary.mixed_count, PALETTE["amber"]),
                    ("Cooling", rep.tag_summary.cooling_count, PALETTE["rose"]),
                ],
                empty_msg="Tag interactions while logging to track signal mix",
            )

    def _make_kpi_card(
        self,
        parent: tk.Misc,
        col: int,
        label: str,
        value: str,
        suffix: str,
        subtitle: str,
        value_color: str,
    ) -> None:
        card = Card(parent, pad=14)
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
        tk.Label(
            card.inner, text=label, bg=PALETTE["bg_card"], fg=PALETTE["text_muted"], font=Fonts.tiny()
        ).pack(anchor="w")

        val_row = tk.Frame(card.inner, bg=PALETTE["bg_card"])
        val_row.pack(anchor="w", pady=(4, 4))
        tk.Label(
            val_row, text=value, bg=PALETTE["bg_card"], fg=value_color, font=Fonts.kpi()
        ).pack(side="left")
        if suffix:
            tk.Label(
                val_row,
                text=suffix,
                bg=PALETTE["bg_card"],
                fg=PALETTE["text_muted"],
                font=Fonts.body(),
            ).pack(side="left", anchor="s", pady=(0, 5))

        WrappingLabel(
            card.inner,
            text=subtitle,
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_secondary"],
            font=Fonts.tiny(),
            min_wrap=120,
        ).pack(fill="x")

    # ── View 2: Interaction Log ──────────────────────────────────────────

    def _render_log_view(self, rep: AnalysisReport) -> None:
        wrap = tk.Frame(self.view_host, bg=PALETTE["bg_root"], padx=22, pady=16)
        wrap.pack(fill="both", expand=True)

        # Toolbar
        toolbar = tk.Frame(wrap, bg=PALETTE["bg_root"])
        toolbar.pack(fill="x", pady=(0, 12))

        tk.Label(
            toolbar, text="Search:", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small()
        ).pack(side="left", padx=(0, 6))
        self.log_search_var = tk.StringVar()
        search_entry = ttk.Entry(toolbar, textvariable=self.log_search_var, width=26)
        search_entry.pack(side="left", padx=(0, 12))
        self.log_search_var.trace_add("write", lambda *_: self._populate_log_tree(rep))

        tk.Label(
            toolbar, text="Channel:", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small()
        ).pack(side="left", padx=(0, 6))
        self.log_channel_var = tk.StringVar(value="All Channels")
        ch_vals = ["All Channels"] + [lbl for _, lbl in CHANNELS]
        ch_combo = ttk.Combobox(
            toolbar, textvariable=self.log_channel_var, values=ch_vals, state="readonly", width=18
        )
        ch_combo.pack(side="left", padx=(0, 12))
        ch_combo.bind("<<ComboboxSelected>>", lambda _e: self._populate_log_tree(rep))

        tk.Label(
            toolbar, text="Warmth:", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small()
        ).pack(side="left", padx=(0, 6))
        self.log_warmth_var = tk.StringVar(value="All")
        w_combo = ttk.Combobox(
            toolbar,
            textvariable=self.log_warmth_var,
            values=["All", "Warm (4–5)", "Neutral (3)", "Cold (1–2)"],
            state="readonly",
            width=13,
        )
        w_combo.pack(side="left")
        w_combo.bind("<<ComboboxSelected>>", lambda _e: self._populate_log_tree(rep))

        make_button(toolbar, "Delete", self._delete_selected_log_row, variant="danger", padx=10, pady=5).pack(
            side="right"
        )
        make_button(toolbar, "Edit", self._edit_selected_log_row, variant="secondary", padx=12, pady=5).pack(
            side="right", padx=(0, 6)
        )

        # Treeview Table
        table_card = Card(wrap, pad=2)
        table_card.pack(fill="both", expand=True, pady=(0, 12))

        cols = ("timestamp", "title", "channel", "initiator", "warmth", "clarity", "plan", "tags")
        self.log_tree = ttk.Treeview(
            table_card.inner,
            columns=cols,
            show="headings",
            style="Dark.Treeview",
            selectmode="browse",
        )
        headings = [
            ("timestamp", "Date & Time", 128),
            ("title", "Summary", 230),
            ("channel", "Channel", 128),
            ("initiator", "Initiated", 82),
            ("warmth", "Warmth", 68),
            ("clarity", "Clarity", 64),
            ("plan", "Plan Outcome", 140),
            ("tags", "Signal Tags", 220),
        ]
        for col_id, text, width in headings:
            self.log_tree.heading(col_id, text=text, anchor="w")
            self.log_tree.column(col_id, width=width, minwidth=55, anchor="w")

        vsb = ttk.Scrollbar(table_card.inner, orient="vertical", command=self.log_tree.yview, style="Vertical.TScrollbar")
        self.log_tree.configure(yscrollcommand=vsb.set)
        self.log_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.log_tree.bind("<Double-1>", lambda _e: self._edit_selected_log_row())
        self.log_tree.bind("<Return>", lambda _e: self._edit_selected_log_row())
        self.log_tree.bind("<<TreeviewSelect>>", lambda _e: self._update_log_detail())

        # Bottom detail preview card
        detail_card = Card(wrap, pad=12)
        detail_card.pack(fill="x")
        self.log_detail_title = tk.Label(
            detail_card.inner,
            text="Select an interaction above to inspect full notes (double-click to edit)",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small_bold(),
            anchor="w",
        )
        self.log_detail_title.pack(fill="x")
        self.log_detail_body = WrappingLabel(
            detail_card.inner,
            text="",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_primary"],
            font=Fonts.small(),
        )
        self.log_detail_body.pack(fill="x", pady=(4, 0))

        self._populate_log_tree(rep)

    def _populate_log_tree(self, rep: AnalysisReport) -> None:
        for row_id in self.log_tree.get_children():
            self.log_tree.delete(row_id)
        self._current_log_items = {}

        query = self.log_search_var.get().strip().lower()
        ch_filter = self.log_channel_var.get()
        w_filter = self.log_warmth_var.get()

        # Newest first for reading the journal
        items = [pt.interaction for pt in reversed(rep.timeline_points)]
        for it in items:
            ch_lbl = CHANNEL_LABELS.get(it.channel, it.channel)
            if ch_filter != "All Channels" and ch_lbl != ch_filter:
                continue
            if w_filter == "Warm (4–5)" and it.warmth < 4:
                continue
            if w_filter == "Neutral (3)" and it.warmth != 3:
                continue
            if w_filter == "Cold (1–2)" and it.warmth > 2:
                continue
            if query:
                haystack = f"{it.title} {it.notes} {' '.join(it.tags)} {ch_lbl}".lower()
                if query not in haystack:
                    continue

            plan_lbl = "—" if it.plan_outcome == "na" else PLAN_OUTCOME_LABELS.get(it.plan_outcome, it.plan_outcome)
            tags_str = ", ".join(it.tags[:3]) + (f" (+{len(it.tags) - 3})" if len(it.tags) > 3 else "")
            iid = str(it.id)
            self._current_log_items[iid] = it
            self.log_tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    it.timestamp,
                    it.title,
                    ch_lbl,
                    INITIATOR_LABELS.get(it.initiator, it.initiator),
                    f"{it.warmth}/5",
                    f"{it.clarity}/5",
                    plan_lbl,
                    tags_str,
                ),
            )
        self._update_log_detail()

    def _update_log_detail(self) -> None:
        sel = self.log_tree.selection()
        if not sel:
            self.log_detail_title.configure(
                text="Select an interaction above to inspect full notes (double-click to edit)",
                fg=PALETTE["text_secondary"],
            )
            self.log_detail_body.configure(text="")
            return
        it = self._current_log_items.get(sel[0])
        if not it:
            return
        meta = (
            f"{it.timestamp}  •  {CHANNEL_LABELS.get(it.channel, it.channel)}  •  "
            f"Warmth {it.warmth}/5 ({WARMTH_LABELS.get(it.warmth, '')})  •  "
            f"Reply: {REPLY_DELAY_LABELS.get(it.reply_delay, it.reply_delay)}  •  "
            f"Your state: {USER_STATE_LABELS.get(it.user_state, it.user_state)}"
        )
        self.log_detail_title.configure(text=f"{it.title}   —   {meta}", fg=PALETTE["accent"])
        parts = []
        if it.notes:
            parts.append(it.notes)
        if it.tags:
            parts.append("Tags: " + "  •  ".join(it.tags))
        self.log_detail_body.configure(text="\n".join(parts) if parts else "(No notes added)")

    def _edit_selected_log_row(self) -> None:
        sel = self.log_tree.selection()
        if not sel:
            return
        it = self._current_log_items.get(sel[0])
        if it and it.id is not None:
            self.open_edit_interaction_by_id(it.id)

    def _delete_selected_log_row(self) -> None:
        sel = self.log_tree.selection()
        if not sel:
            return
        it = self._current_log_items.get(sel[0])
        if it and it.id is not None:
            if messagebox.askyesno("Delete Entry", f"Delete '{it.title}'?", parent=self.root):
                self.storage.delete_interaction(it.id)
                self.refresh_all()

    # ── View 3: Deep Patterns ────────────────────────────────────────────

    def _render_patterns_view(self, rep: AnalysisReport) -> None:
        scroll = ScrollableFrame(self.view_host, bg=PALETTE["bg_root"])
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.body, bg=PALETTE["bg_root"], padx=22, pady=18)
        body.pack(fill="both", expand=True)

        grid = tk.Frame(body, bg=PALETTE["bg_root"])
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="pat")
        grid.columnconfigure(1, weight=1, uniform="pat")

        # Card 1: Warmth by Channel
        c1 = Card(grid, pad=14)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=(0, 12))
        tk.Label(c1.inner, text="Warmth & Clarity by Channel", bg=PALETTE["bg_card"], fg=PALETTE["text_primary"], font=Fonts.h3()).pack(anchor="w")
        tk.Label(
            c1.inner,
            text="Spots the 'amazing in person, cold over text' gap immediately",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
            font=Fonts.tiny(),
        ).pack(anchor="w", pady=(2, 8))

        ch_chart = HorizontalBarChart(c1.inner)
        ch_chart.pack(fill="x", expand=True)
        ch_chart.set_channel_stats(rep.channel_stats)

        gap_notes: list[str] = []
        if rep.in_person_vs_digital_gap is not None:
            ip, dg, diff = rep.in_person_vs_digital_gap
            sign = "+" if diff >= 0 else ""
            gap_notes.append(f"In-Person ({ip:.1f}) vs Digital ({dg:.1f}): {sign}{diff:.1f}")
        if rep.one_on_one_vs_group_gap is not None:
            o1, gr, diff = rep.one_on_one_vs_group_gap
            sign = "+" if diff >= 0 else ""
            gap_notes.append(f"1-on-1 ({o1:.1f}) vs Group ({gr:.1f}): {sign}{diff:.1f}")
        if gap_notes:
            tk.Label(
                c1.inner,
                text="   |   ".join(gap_notes),
                bg=PALETTE["bg_card_alt"],
                fg=PALETTE["accent"],
                font=Fonts.tiny(),
                padx=8,
                pady=5,
            ).pack(fill="x", pady=(8, 0))

        # Card 2: Reply Delay vs Warmth
        c2 = Card(grid, pad=14)
        c2.grid(row=0, column=1, sticky="nsew", pady=(0, 12))
        tk.Label(c2.inner, text="Reply Speed vs. Warmth", bg=PALETTE["bg_card"], fg=PALETTE["text_primary"], font=Fonts.h3()).pack(anchor="w")
        tk.Label(
            c2.inner,
            text="Distinguishes 'busy/slow texter who still cares' from 'low-effort slow fade'",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
            font=Fonts.tiny(),
        ).pack(anchor="w", pady=(2, 8))

        delay_chart = HorizontalBarChart(c2.inner)
        delay_chart.pack(fill="x", expand=True)
        delay_rows = [
            (
                f"{d.label.split(' (')[0]} (n={d.count})",
                d.avg_warmth,
                5.0,
                f"{d.avg_warmth:.1f}/5 warmth",
                WARMTH_COLORS.get(int(round(d.avg_warmth)), PALETTE["accent"]),
            )
            for d in rep.reply_delay_stats
        ]
        delay_chart.set_custom_rows(
            delay_rows, empty_msg="Log reply speed on text/chat entries to analyze speed vs warmth"
        )

        # Card 3: Initiation & Plan Follow-Through
        c3 = Card(grid, pad=14)
        c3.grid(row=1, column=0, sticky="nsew", padx=(0, 10), pady=(0, 12))
        tk.Label(c3.inner, text="Actions & Reciprocity", bg=PALETTE["bg_card"], fg=PALETTE["text_primary"], font=Fonts.h3()).pack(anchor="w", pady=(0, 8))

        tk.Label(c3.inner, text="Who Initiates Contact", bg=PALETTE["bg_card"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()).pack(anchor="w")
        init_bar = StackedSplitBar(c3.inner)
        init_bar.pack(fill="x", pady=(2, 10))
        init_bar.set_segments(
            [
                ("Her", rep.initiation_counts["her"], PALETTE["green"]),
                ("Mutual", rep.initiation_counts["mutual"], PALETTE["accent"]),
                ("Me", rep.initiation_counts["me"], PALETTE["amber"]),
            ],
            empty_msg="No initiation logs yet",
        )

        tk.Label(c3.inner, text="Plan Outcomes (Words vs Actions)", bg=PALETTE["bg_card"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()).pack(anchor="w")
        plan_bar = StackedSplitBar(c3.inner)
        plan_bar.pack(fill="x", pady=(2, 4))
        plan_bar.set_segments(
            [
                ("Kept / Clear Resched", rep.plan_stats.positive, PALETTE["green"]),
                ("Vague / Cancelled", rep.plan_stats.negative, PALETTE["rose"]),
                ("Declined Clearly", rep.plan_stats.declined_clear, PALETTE["purple"]),
            ],
            empty_msg="Log plan outcomes when scheduling meetups",
        )

        # Card 4: Headspace & Overthinking Reality Check
        c4 = Card(grid, pad=14)
        c4.grid(row=1, column=1, sticky="nsew", pady=(0, 12))
        tk.Label(c4.inner, text="Self-Bias / Headspace Reality Check", bg=PALETTE["bg_card"], fg=PALETTE["text_primary"], font=Fonts.h3()).pack(anchor="w")
        tk.Label(
            c4.inner,
            text="Compares your warmth ratings across calm vs anxious check-ins",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_muted"],
            font=Fonts.tiny(),
        ).pack(anchor="w", pady=(2, 10))

        bc = rep.bias_check
        bias_rows = []
        if bc.calm_avg is not None:
            bias_rows.append(("Calm / Grounded", bc.calm_avg, 5.0, f"{bc.calm_avg:.1f}/5", PALETTE["green"]))
        if bc.neutral_avg is not None:
            bias_rows.append(("Neutral", bc.neutral_avg, 5.0, f"{bc.neutral_avg:.1f}/5", PALETTE["accent"]))
        if bc.anxious_avg is not None:
            bias_rows.append((f"Anxious (n={bc.anxious_count})", bc.anxious_avg, 5.0, f"{bc.anxious_avg:.1f}/5", PALETTE["amber"]))

        bias_chart = HorizontalBarChart(c4.inner, height=115)
        bias_chart.pack(fill="x")
        bias_chart.set_custom_rows(bias_rows, empty_msg="Log your headspace when adding entries")

        WrappingLabel(
            c4.inner,
            text=bc.note,
            bg=PALETTE["bg_card_alt"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small(),
            padx=10,
            pady=8,
        ).pack(fill="x", pady=(8, 0))

        # Full-width Card 5: Recurring Signal Tags
        c5 = Card(body, pad=14)
        c5.pack(fill="x")
        tk.Label(c5.inner, text="Top Recurring Signal Tags", bg=PALETTE["bg_card"], fg=PALETTE["text_primary"], font=Fonts.h3()).pack(anchor="w", pady=(0, 10))

        tag_cols = tk.Frame(c5.inner, bg=PALETTE["bg_card"])
        tag_cols.pack(fill="x")
        for idx, (title, items, fg, soft_bg) in enumerate(
            (
                ("Warm / Green Signals", rep.tag_summary.top_warm, PALETTE["green"], PALETTE["green_soft"]),
                ("Ambiguous / Mixed Signals", rep.tag_summary.top_mixed, PALETTE["amber"], PALETTE["amber_soft"]),
                ("Cooling / Red Signals", rep.tag_summary.top_cooling, PALETTE["rose"], PALETTE["rose_soft"]),
            )
        ):
            tag_cols.columnconfigure(idx, weight=1, uniform="tags")
            col_box = tk.Frame(tag_cols, bg=PALETTE["bg_card_alt"], padx=10, pady=10)
            col_box.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0))
            tk.Label(col_box, text=title, bg=PALETTE["bg_card_alt"], fg=fg, font=Fonts.small_bold()).pack(anchor="w", pady=(0, 6))
            if not items:
                tk.Label(col_box, text="None logged yet", bg=PALETTE["bg_card_alt"], fg=PALETTE["text_muted"], font=Fonts.tiny()).pack(anchor="w")
            else:
                for tag_name, cnt in items:
                    r = tk.Frame(col_box, bg=PALETTE["bg_card_alt"])
                    r.pack(fill="x", pady=2)
                    tk.Label(r, text=tag_name, bg=PALETTE["bg_card_alt"], fg=PALETTE["text_primary"], font=Fonts.small()).pack(side="left")
                    tk.Label(r, text=f"×{cnt}", bg=soft_bg, fg=fg, font=Fonts.tiny(), padx=6, pady=1).pack(side="right")

    # ── View 4: Compare People ───────────────────────────────────────────

    def _render_compare_view(self) -> None:
        scroll = ScrollableFrame(self.view_host, bg=PALETTE["bg_root"])
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.body, bg=PALETTE["bg_root"], padx=22, pady=18)
        body.pack(fill="both", expand=True)

        ordered_reports = [self.reports[p.id] for p in self.people if p.id is not None and p.id in self.reports]

        chart_card = Card(body, pad=14)
        chart_card.pack(fill="x", pady=(0, 14))
        tk.Label(
            chart_card.inner,
            text="Side-by-Side Comparison (Click any person to open their Dashboard)",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_primary"],
            font=Fonts.h3(),
        ).pack(anchor="w", pady=(0, 6))
        cmp_chart = ComparePeopleChart(
            chart_card.inner,
            on_select_person=lambda pid: self.select_person(pid, go_dashboard=True),
        )
        cmp_chart.pack(fill="x", expand=True)
        cmp_chart.set_reports(ordered_reports)

        table_card = Card(body, pad=10)
        table_card.pack(fill="x")
        tk.Label(
            table_card.inner,
            text="Detailed Metrics Table (Double-click a row to view)",
            bg=PALETTE["bg_card"],
            fg=PALETTE["text_primary"],
            font=Fonts.h3(),
        ).pack(anchor="w", pady=(0, 8))

        cols = ("name", "role", "logs", "warmth", "interest", "mixed", "consistency", "plans", "init", "trend")
        tree = ttk.Treeview(
            table_card.inner,
            columns=cols,
            show="headings",
            style="Dark.Treeview",
            height=max(4, min(12, len(ordered_reports))),
        )
        col_defs = [
            ("name", "Person", 155),
            ("role", "Role", 95),
            ("logs", "Logs", 55),
            ("warmth", "Avg Warmth", 92),
            ("interest", "Interest", 74),
            ("mixed", "Mixed Index", 88),
            ("consistency", "Consistency", 88),
            ("plans", "Follow-Thru", 86),
            ("init", "Her Init %", 80),
            ("trend", "Trend", 105),
        ]
        for cid, label, width in col_defs:
            tree.heading(cid, text=label, anchor="w")
            tree.column(cid, width=width, anchor="w")

        for rep in ordered_reports:
            role = "★ Primary" if rep.person.is_primary else ("Baseline" if rep.person.is_baseline else "Tracked")
            has_d = rep.total_count > 0
            ft = f"{rep.plan_stats.follow_through_rate:.0f}%" if rep.plan_stats.follow_through_rate is not None else "—"
            init_s = f"{rep.initiation_her_pct:.0f}%" if rep.initiation_her_pct is not None else "—"
            tree.insert(
                "",
                "end",
                iid=str(rep.person.id),
                values=(
                    rep.person.name,
                    role,
                    rep.total_count,
                    f"{rep.avg_warmth:.1f}/5" if has_d else "—",
                    f"{rep.interest_score}/100" if has_d else "—",
                    f"{rep.mixed_signal_index}/100" if has_d else "—",
                    f"{rep.consistency_score}/100" if has_d else "—",
                    ft,
                    init_s,
                    rep.trend_label if has_d else "—",
                ),
            )

        tree.pack(fill="x", expand=True)

        def _jump(_e):
            sel = tree.selection()
            if sel:
                self.select_person(int(sel[0]), go_dashboard=True)

        tree.bind("<Double-1>", _jump)

    # ── User Actions & Dialogs ───────────────────────────────────────────

    def open_add_person(self) -> None:
        dlg = PersonDialog(self.root, default_primary=len(self.people) == 0)
        self.root.wait_window(dlg)
        if dlg.result is not None:
            saved = self.storage.save_person(dlg.result)
            self.selected_person_id = saved.id
            self.refresh_all()

    def open_edit_person(self) -> None:
        person = self._selected_person()
        if person is None:
            return
        dlg = PersonDialog(self.root, person=person)
        self.root.wait_window(dlg)
        if dlg.result is not None:
            self.storage.save_person(dlg.result)
            self.refresh_all()

    def pin_selected_person(self) -> None:
        person = self._selected_person()
        if person is None or person.id is None:
            return
        self.storage.set_primary_person(person.id)
        self.refresh_all()

    def delete_selected_person(self) -> None:
        person = self._selected_person()
        if person is None or person.id is None:
            return
        if messagebox.askyesno(
            "Delete Profile",
            f"Delete '{person.name}' and all of their logged interactions?",
            parent=self.root,
        ):
            self.storage.delete_person(person.id)
            self.selected_person_id = None
            self.refresh_all()

    def open_add_interaction(self) -> None:
        if not self.people:
            if messagebox.askyesno(
                "Add Person First",
                "You haven't added anyone to track yet. Add a person now?",
                parent=self.root,
            ):
                self.open_add_person()
                if not self.people:
                    return
            else:
                return

        pid = self.selected_person_id or self.people[0].id
        if pid is None:
            return
        dlg = InteractionDialog(self.root, self.people, selected_person_id=pid)
        self.root.wait_window(dlg)
        if dlg.result is not None:
            self.storage.save_interaction(dlg.result)
            self.selected_person_id = dlg.result.person_id
            self.refresh_all()

    def open_edit_interaction_by_id(self, interaction_id: int) -> None:
        item = self.storage.get_interaction(interaction_id)
        if item is None:
            return
        dlg = InteractionDialog(
            self.root,
            self.people,
            selected_person_id=item.person_id,
            interaction=item,
        )
        self.root.wait_window(dlg)
        if dlg.deleted:
            self.storage.delete_interaction(interaction_id)
            self.refresh_all()
        elif dlg.result is not None:
            self.storage.save_interaction(dlg.result)
            self.selected_person_id = dlg.result.person_id
            self.refresh_all()

    def toggle_demo_data(self) -> None:
        if self.storage.has_demo_data():
            if messagebox.askyesno(
                "Remove Demo Profiles",
                "Remove all [Demo] profiles and their sample interactions? Your real profiles stay untouched.",
                parent=self.root,
            ):
                self.storage.clear_demo_data()
                self.refresh_all()
        else:
            seeded = self.storage.seed_demo_data()
            if seeded and seeded[0].id is not None:
                self.selected_person_id = seeded[0].id
            self.refresh_all()

    def export_json(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export SignalScope Journal as JSON",
            defaultextension=".json",
            initialfile="signalscope_export.json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if path:
            self.storage.export_json(path)
            messagebox.showinfo("Export Complete", f"Saved JSON export to:\n{path}", parent=self.root)

    def export_csv(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export SignalScope Interactions as CSV",
            defaultextension=".csv",
            initialfile="signalscope_interactions.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if path:
            self.storage.export_csv(path)
            messagebox.showinfo("Export Complete", f"Saved CSV export to:\n{path}", parent=self.root)

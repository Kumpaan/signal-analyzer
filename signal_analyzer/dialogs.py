"""Modal dialogs for adding/editing people and logging interactions."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime, timedelta
from tkinter import messagebox, ttk
from typing import Optional

from .models import (
    CHANNELS,
    CLARITY_LABELS,
    INITIATORS,
    Interaction,
    PLAN_OUTCOMES,
    Person,
    REPLY_DELAYS,
    SIGNAL_TAGS,
    USER_STATES,
    WARMTH_LABELS,
)
from .theme import Fonts, PALETTE, ScrollableFrame, WARMTH_COLORS, make_button


class PersonDialog(tk.Toplevel):
    """Modal dialog to create or edit a tracked person."""

    def __init__(
        self,
        parent: tk.Misc,
        person: Optional[Person] = None,
        default_primary: bool = False,
    ) -> None:
        super().__init__(parent)
        self.result: Optional[Person] = None
        self._existing = person

        self.title("Edit Person" if person else "Add Person")
        self.configure(bg=PALETTE["bg_root"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.resizable(False, False)

        container = tk.Frame(self, bg=PALETTE["bg_root"], padx=22, pady=18)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text="Edit Person Profile" if person else "Add Someone to Track",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_primary"],
            font=Fonts.h2(),
        ).pack(anchor="w", pady=(0, 12))

        # Name
        tk.Label(
            container, text="Name / Nickname *", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()
        ).pack(anchor="w")
        self.name_var = tk.StringVar(value=person.name if person else "")
        name_entry = ttk.Entry(container, textvariable=self.name_var, width=42)
        name_entry.pack(fill="x", pady=(4, 12))
        name_entry.focus_set()

        # Context
        tk.Label(
            container,
            text="How you know her / context (optional)",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small_bold(),
        ).pack(anchor="w")
        self.ctx_var = tk.StringVar(value=person.relationship_context if person else "")
        ttk.Entry(container, textvariable=self.ctx_var, width=42).pack(fill="x", pady=(4, 12))

        # Flags
        self.primary_var = tk.BooleanVar(value=person.is_primary if person else default_primary)
        self.baseline_var = tk.BooleanVar(value=person.is_baseline if person else False)

        flags_frame = tk.Frame(container, bg=PALETTE["bg_root"])
        flags_frame.pack(fill="x", pady=(0, 12))

        tk.Checkbutton(
            flags_frame,
            text="★ Primary Focus (pin to top as main person)",
            variable=self.primary_var,
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_primary"],
            activebackground=PALETTE["bg_root"],
            activeforeground=PALETTE["text_primary"],
            selectcolor=PALETTE["bg_input"],
            font=Fonts.small(),
        ).pack(anchor="w")

        tk.Checkbutton(
            flags_frame,
            text="Baseline / Reference person (e.g., clear friend or consistent match for comparison)",
            variable=self.baseline_var,
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            activebackground=PALETTE["bg_root"],
            activeforeground=PALETTE["text_primary"],
            selectcolor=PALETTE["bg_input"],
            font=Fonts.small(),
        ).pack(anchor="w", pady=(4, 0))

        # Notes
        tk.Label(
            container, text="Background notes (optional)", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()
        ).pack(anchor="w")
        self.notes_text = tk.Text(
            container,
            height=4,
            width=44,
            bg=PALETTE["bg_input"],
            fg=PALETTE["text_primary"],
            insertbackground=PALETTE["text_primary"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            highlightcolor=PALETTE["accent"],
            font=Fonts.body(),
            wrap="word",
            padx=8,
            pady=6,
        )
        if person and person.notes:
            self.notes_text.insert("1.0", person.notes)
        self.notes_text.pack(fill="x", pady=(4, 16))

        # Buttons
        btn_row = tk.Frame(container, bg=PALETTE["bg_root"])
        btn_row.pack(fill="x")
        make_button(btn_row, "Cancel", self.destroy, variant="secondary").pack(side="right")
        make_button(btn_row, "Save Profile", self._save, variant="primary").pack(side="right", padx=(0, 8))

        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Control-s>", lambda _e: self._save())
        self._center_over_parent(parent)

    def _center_over_parent(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        top = parent.winfo_toplevel()
        px, py = top.winfo_rootx(), top.winfo_rooty()
        pw, ph = top.winfo_width(), top.winfo_height()
        w, h = self.winfo_width(), self.winfo_height()
        x = max(20, px + (pw - w) // 2)
        y = max(20, py + (ph - h) // 2)
        self.geometry(f"+{x}+{y}")

    def _save(self) -> None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("Name Required", "Please enter a name or nickname.", parent=self)
            return
        self.result = Person(
            id=self._existing.id if self._existing else None,
            name=name,
            relationship_context=self.ctx_var.get().strip(),
            is_primary=self.primary_var.get(),
            is_baseline=self.baseline_var.get(),
            is_demo=self._existing.is_demo if self._existing else False,
            notes=self.notes_text.get("1.0", "end").strip(),
            created_at=self._existing.created_at if self._existing else "",
        )
        self.destroy()


class InteractionDialog(tk.Toplevel):
    """Fast, tactile modal dialog for logging or editing an interaction."""

    def __init__(
        self,
        parent: tk.Misc,
        people: list[Person],
        selected_person_id: int,
        interaction: Optional[Interaction] = None,
    ) -> None:
        super().__init__(parent)
        self.result: Optional[Interaction] = None
        self.deleted: bool = False
        self._existing = interaction
        self._people = people

        self.title("Edit Interaction" if interaction else "Log New Interaction")
        self.configure(bg=PALETTE["bg_root"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.geometry("760x740")
        self.minsize(680, 600)

        # Scrollable body + fixed footer
        scroll = ScrollableFrame(self, bg=PALETTE["bg_root"])
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.body, bg=PALETTE["bg_root"], padx=22, pady=16)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text="Edit Logged Interaction" if interaction else "Log Interaction",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_primary"],
            font=Fonts.h2(),
        ).pack(anchor="w", pady=(0, 12))

        # Row 1: Person + Timestamp + quick time buttons
        row1 = tk.Frame(body, bg=PALETTE["bg_root"])
        row1.pack(fill="x", pady=(0, 12))

        left1 = tk.Frame(row1, bg=PALETTE["bg_root"])
        left1.pack(side="left", fill="x", expand=True, padx=(0, 12))
        tk.Label(left1, text="Person *", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()).pack(anchor="w")
        self._person_map = {f"{'★ ' if p.is_primary else ''}{p.name}": p.id for p in people if p.id is not None}
        person_labels = list(self._person_map.keys())
        default_p_label = next(
            (lbl for lbl, pid in self._person_map.items() if pid == (interaction.person_id if interaction else selected_person_id)),
            person_labels[0] if person_labels else "",
        )
        self.person_var = tk.StringVar(value=default_p_label)
        ttk.Combobox(left1, textvariable=self.person_var, values=person_labels, state="readonly").pack(fill="x", pady=(4, 0))

        right1 = tk.Frame(row1, bg=PALETTE["bg_root"])
        right1.pack(side="left", fill="x", expand=True)
        ts_hdr = tk.Frame(right1, bg=PALETTE["bg_root"])
        ts_hdr.pack(fill="x")
        tk.Label(ts_hdr, text="Date & Time (YYYY-MM-DD HH:MM)", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()).pack(side="left")
        for lbl, delta_hrs in (("Now", 0), ("-2h", 2), ("Yesterday", 24)):
            b = tk.Label(
                ts_hdr,
                text=lbl,
                bg=PALETTE["bg_card_alt"],
                fg=PALETTE["accent"],
                font=Fonts.tiny(),
                padx=6,
                pady=1,
                cursor="hand2",
            )
            b.pack(side="right", padx=(4, 0))
            b.bind("<Button-1>", lambda _e, hrs=delta_hrs: self._set_time_ago(hrs))

        default_ts = interaction.timestamp if interaction else datetime.now().strftime("%Y-%m-%d %H:%M")
        self.ts_var = tk.StringVar(value=default_ts)
        ttk.Entry(right1, textvariable=self.ts_var).pack(fill="x", pady=(4, 0))

        # Row 2: Title / Short Summary
        tk.Label(
            body,
            text="What happened? (short summary) *",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small_bold(),
        ).pack(anchor="w")
        self.title_var = tk.StringVar(value=interaction.title if interaction else "")
        title_entry = ttk.Entry(body, textvariable=self.title_var)
        title_entry.pack(fill="x", pady=(4, 12))
        title_entry.focus_set()

        # Row 3: Channel + Who Initiated
        row3 = tk.Frame(body, bg=PALETTE["bg_root"])
        row3.pack(fill="x", pady=(0, 12))

        left3 = tk.Frame(row3, bg=PALETTE["bg_root"])
        left3.pack(side="left", fill="x", expand=True, padx=(0, 12))
        tk.Label(left3, text="Channel / Setting", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()).pack(anchor="w")
        self._channel_by_label = {lbl: key for key, lbl in CHANNELS}
        self._channel_labels = [lbl for _, lbl in CHANNELS]
        cur_ch = interaction.channel if interaction else "text"
        cur_ch_lbl = next((lbl for k, lbl in CHANNELS if k == cur_ch), self._channel_labels[0])
        self.channel_var = tk.StringVar(value=cur_ch_lbl)
        ttk.Combobox(left3, textvariable=self.channel_var, values=self._channel_labels, state="readonly").pack(fill="x", pady=(4, 0))

        right3 = tk.Frame(row3, bg=PALETTE["bg_root"])
        right3.pack(side="left", fill="x", expand=True)
        tk.Label(right3, text="Who Initiated?", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()).pack(anchor="w")
        self.initiator_var = tk.StringVar(value=interaction.initiator if interaction else "me")
        init_pills = tk.Frame(right3, bg=PALETTE["bg_root"])
        init_pills.pack(fill="x", pady=(4, 0))
        self._init_btns: dict[str, tk.Button] = {}
        for key, lbl in INITIATORS:
            btn = tk.Button(
                init_pills,
                text=lbl,
                command=lambda k=key: self._select_initiator(k),
                relief="flat",
                bd=0,
                cursor="hand2",
                padx=8,
                pady=6,
                font=Fonts.small_bold(),
            )
            btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
            self._init_btns[key] = btn
        self._refresh_initiator_pills()

        # Row 4: Warmth rating pills (1..5)
        self.warmth_var = tk.IntVar(value=interaction.warmth if interaction else 3)
        tk.Label(
            body,
            text="Warmth / Interest Level (how warm, engaged, or flirty was she?)",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small_bold(),
        ).pack(anchor="w")
        warmth_row = tk.Frame(body, bg=PALETTE["bg_root"])
        warmth_row.pack(fill="x", pady=(4, 12))
        self._warmth_btns: dict[int, tk.Button] = {}
        for score in range(1, 6):
            btn = tk.Button(
                warmth_row,
                text=f"{score}\n{WARMTH_LABELS[score].split(' / ')[0]}",
                command=lambda s=score: self._select_warmth(s),
                relief="flat",
                bd=0,
                cursor="hand2",
                pady=6,
                font=Fonts.small_bold(),
            )
            btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
            self._warmth_btns[score] = btn
        self._refresh_warmth_pills()

        # Row 5: Clarity rating pills (1..5)
        self.clarity_var = tk.IntVar(value=interaction.clarity if interaction else 3)
        tk.Label(
            body,
            text="Signal Clarity (how easy was her intent to read?)",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small_bold(),
        ).pack(anchor="w")
        clarity_row = tk.Frame(body, bg=PALETTE["bg_root"])
        clarity_row.pack(fill="x", pady=(4, 12))
        self._clarity_btns: dict[int, tk.Button] = {}
        for score in range(1, 6):
            short = CLARITY_LABELS[score]
            btn = tk.Button(
                clarity_row,
                text=f"{score}\n{short}",
                command=lambda s=score: self._select_clarity(s),
                relief="flat",
                bd=0,
                cursor="hand2",
                pady=6,
                font=Fonts.tiny(),
            )
            btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
            self._clarity_btns[score] = btn
        self._refresh_clarity_pills()

        # Row 6: Reply Delay + Plan Outcome
        row6 = tk.Frame(body, bg=PALETTE["bg_root"])
        row6.pack(fill="x", pady=(0, 12))

        left6 = tk.Frame(row6, bg=PALETTE["bg_root"])
        left6.pack(side="left", fill="x", expand=True, padx=(0, 12))
        tk.Label(left6, text="Reply Speed (if texting/async)", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()).pack(anchor="w")
        self._delay_by_label = {lbl: key for key, lbl in REPLY_DELAYS}
        cur_delay = interaction.reply_delay if interaction else "na"
        cur_delay_lbl = next((lbl for k, lbl in REPLY_DELAYS if k == cur_delay), REPLY_DELAYS[0][1])
        self.delay_var = tk.StringVar(value=cur_delay_lbl)
        ttk.Combobox(left6, textvariable=self.delay_var, values=[lbl for _, lbl in REPLY_DELAYS], state="readonly").pack(fill="x", pady=(4, 0))

        right6 = tk.Frame(row6, bg=PALETTE["bg_root"])
        right6.pack(side="left", fill="x", expand=True)
        tk.Label(right6, text="Plan Outcome (if plans were made)", bg=PALETTE["bg_root"], fg=PALETTE["text_secondary"], font=Fonts.small_bold()).pack(anchor="w")
        self._plan_by_label = {lbl: key for key, lbl in PLAN_OUTCOMES}
        cur_plan = interaction.plan_outcome if interaction else "na"
        cur_plan_lbl = next((lbl for k, lbl in PLAN_OUTCOMES if k == cur_plan), PLAN_OUTCOMES[0][1])
        self.plan_var = tk.StringVar(value=cur_plan_lbl)
        ttk.Combobox(right6, textvariable=self.plan_var, values=[lbl for _, lbl in PLAN_OUTCOMES], state="readonly").pack(fill="x", pady=(4, 0))

        # Row 7: My Headspace (Bias check)
        tk.Label(
            body,
            text="Your Own Headspace While Logging (optional self-bias check)",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small_bold(),
        ).pack(anchor="w")
        self.state_var = tk.StringVar(value=interaction.user_state if interaction else "neutral")
        state_row = tk.Frame(body, bg=PALETTE["bg_root"])
        state_row.pack(fill="x", pady=(4, 14))
        self._state_btns: dict[str, tk.Button] = {}
        for key, lbl in USER_STATES:
            btn = tk.Button(
                state_row,
                text=lbl,
                command=lambda k=key: self._select_state(k),
                relief="flat",
                bd=0,
                cursor="hand2",
                pady=5,
                font=Fonts.small(),
            )
            btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
            self._state_btns[key] = btn
        self._refresh_state_pills()

        # Row 8: Signal Tag Chips
        tk.Label(
            body,
            text="Signal Tags (click all that apply)",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small_bold(),
        ).pack(anchor="w", pady=(0, 6))

        self._selected_tags: set[str] = set(interaction.tags if interaction else [])
        self._tag_btns: dict[str, tuple[tk.Button, str]] = {}

        tag_sections = [
            ("warm", "Warm / Green Signals", PALETTE["green"], PALETTE["green_soft"]),
            ("mixed", "Ambiguous / Mixed Signals", PALETTE["amber"], PALETTE["amber_soft"]),
            ("cooling", "Cooling / Red Signals", PALETTE["rose"], PALETTE["rose_soft"]),
        ]
        for cat_key, heading, fg_col, _soft_col in tag_sections:
            sec = tk.Frame(body, bg=PALETTE["bg_card"], padx=10, pady=8)
            sec.pack(fill="x", pady=(0, 8))
            tk.Label(sec, text=heading, bg=PALETTE["bg_card"], fg=fg_col, font=Fonts.tiny()).pack(anchor="w", pady=(0, 4))
            grid = tk.Frame(sec, bg=PALETTE["bg_card"])
            grid.pack(fill="x")
            tags = SIGNAL_TAGS[cat_key]
            cols = 3
            for i, tag in enumerate(tags):
                r, c = divmod(i, cols)
                btn = tk.Button(
                    grid,
                    text=tag,
                    command=lambda t=tag: self._toggle_tag(t),
                    relief="flat",
                    bd=0,
                    cursor="hand2",
                    padx=6,
                    pady=4,
                    font=Fonts.tiny(),
                    anchor="w",
                )
                btn.grid(row=r, column=c, sticky="ew", padx=3, pady=3)
                grid.columnconfigure(c, weight=1)
                self._tag_btns[tag] = (btn, cat_key)
        self._refresh_tag_chips()

        # Row 9: Notes
        tk.Label(
            body,
            text="Detailed Notes / Exact Quotes / Context",
            bg=PALETTE["bg_root"],
            fg=PALETTE["text_secondary"],
            font=Fonts.small_bold(),
        ).pack(anchor="w", pady=(4, 4))
        self.notes_text = tk.Text(
            body,
            height=4,
            bg=PALETTE["bg_input"],
            fg=PALETTE["text_primary"],
            insertbackground=PALETTE["text_primary"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            highlightcolor=PALETTE["accent"],
            font=Fonts.body(),
            wrap="word",
            padx=8,
            pady=6,
        )
        if interaction and interaction.notes:
            self.notes_text.insert("1.0", interaction.notes)
        self.notes_text.pack(fill="x", pady=(0, 8))

        # Fixed footer
        footer = tk.Frame(self, bg=PALETTE["bg_sidebar"], padx=22, pady=12)
        footer.pack(fill="x", side="bottom")
        if interaction is not None:
            make_button(footer, "Delete Entry", self._delete, variant="danger").pack(side="left")
        make_button(footer, "Cancel", self.destroy, variant="secondary").pack(side="right")
        make_button(footer, "Save Interaction (Ctrl+S)", self._save, variant="primary").pack(side="right", padx=(0, 8))

        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Control-s>", lambda _e: self._save())
        self._center_over_parent(parent)

    def _center_over_parent(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        top = parent.winfo_toplevel()
        px, py = top.winfo_rootx(), top.winfo_rooty()
        pw, ph = top.winfo_width(), top.winfo_height()
        w, h = self.winfo_width(), self.winfo_height()
        x = max(20, px + (pw - w) // 2)
        y = max(20, py + (ph - h) // 2)
        self.geometry(f"+{x}+{y}")

    def _set_time_ago(self, hours: int) -> None:
        dt = datetime.now() - timedelta(hours=hours)
        self.ts_var.set(dt.strftime("%Y-%m-%d %H:%M"))

    def _select_initiator(self, key: str) -> None:
        self.initiator_var.set(key)
        self._refresh_initiator_pills()

    def _refresh_initiator_pills(self) -> None:
        cur = self.initiator_var.get()
        for key, btn in self._init_btns.items():
            if key == cur:
                btn.configure(bg=PALETTE["accent_dark"], fg=PALETTE["white"])
            else:
                btn.configure(bg=PALETTE["bg_card_alt"], fg=PALETTE["text_secondary"])

    def _select_warmth(self, score: int) -> None:
        self.warmth_var.set(score)
        self._refresh_warmth_pills()

    def _refresh_warmth_pills(self) -> None:
        cur = self.warmth_var.get()
        for score, btn in self._warmth_btns.items():
            if score == cur:
                btn.configure(bg=WARMTH_COLORS[score], fg="#09111f")
            else:
                btn.configure(bg=PALETTE["bg_card_alt"], fg=PALETTE["text_secondary"])

    def _select_clarity(self, score: int) -> None:
        self.clarity_var.set(score)
        self._refresh_clarity_pills()

    def _refresh_clarity_pills(self) -> None:
        cur = self.clarity_var.get()
        for score, btn in self._clarity_btns.items():
            if score == cur:
                btn.configure(bg=PALETTE["purple"], fg="#09111f")
            else:
                btn.configure(bg=PALETTE["bg_card_alt"], fg=PALETTE["text_secondary"])

    def _select_state(self, key: str) -> None:
        self.state_var.set(key)
        self._refresh_state_pills()

    def _refresh_state_pills(self) -> None:
        cur = self.state_var.get()
        color_map = {
            "calm": (PALETTE["green_soft"], PALETTE["green"]),
            "neutral": (PALETTE["accent_soft"], PALETTE["accent"]),
            "anxious": (PALETTE["amber_soft"], PALETTE["amber"]),
        }
        for key, btn in self._state_btns.items():
            if key == cur:
                bg, fg = color_map[key]
                btn.configure(bg=bg, fg=fg)
            else:
                btn.configure(bg=PALETTE["bg_card_alt"], fg=PALETTE["text_secondary"])

    def _toggle_tag(self, tag: str) -> None:
        if tag in self._selected_tags:
            self._selected_tags.remove(tag)
        else:
            self._selected_tags.add(tag)
        self._refresh_tag_chips()

    def _refresh_tag_chips(self) -> None:
        active_colors = {
            "warm": (PALETTE["green_soft"], PALETTE["green"]),
            "mixed": (PALETTE["amber_soft"], PALETTE["amber"]),
            "cooling": (PALETTE["rose_soft"], PALETTE["rose"]),
        }
        for tag, (btn, cat) in self._tag_btns.items():
            if tag in self._selected_tags:
                bg, fg = active_colors[cat]
                btn.configure(bg=bg, fg=fg, text=f"✓ {tag}")
            else:
                btn.configure(bg=PALETTE["bg_input"], fg=PALETTE["text_secondary"], text=tag)

    def _delete(self) -> None:
        if messagebox.askyesno("Delete Interaction", "Delete this logged interaction permanently?", parent=self):
            self.deleted = True
            self.destroy()

    def _save(self) -> None:
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("Summary Required", "Please enter a brief summary of what happened.", parent=self)
            return

        ts_text = self.ts_var.get().strip()
        valid_ts = None
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(ts_text, fmt)
                valid_ts = dt.strftime("%Y-%m-%d %H:%M")
                break
            except ValueError:
                continue
        if valid_ts is None:
            messagebox.showwarning(
                "Invalid Date/Time",
                "Use format YYYY-MM-DD HH:MM (for example: 2026-12-20 19:30).",
                parent=self,
            )
            return

        pid = self._person_map.get(self.person_var.get())
        if pid is None:
            messagebox.showwarning("Person Required", "Please select a person.", parent=self)
            return

        # Keep deterministic tag ordering
        ordered_tags = [
            tag
            for cat in ("warm", "mixed", "cooling")
            for tag in SIGNAL_TAGS[cat]
            if tag in self._selected_tags
        ]

        self.result = Interaction(
            id=self._existing.id if self._existing else None,
            person_id=pid,
            timestamp=valid_ts,
            title=title,
            channel=self._channel_by_label.get(self.channel_var.get(), "text"),
            initiator=self.initiator_var.get(),
            warmth=self.warmth_var.get(),
            clarity=self.clarity_var.get(),
            reply_delay=self._delay_by_label.get(self.delay_var.get(), "na"),
            plan_outcome=self._plan_by_label.get(self.plan_var.get(), "na"),
            user_state=self.state_var.get(),
            tags=ordered_tags,
            notes=self.notes_text.get("1.0", "end").strip(),
            created_at=self._existing.created_at if self._existing else "",
        )
        self.destroy()

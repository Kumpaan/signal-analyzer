"""Dark slate visual theme, typography, and reusable Tkinter widgets."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Optional


PALETTE = {
    "bg_root": "#0f172a",
    "bg_sidebar": "#0b1120",
    "bg_card": "#1e293b",
    "bg_card_alt": "#263348",
    "bg_input": "#131c2e",
    "bg_hover": "#2d3c54",
    "border": "#334155",
    "border_subtle": "#243044",
    "text_primary": "#f1f5f9",
    "text_secondary": "#94a3b8",
    "text_muted": "#64748b",
    "accent": "#38bdf8",
    "accent_dark": "#0284c7",
    "accent_soft": "#16324a",
    "purple": "#a78bfa",
    "purple_soft": "#2d234a",
    "green": "#34d399",
    "green_soft": "#12382c",
    "amber": "#fbbf24",
    "amber_soft": "#3d2f12",
    "rose": "#fb7185",
    "rose_soft": "#421b28",
    "white": "#ffffff",
}

WARMTH_COLORS: dict[int, str] = {
    1: "#fb7185",
    2: "#fb923c",
    3: "#fbbf24",
    4: "#38bdf8",
    5: "#34d399",
}


def pick_font_family(root: tk.Misc) -> tuple[str, str]:
    """Select clean sans-serif and monospace system fonts."""
    available = set(tkfont.families(root))
    sans = "DejaVu Sans"
    for candidate in ("Ubuntu", "Inter", "Cantarell", "Noto Sans", "Segoe UI", "Liberation Sans"):
        if candidate in available:
            sans = candidate
            break
    mono = "DejaVu Sans Mono"
    for candidate in ("JetBrains Mono", "Ubuntu Mono", "Fira Code", "Consolas"):
        if candidate in available:
            mono = candidate
            break
    return sans, mono


class Fonts:
    sans: str = "DejaVu Sans"
    mono: str = "DejaVu Sans Mono"

    @classmethod
    def init(cls, root: tk.Misc) -> None:
        cls.sans, cls.mono = pick_font_family(root)

    @classmethod
    def h1(cls) -> tuple[str, int, str]:
        return (cls.sans, 18, "bold")

    @classmethod
    def h2(cls) -> tuple[str, int, str]:
        return (cls.sans, 13, "bold")

    @classmethod
    def h3(cls) -> tuple[str, int, str]:
        return (cls.sans, 11, "bold")

    @classmethod
    def body(cls) -> tuple[str, int]:
        return (cls.sans, 10)

    @classmethod
    def body_bold(cls) -> tuple[str, int, str]:
        return (cls.sans, 10, "bold")

    @classmethod
    def small(cls) -> tuple[str, int]:
        return (cls.sans, 9)

    @classmethod
    def small_bold(cls) -> tuple[str, int, str]:
        return (cls.sans, 9, "bold")

    @classmethod
    def tiny(cls) -> tuple[str, int]:
        return (cls.sans, 8)

    @classmethod
    def kpi(cls) -> tuple[str, int, str]:
        return (cls.sans, 24, "bold")

    @classmethod
    def code(cls) -> tuple[str, int]:
        return (cls.mono, 9)


def apply_theme(root: tk.Tk) -> None:
    """Configure ttk styles and global tk options for a cohesive dark UI."""
    Fonts.init(root)
    root.configure(bg=PALETTE["bg_root"])
    root.option_add("*Font", Fonts.body())
    root.option_add("*TCombobox*Listbox.background", PALETTE["bg_card"])
    root.option_add("*TCombobox*Listbox.foreground", PALETTE["text_primary"])
    root.option_add("*TCombobox*Listbox.selectBackground", PALETTE["accent_dark"])
    root.option_add("*TCombobox*Listbox.selectForeground", PALETTE["white"])

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    style.configure(
        ".",
        background=PALETTE["bg_root"],
        foreground=PALETTE["text_primary"],
        fieldbackground=PALETTE["bg_input"],
        bordercolor=PALETTE["border"],
        troughcolor=PALETTE["bg_sidebar"],
        font=Fonts.body(),
    )

    style.configure("TFrame", background=PALETTE["bg_root"])
    style.configure("Card.TFrame", background=PALETTE["bg_card"])
    style.configure("Sidebar.TFrame", background=PALETTE["bg_sidebar"])

    style.configure(
        "TLabel",
        background=PALETTE["bg_root"],
        foreground=PALETTE["text_primary"],
    )
    style.configure(
        "Card.TLabel",
        background=PALETTE["bg_card"],
        foreground=PALETTE["text_primary"],
    )
    style.configure(
        "Muted.TLabel",
        background=PALETTE["bg_card"],
        foreground=PALETTE["text_secondary"],
        font=Fonts.small(),
    )

    style.configure(
        "TEntry",
        fieldbackground=PALETTE["bg_input"],
        foreground=PALETTE["text_primary"],
        insertcolor=PALETTE["text_primary"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        padding=(8, 6),
    )
    style.map("TEntry", bordercolor=[("focus", PALETTE["accent"])])

    style.configure(
        "TCombobox",
        fieldbackground=PALETTE["bg_input"],
        background=PALETTE["bg_card_alt"],
        foreground=PALETTE["text_primary"],
        arrowcolor=PALETTE["text_secondary"],
        bordercolor=PALETTE["border"],
        padding=(8, 5),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", PALETTE["bg_input"])],
        foreground=[("readonly", PALETTE["text_primary"])],
        bordercolor=[("focus", PALETTE["accent"])],
    )

    style.configure(
        "Vertical.TScrollbar",
        background=PALETTE["bg_card_alt"],
        troughcolor=PALETTE["bg_root"],
        bordercolor=PALETTE["bg_root"],
        arrowcolor=PALETTE["text_secondary"],
        gripcount=0,
        width=10,
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("active", PALETTE["border"])],
    )

    # Treeview (Interaction Log + Compare tables)
    style.configure(
        "Dark.Treeview",
        background=PALETTE["bg_card"],
        fieldbackground=PALETTE["bg_card"],
        foreground=PALETTE["text_primary"],
        bordercolor=PALETTE["border"],
        rowheight=34,
        font=Fonts.body(),
    )
    style.configure(
        "Dark.Treeview.Heading",
        background=PALETTE["bg_card_alt"],
        foreground=PALETTE["text_secondary"],
        bordercolor=PALETTE["border"],
        relief="flat",
        font=Fonts.small_bold(),
        padding=(8, 8),
    )
    style.map(
        "Dark.Treeview",
        background=[("selected", PALETTE["accent_soft"])],
        foreground=[("selected", PALETTE["text_primary"])],
    )
    style.map(
        "Dark.Treeview.Heading",
        background=[("active", PALETTE["bg_hover"])],
    )


def make_button(
    parent: tk.Misc,
    text: str,
    command,
    variant: str = "secondary",
    padx: int = 12,
    pady: int = 7,
    font_tuple: Optional[tuple] = None,
    width: Optional[int] = None,
) -> tk.Button:
    """Create a flat, hover-responsive button styled for dark mode."""
    colors = {
        "primary": (PALETTE["accent_dark"], PALETTE["accent"], PALETTE["white"]),
        "secondary": (PALETTE["bg_card_alt"], PALETTE["bg_hover"], PALETTE["text_primary"]),
        "ghost": (PALETTE["bg_sidebar"], PALETTE["bg_card"], PALETTE["text_secondary"]),
        "danger": (PALETTE["rose_soft"], "#662439", PALETTE["rose"]),
        "success": (PALETTE["green_soft"], "#195240", PALETTE["green"]),
    }
    bg, hover_bg, fg = colors.get(variant, colors["secondary"])
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=fg,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=PALETTE["border"] if variant == "secondary" else bg,
        highlightcolor=PALETTE["accent"],
        cursor="hand2",
        padx=padx,
        pady=pady,
        font=font_tuple or Fonts.small_bold(),
        **({"width": width} if width is not None else {}),
    )

    def _on_enter(_e):
        btn.configure(bg=hover_bg)

    def _on_leave(_e):
        btn.configure(bg=bg)

    btn.bind("<Enter>", _on_enter)
    btn.bind("<Leave>", _on_leave)
    return btn


class Card(tk.Frame):
    """Elevated rounded-feel surface card with subtle 1px border."""

    def __init__(self, parent: tk.Misc, pad: int = 14, bg: Optional[str] = None, **kwargs) -> None:
        surface = bg or PALETTE["bg_card"]
        super().__init__(
            parent,
            bg=surface,
            highlightthickness=1,
            highlightbackground=PALETTE["border_subtle"],
            highlightcolor=PALETTE["border"],
            **kwargs,
        )
        self.inner = tk.Frame(self, bg=surface)
        self.inner.pack(fill="both", expand=True, padx=pad, pady=pad)


class WrappingLabel(tk.Label):
    """Label that dynamically updates its wraplength to fit its container width."""

    def __init__(self, parent: tk.Misc, pad_x: int = 8, min_wrap: int = 180, **kwargs) -> None:
        super().__init__(parent, justify=kwargs.pop("justify", "left"), anchor=kwargs.pop("anchor", "w"), **kwargs)
        self._pad_x = pad_x
        self._min_wrap = min_wrap
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, event) -> None:
        target = max(self._min_wrap, event.width - self._pad_x)
        if abs(int(self.cget("wraplength") or 0) - target) > 4:
            self.configure(wraplength=target)


class ScrollableFrame(tk.Frame):
    """Vertically scrollable container supporting Linux mousewheel events cleanly across nested & modal views."""

    _wheel_bound: bool = False

    def __init__(self, parent: tk.Misc, bg: Optional[str] = None) -> None:
        surface = bg or PALETTE["bg_root"]
        super().__init__(parent, bg=surface)
        self.canvas = tk.Canvas(
            self,
            bg=surface,
            highlightthickness=0,
            bd=0,
        )
        self.scrollbar = ttk.Scrollbar(
            self,
            orient="vertical",
            command=self.canvas.yview,
            style="Vertical.TScrollbar",
        )
        self.body = tk.Frame(self.canvas, bg=surface)
        self._window_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.body.bind("<Configure>", self._on_body_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        if not ScrollableFrame._wheel_bound:
            ScrollableFrame._wheel_bound = True
            root = self.winfo_toplevel()
            root.bind_all("<Button-4>", ScrollableFrame._dispatch_wheel, add="+")
            root.bind_all("<Button-5>", ScrollableFrame._dispatch_wheel, add="+")
            root.bind_all("<MouseWheel>", ScrollableFrame._dispatch_wheel, add="+")

    def _on_body_configure(self, _event) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event) -> None:
        self.canvas.itemconfigure(self._window_id, width=event.width)

    @classmethod
    def _dispatch_wheel(cls, event) -> None:
        widget = event.widget
        try:
            hovered = widget.winfo_containing(event.x_root, event.y_root)
        except Exception:
            hovered = widget
        cur = hovered or widget
        # Do not hijack scrolling inside Text or Treeview widgets
        if isinstance(cur, (tk.Text, ttk.Treeview)):
            return
        while cur is not None:
            if isinstance(cur, ScrollableFrame):
                cur._scroll_event(event)
                return
            cur = getattr(cur, "master", None)

    def _scroll_event(self, event) -> None:
        bbox = self.canvas.bbox("all")
        if bbox is None:
            return
        _, _, _, bottom = bbox
        if bottom <= self.canvas.winfo_height():
            return
        if event.num == 4:
            self.canvas.yview_scroll(-3, "units")
        elif event.num == 5:
            self.canvas.yview_scroll(3, "units")
        elif getattr(event, "delta", 0):
            direction = -1 if event.delta > 0 else 1
            self.canvas.yview_scroll(direction * 3, "units")

    def scroll_to_top(self) -> None:
        self.canvas.yview_moveto(0.0)


def score_color(score: int, invert: bool = False) -> str:
    """Return semantic color for a 0..100 score. If invert=True, high score is caution/rose."""
    if invert:
        if score >= 65:
            return PALETTE["rose"]
        if score >= 40:
            return PALETTE["amber"]
        return PALETTE["green"]
    if score >= 68:
        return PALETTE["green"]
    if score >= 42:
        return PALETTE["amber"]
    return PALETTE["rose"]

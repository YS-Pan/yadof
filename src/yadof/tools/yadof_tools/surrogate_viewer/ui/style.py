"""Visual constants and ttk styling for the viewer."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..._shared.typography import UI_FONT_FAMILY, configure_tk_fonts


BACKGROUND = "#f4f6fa"
PANEL = "#ffffff"
TEXT = "#172033"
MUTED = "#62708a"
ACCENT = "#246bfd"
PREDICTION = "#246bfd"
TRUTH = "#ef7f31"


def configure_styles(root: tk.Tk) -> None:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    configure_tk_fonts(root)
    style.configure(".", font=(UI_FONT_FAMILY, 10), background=BACKGROUND)
    style.configure("TFrame", background=BACKGROUND)
    style.configure("Panel.TFrame", background=PANEL)
    style.configure(
        "Header.TLabel",
        background=BACKGROUND,
        foreground=TEXT,
        font=(UI_FONT_FAMILY, 18, "bold"),
    )
    style.configure("Subtle.TLabel", background=BACKGROUND, foreground=MUTED)
    style.configure("Panel.TLabel", background=PANEL, foreground=TEXT)
    style.configure(
        "PanelTitle.TLabel",
        background=PANEL,
        foreground=TEXT,
        font=(UI_FONT_FAMILY, 11, "bold"),
    )
    style.configure(
        "Accent.TButton",
        background=ACCENT,
        foreground="white",
        padding=(14, 7),
    )
    style.map(
        "Accent.TButton",
        background=[("active", "#1857d7"), ("disabled", "#a9badf")],
    )
    style.configure(
        "Viewer.TNotebook",
        background=BACKGROUND,
        borderwidth=0,
        tabmargins=(0, 0, 0, 0),
    )
    style.configure(
        "Viewer.TNotebook.Tab",
        padding=(20, 10),
        font=(UI_FONT_FAMILY, 10, "bold"),
        borderwidth=1,
    )
    style.map(
        "Viewer.TNotebook.Tab",
        padding=[
            ("selected", (20, 10)),
            ("!selected", (20, 10)),
        ],
        background=[
            ("selected", PANEL),
            ("active", "#e8edf6"),
            ("!selected", "#dce3ee"),
        ],
        foreground=[
            ("selected", ACCENT),
            ("active", TEXT),
            ("!selected", MUTED),
        ],
    )

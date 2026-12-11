"""Shared font family for Tk controls in the installed desktop tools."""
from __future__ import annotations


UI_FONT_FAMILY = "Microsoft YaHei"


def configure_tk_fonts(root) -> None:
    from tkinter import font

    for name in font.names(root):
        if name.startswith("Tk"):
            font.nametofont(name, root=root).configure(family=UI_FONT_FAMILY)
    root.option_add("*Menu.font", "TkMenuFont")

# =============================================================================
#  Scientific Calculator — Kivy (Android-compatible)
#  Works in Pydroid 3, BeeWare, or any Kivy-enabled Android environment.
#  Single-file, no external assets required.
# =============================================================================

import math
import re

from kivy.app import App
from kivy.uix.gridlayout import GridLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Rectangle
from kivy.animation import Animation
from kivy.metrics import dp, sp
from kivy.clock import Clock
from kivy.utils import get_color_from_hex


# ---------------------------------------------------------------------------
# Colour palettes
# ---------------------------------------------------------------------------
DARK = {
    "bg":          "#1C1C1E",   # near-black background
    "display_bg":  "#2C2C2E",   # display panel
    "accent":      "#FF9F0A",   # amber — main operator colour
    "sci_btn":     "#3A3A3C",   # scientific-function buttons
    "num_btn":     "#48484A",   # number buttons
    "eq_btn":      "#FF9F0A",   # equals
    "clear_btn":   "#636366",   # C / ⌫
    "text":        "#FFFFFF",
    "sub_text":    "#EBEBF5",
    "history_bg":  "#2C2C2E",
    "history_txt": "#8E8E93",
}

LIGHT = {
    "bg":          "#F2F2F7",
    "display_bg":  "#FFFFFF",
    "accent":      "#FF9F0A",
    "sci_btn":     "#D1D1D6",
    "num_btn":     "#FFFFFF",
    "eq_btn":      "#FF9F0A",
    "clear_btn":   "#C7C7CC",
    "text":        "#1C1C1E",
    "sub_text":    "#3C3C43",
    "history_bg":  "#FFFFFF",
    "history_txt": "#636366",
}


# ---------------------------------------------------------------------------
# Custom rounded button with press animation
# ---------------------------------------------------------------------------
class RoundButton(Button):
    """Button with rounded corners and a subtle press-scale animation."""

    def __init__(self, bg_color, text_color, radius=18, **kwargs):
        super().__init__(**kwargs)
        self._bg_hex  = bg_color
        self._txt_hex = text_color
        self._radius  = radius

        self.background_normal   = ""
        self.background_down     = ""
        self.background_color    = (0, 0, 0, 0)   # hide default
        self.color               = get_color_from_hex(text_color)
        self.font_size           = sp(20)
        self.bold                = True

        self._bg_rgba = get_color_from_hex(bg_color)

        with self.canvas.before:
            self._color_instr = Color(*self._bg_rgba)
            self._rect        = RoundedRectangle(
                pos=self.pos, size=self.size,
                radius=[dp(radius)]
            )

        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *_):
        self._rect.pos  = self.pos
        self._rect.size = self.size

    def on_press(self):
        anim = Animation(font_size=sp(17), duration=0.07)
        anim += Animation(font_size=sp(20), duration=0.07)
        anim.start(self)
        # Briefly darken the button
        rgba = list(get_color_from_hex(self._bg_hex))
        dark = [max(0, c - 0.15) for c in rgba[:3]] + [rgba[3]]
        self._color_instr.rgba = dark
        Clock.schedule_once(lambda dt: setattr(self._color_instr, "rgba",
                                               get_color_from_hex(self._bg_hex)), 0.12)

    def update_theme(self, bg_hex, txt_hex):
        self._bg_hex  = bg_hex
        self._txt_hex = txt_hex
        self._bg_rgba = get_color_from_hex(bg_hex)
        self._color_instr.rgba = self._bg_rgba
        self.color = get_color_from_hex(txt_hex)


# ---------------------------------------------------------------------------
# History panel (scrollable)
# ---------------------------------------------------------------------------
class HistoryPanel(ScrollView):
    def __init__(self, theme, **kwargs):
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height      = dp(90)
        self.do_scroll_x = False
        self.do_scroll_y = True
        self.bar_width   = dp(2)
        self._theme      = theme

        self._layout = BoxLayout(orientation="vertical",
                                 size_hint_y=None, spacing=dp(2),
                                 padding=[dp(10), dp(4)])
        self._layout.bind(minimum_height=self._layout.setter("height"))
        self.add_widget(self._layout)

    def add_entry(self, expr, result):
        lbl = Label(
            text=f"[color={self._theme['history_txt'][1:]}]{expr}  =  {result}[/color]",
            markup=True,
            font_size=sp(13),
            size_hint_y=None,
            height=dp(22),
            halign="right",
            text_size=(self.width - dp(20), None),
        )
        self._layout.add_widget(lbl)
        # Keep only the last 20 entries
        if len(self._layout.children) > 20:
            self._layout.remove_widget(self._layout.children[-1])
        Clock.schedule_once(lambda dt: setattr(self, "scroll_y", 0), 0.05)

    def update_theme(self, theme):
        self._theme = theme


# ---------------------------------------------------------------------------
# Main display panel
# ---------------------------------------------------------------------------
class DisplayPanel(BoxLayout):
    def __init__(self, theme, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self._theme = theme

        self.size_hint_y = None
        self.height      = dp(150)
        self.padding     = [dp(16), dp(10)]

        with self.canvas.before:
            self._bg_color = Color(*get_color_from_hex(theme["display_bg"]))
            self._bg_rect  = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(24)]
            )
        self.bind(pos=self._upd, size=self._upd)

        # Expression line (smaller, grey)
        self.expr_label = Label(
            text="",
            font_size=sp(18),
            color=get_color_from_hex(theme["sub_text"]),
            halign="right",
            valign="middle",
            size_hint_y=0.35,
        )
        self.expr_label.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))

        # Result line (large, white/dark)
        self.result_label = Label(
            text="0",
            font_size=sp(52),
            color=get_color_from_hex(theme["text"]),
            halign="right",
            valign="middle",
            size_hint_y=0.65,
        )
        self.result_label.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))

        self.add_widget(self.expr_label)
        self.add_widget(self.result_label)

    def _upd(self, *_):
        self._bg_rect.pos  = self.pos
        self._bg_rect.size = self.size

    def set_expression(self, txt):
        self.expr_label.text = txt
        # Shrink font if expression is long
        self.expr_label.font_size = sp(14) if len(txt) > 30 else sp(18)

    def set_result(self, txt):
        self.result_label.text = txt
        # Shrink result font for long numbers
        if len(txt) > 12:
            self.result_label.font_size = sp(32)
        elif len(txt) > 8:
            self.result_label.font_size = sp(42)
        else:
            self.result_label.font_size = sp(52)

    def update_theme(self, theme):
        self._theme = theme
        self._bg_color.rgba          = get_color_from_hex(theme["display_bg"])
        self.expr_label.color        = get_color_from_hex(theme["sub_text"])
        self.result_label.color      = get_color_from_hex(theme["text"])


# ---------------------------------------------------------------------------
# Calculator logic
# ---------------------------------------------------------------------------
class CalcLogic:
    """Pure-logic class — no UI dependencies."""

    def __init__(self):
        self.expression = ""     # what the user has typed
        self.result     = "0"    # last evaluated result
        self.just_eval  = False  # did we just press "="?

    # -- Expression helpers --------------------------------------------------
    def append(self, token: str):
        """Add a token to the expression."""
        # After evaluation, starting a number starts fresh;
        # starting an operator continues from the result.
        if self.just_eval:
            if token in "0123456789.(":
                self.expression = ""
            else:
                self.expression = self.result
            self.just_eval = False

        self.expression += token

    def backspace(self):
        if self.just_eval:
            self.expression = ""
            self.result     = "0"
            self.just_eval  = False
            return
        self.expression = self.expression[:-1]

    def clear(self):
        self.expression = ""
        self.result     = "0"
        self.just_eval  = False

    # -- Evaluation ----------------------------------------------------------
    def evaluate(self) -> str:
        """Evaluate self.expression; return result string or error message."""
        expr = self.expression.strip()
        if not expr:
            return "0"

        # Replace display tokens with Python equivalents
        expr = expr.replace("×", "*")
        expr = expr.replace("÷", "/")
        expr = expr.replace("^", "**")
        expr = expr.replace("π", str(math.pi))
        expr = expr.replace("e", str(math.e))

        # Replace scientific function names with math.* calls
        expr = re.sub(r'\bsin\(', 'math.sin(', expr)
        expr = re.sub(r'\bcos\(', 'math.cos(', expr)
        expr = re.sub(r'\btan\(', 'math.tan(', expr)
        expr = re.sub(r'\blog\(', 'math.log10(', expr)
        expr = re.sub(r'\bln\(',  'math.log(',  expr)
        expr = re.sub(r'\b√\(',   'math.sqrt(', expr)
        expr = re.sub(r'\bsqrt\(','math.sqrt(', expr)
        expr = re.sub(r'\b(\d+)!', r'math.factorial(\1)', expr)

        try:
            # Restrict eval to math namespace only — no builtins abuse
            result = eval(expr, {"__builtins__": {}, "math": math})
            # Format: trim unnecessary decimals
            if isinstance(result, float):
                if result == int(result) and abs(result) < 1e15:
                    result = int(result)
                else:
                    result = round(result, 10)
                    # Remove trailing zeros
                    result = f"{result:g}"
            self.result    = str(result)
            self.just_eval = True
            return self.result
        except ZeroDivisionError:
            return "Error: ÷ 0"
        except (ValueError, OverflowError) as exc:
            return f"Error: {exc}"
        except Exception:
            return "Syntax Error"


# ---------------------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------------------
class CalculatorUI(BoxLayout):
    """
    Layout structure (top → bottom):
      ┌──────────────────────────┐
      │   Theme toggle           │
      │   History scroll panel   │
      │   Display panel          │
      │   Button grid            │
      └──────────────────────────┘
    """

    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self._dark_mode = True
        self._theme     = DARK.copy()
        self._logic     = CalcLogic()
        self._history   = []       # list of (expr, result) tuples

        self._build()
        self._apply_bg()

    # -- Build ---------------------------------------------------------------
    def _build(self):
        t = self._theme

        # ── Top bar: theme toggle ──────────────────────────────────────────
        top_bar = BoxLayout(size_hint_y=None, height=dp(40),
                            padding=[dp(10), dp(4)])
        with top_bar.canvas.before:
            Color(*get_color_from_hex(t["bg"]))
            self._top_rect = Rectangle(pos=top_bar.pos, size=top_bar.size)
        top_bar.bind(pos=lambda w, p: setattr(self._top_rect, "pos",  p),
                     size=lambda w, s: setattr(self._top_rect, "size", s))

        top_bar.add_widget(Label())   # spacer
        self._theme_btn = RoundButton(
            bg_color=t["sci_btn"], text_color=t["text"],
            text="☀  Light", size_hint=(None, 1), width=dp(100),
        )
        self._theme_btn.bind(on_press=self._toggle_theme)
        top_bar.add_widget(self._theme_btn)
        self.add_widget(top_bar)

        # ── History panel ─────────────────────────────────────────────────
        self._hist_panel = HistoryPanel(theme=t)
        self.add_widget(self._hist_panel)

        # ── Display ───────────────────────────────────────────────────────
        self._display = DisplayPanel(theme=t, padding=[dp(16), dp(10)])
        self.add_widget(self._display)

        # ── Spacing ───────────────────────────────────────────────────────
        self.add_widget(Label(size_hint_y=None, height=dp(8)))

        # ── Button grid ───────────────────────────────────────────────────
        btn_area = BoxLayout(orientation="vertical", spacing=dp(6),
                             padding=[dp(8), 0, dp(8), dp(8)])
        self._btn_area = btn_area

        # Define button rows: (label, kind)
        # kind: 'sci'=scientific, 'op'=operator/accent, 'num'=number, 'clr'=clear
        rows = [
            # Row 1 — scientific row 1
            [("sin(", "sci"), ("cos(", "sci"), ("tan(", "sci"),
             ("log(", "sci"), ("ln(",  "sci")],
            # Row 2 — scientific row 2
            [("√(",  "sci"), ("^",   "sci"), ("!",   "sci"),
             ("π",   "sci"), ("e",   "sci")],
            # Row 3 — clear / parens / ops
            [("C",  "clr"), ("⌫",  "clr"), ("(",   "num"), (")",   "num"), ("÷", "op")],
            # Row 4 — numbers
            [("7",  "num"), ("8",  "num"), ("9",   "num"), ("",    ""),    ("×", "op")],
            # Row 5
            [("4",  "num"), ("5",  "num"), ("6",   "num"), ("",    ""),    ("-", "op")],
            # Row 6
            [("1",  "num"), ("2",  "num"), ("3",   "num"), ("",    ""),    ("+", "op")],
            # Row 7 — bottom row
            [(".",  "num"), ("0",  "num"), ("00",  "num"), ("",    ""),    ("=", "op")],
        ]

        self._buttons = []
        for row_def in rows:
            row = BoxLayout(orientation="horizontal", spacing=dp(6),
                            size_hint_y=None, height=dp(60))
            for label, kind in row_def:
                if not label:
                    row.add_widget(Label())   # empty spacer
                    continue
                bg, tc = self._btn_colors(kind)
                btn = RoundButton(bg_color=bg, text_color=tc, text=label)
                btn.bind(on_press=lambda b, lbl=label: self._on_button(lbl))
                row.add_widget(btn)
                self._buttons.append((btn, kind))
            btn_area.add_widget(row)

        self.add_widget(btn_area)

    def _btn_colors(self, kind):
        t = self._theme
        map_ = {
            "sci": (t["sci_btn"],  t["accent"]),
            "op":  (t["accent"],   t["text"]),
            "num": (t["num_btn"],  t["text"]),
            "clr": (t["clear_btn"], t["text"]),
        }
        return map_.get(kind, (t["num_btn"], t["text"]))

    # -- Button handler ------------------------------------------------------
    def _on_button(self, label: str):
        logic = self._logic

        if label == "C":
            logic.clear()
        elif label == "⌫":
            logic.backspace()
        elif label == "=":
            expr    = logic.expression
            result  = logic.evaluate()
            if not result.startswith("Error") and not result.startswith("Syntax"):
                self._hist_panel.add_entry(expr, result)
            self._display.set_result(result)
            self._display.set_expression(expr)
            return
        else:
            logic.append(label)

        # Update display
        self._display.set_expression(logic.expression)
        # Live preview: try evaluating silently
        preview = logic.evaluate.__doc__ and ""  # we do NOT auto-eval here
        if logic.expression:
            self._display.set_result(logic.expression or "0")
        else:
            self._display.set_result("0")

    # -- Theme toggle --------------------------------------------------------
    def _toggle_theme(self, *_):
        self._dark_mode = not self._dark_mode
        self._theme     = DARK.copy() if self._dark_mode else LIGHT.copy()
        t               = self._theme

        self._theme_btn.text = " Light" if self._dark_mode else "  Dark"
        self._theme_btn.update_theme(t["sci_btn"], t["text"])
        self._display.update_theme(t)
        self._hist_panel.update_theme(t)

        for btn, kind in self._buttons:
            bg, tc = self._btn_colors(kind)
            btn.update_theme(bg, tc)

        self._apply_bg()

    def _apply_bg(self):
        Window.clearcolor = get_color_from_hex(self._theme["bg"])


# ---------------------------------------------------------------------------
# App entry point
# ---------------------------------------------------------------------------
class ScientificCalculatorApp(App):
    def build(self):
        # Comfortable portrait size for Android
        Window.size = (400, 780)

        self.title = "Scientific Calculator"
        root = CalculatorUI()
        return root


if __name__ == "__main__":
    ScientificCalculatorApp().run()

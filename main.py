"""Lloyds finance tracker – the Android app, built with Kivy.

This file is only the interface. Saving, loading and checking data happen in
storage.py, forms.py, money.py, reports.py and csv_tools.py, which have no Kivy
in them, so the logic can be tested on its own.

Run it on a computer with:  python main.py
"""
import os
from datetime import date

from kivy.config import Config
from kivy.utils import platform

if platform != "android":
    # On a computer, open a window shaped like the Fold 7's cover screen
    Config.set("graphics", "width", os.environ.get("FT_WIDTH", "412"))
    Config.set("graphics", "height", os.environ.get("FT_HEIGHT", "915"))

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import FadeTransition, Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex

from forms import CURRENCIES, check_category, check_settings, check_transaction
from money import format_money, pence_to_plain
from reports import insight
from storage import Ledger

WIDE = dp(600)  # wider than this (the Fold's inner screen) = two columns

THEMES = {
    "dark": {"bg": "#0b0d10", "surface": "#15181d", "surface2": "#1d2128", "border": "#262b33",
             "text": "#eef1f5", "muted": "#8b93a1", "good": "#3ddc97", "bad": "#ff6b6b", "warn": "#fcc419"},
    "light": {"bg": "#f3f5f8", "surface": "#ffffff", "surface2": "#eef1f5", "border": "#e2e6ec",
              "text": "#14171c", "muted": "#687280", "good": "#12925e", "bad": "#d63c3c", "warn": "#b7791f"},
}
ACCENTS = ["#3ddc97", "#4dabf7", "#9775fa", "#ff6b6b", "#ff922b", "#fcc419"]
CATEGORY_COLOURS = ["#ff9f43", "#54a0ff", "#a29bfe", "#ff6b81", "#feca57", "#1dd1a1",
                    "#48dbfb", "#f368e0", "#ee5253", "#10ac84", "#c8d6e5", "#8a8f98"]

# The current colours. Filled in by FinanceTrackerApp.apply_theme().
THEME = dict(THEMES["dark"], accent="#3ddc97")


def col(name, alpha=1.0):
    """A theme colour by name ('text', 'accent'...) or a hex code, as Kivy's [r, g, b, a]."""
    rgba = get_color_from_hex(THEME.get(name, name))
    rgba[3] = alpha
    return rgba


# ---------- small reusable pieces ----------

class Text(Label):
    """A label that wraps to its width and grows to fit its text."""

    def __init__(self, text="", size=16, color="text", bold=False, halign="left", fit=False, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        super().__init__(text=str(text), font_size=sp(size), color=col(color), bold=bold,
                         halign=halign, valign="middle", **kwargs)
        if fit:  # take only as much width as the text needs
            self.size_hint_x = None
            self.bind(texture_size=lambda *_: setattr(self, "size", self.texture_size))
        elif self.size_hint_y is not None:  # stretched to fill a row: centre the text in it
            self.bind(size=lambda *_: setattr(self, "text_size", self.size))
        else:
            self.bind(width=lambda *_: setattr(self, "text_size", (self.width, None)),
                      texture_size=lambda *_: setattr(self, "height", self.texture_size[1]))


class Card(BoxLayout):
    """A rounded panel that grows to fit what's inside it."""

    def __init__(self, fill="surface", border=True, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("padding", dp(16))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(size_hint_y=None, **kwargs)
        self.bind(minimum_height=self.setter("height"))
        fill_rgba = col(fill) if isinstance(fill, str) else fill
        with self.canvas.before:
            Color(*fill_rgba)
            self._bg = RoundedRectangle(radius=[dp(18)])
            Color(*(col("border") if border else (0, 0, 0, 0)))
            self._edge = Line(width=dp(1))
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size
        self._edge.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(18))


class FlatButton(ButtonBehavior, Label):
    """A rounded button. style: 'accent', 'ghost', 'danger' or 'tab'."""

    def __init__(self, text, action=None, style="accent", size=16, height=48, **kwargs):
        super().__init__(text=text, font_size=sp(size), bold=True, size_hint_y=None, height=dp(height), **kwargs)
        with self.canvas.before:
            self._colour = Color()
            self._bg = RoundedRectangle(radius=[dp(12)])
        self.bind(pos=self._redraw, size=self._redraw, state=self._paint)
        self.set_style(style)
        if action:
            self.bind(on_release=lambda *_: action())

    def set_style(self, style):
        self.style = style
        self._paint()

    def _paint(self, *_):
        fill, text = {
            "accent": (col("accent"), col("#0b0d10")),
            "ghost": (col("surface2"), col("text")),
            "danger": (col("bad", 0.12), col("bad")),
            "tab": (col("surface", 0), col("muted")),
            "tab-on": (col("accent", 0.16), col("accent")),
        }[self.style]
        if self.state == "down":
            fill = [min(1, v + 0.08) for v in fill[:3]] + [max(fill[3], 0.25)]
        self._colour.rgba = fill
        self.color = text

    def _redraw(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size


class Dot(Widget):
    def __init__(self, colour, size=10, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(size), dp(size)), **kwargs)
        with self.canvas:
            Color(*col(colour))
            self._dot = Ellipse()
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *_):
        self._dot.pos, self._dot.size = self.pos, self.size


class Swatch(ButtonBehavior, Widget):
    """A round colour button with a ring when it's the chosen one."""

    def __init__(self, colour, selected=False, action=None, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(48), dp(48)), **kwargs)
        self.colour = colour
        with self.canvas:
            self._ring_colour = Color(*col("text", 1 if selected else 0))
            self._ring = Line(width=dp(2))
            self._dot_colour = Color(*col(colour))
            self._dot = Ellipse()
        self.bind(pos=self._redraw, size=self._redraw)
        if action:
            self.bind(on_release=lambda *_: action(colour))

    def set_colour(self, colour):
        self.colour = colour
        self._dot_colour.rgba = col(colour)

    def _redraw(self, *_):
        self._ring.circle = (self.center_x, self.center_y, dp(22))
        self._dot.pos = (self.x + dp(8), self.y + dp(8))
        self._dot.size = (self.width - dp(16), self.height - dp(16))


class Option(SpinnerOption):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_color = col("surface2")
        self.color = col("text")
        self.font_size = sp(16)
        self.height = dp(48)


def backdrop(widget, rgba, radius=12):
    """Give a widget a rounded coloured background that follows it around."""
    with widget.canvas.before:
        Color(*rgba)
        shape = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(radius)])
    widget.bind(pos=lambda w, *_: setattr(shape, "pos", w.pos), size=lambda w, *_: setattr(shape, "size", w.size))


def make_input(text="", hint="", size=16, height=48, **kwargs):
    pad_y = max(dp(6), (dp(height) - sp(size) * 1.25) / 2)
    return TextInput(text=text, hint_text=hint, multiline=False, write_tab=False,
                     size_hint_y=None, height=dp(height), font_size=sp(size),
                     padding=[dp(14), pad_y, dp(14), pad_y],
                     background_normal="", background_active="", background_color=col("surface2"),
                     foreground_color=col("text"), hint_text_color=col("muted"),
                     cursor_color=col("accent"), selection_color=col("accent", 0.35), **kwargs)


def make_spinner(text, values):
    return Spinner(text=text, values=values, option_cls=Option, size_hint_y=None, height=dp(48),
                   font_size=sp(16), background_normal="", background_down="",
                   background_color=col("surface2"), color=col("text"))


def row(*widgets, height=48, spacing=10):
    box = BoxLayout(size_hint_y=None, height=dp(height), spacing=dp(spacing))
    for widget in widgets:
        box.add_widget(widget)
    return box


def label_above(text, widget):
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
    box.add_widget(Text(text, size=14, color="muted"))
    box.add_widget(widget)
    box.bind(minimum_height=box.setter("height"))
    return box


def column(*widgets, spacing=14):
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(spacing))
    box.bind(minimum_height=box.setter("height"))
    for widget in widgets:
        box.add_widget(widget)
    return box


# ---------- charts, drawn on Kivy's canvas ----------

class Meter(Widget):
    """A progress bar. percent 0–100, optional marker for 'today'."""

    def __init__(self, percent, colour="accent", marker=None, height=12, **kwargs):
        super().__init__(size_hint_y=None, height=dp(height), **kwargs)
        self.percent, self.colour, self.marker = percent, colour, marker
        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *_):
        self.canvas.clear()
        r = self.height / 2
        with self.canvas:
            Color(*col("surface2"))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            if self.percent:
                Color(*col(self.colour))
                width = max(self.height, self.width * self.percent / 100)
                RoundedRectangle(pos=self.pos, size=(width, self.height), radius=[r])
            if self.marker:
                Color(*col("text", 0.6))
                Rectangle(pos=(self.x + self.width * self.marker / 100 - dp(1), self.y - dp(4)),
                          size=(dp(2), self.height + dp(8)))


class Donut(FloatLayout):
    """Spending by category as a ring, with room for labels in the middle.
    slices = [(value, hex colour), ...]."""

    def __init__(self, slices, **kwargs):
        super().__init__(**kwargs)
        self.slices = slices
        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *_):
        self.canvas.before.clear()
        total = sum(v for v, _ in self.slices)
        thickness = dp(12)
        radius = min(self.width, self.height) / 2 - thickness
        cx, cy = self.center
        with self.canvas.before:
            Color(*col("surface2"))
            Line(circle=(cx, cy, radius), width=thickness)
            start = 0
            for value, colour in self.slices:
                sweep = value / total * 360 if total else 0
                Color(*col(colour))
                Line(circle=(cx, cy, radius, start, start + sweep), width=thickness, cap="none")
                start += sweep


class Bars(Widget):
    """One bar per day of the month."""

    def __init__(self, values, highlight=None, **kwargs):
        super().__init__(size_hint_y=None, height=dp(120), **kwargs)
        self.values, self.highlight = values, highlight
        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *_):
        self.canvas.clear()
        top = max(self.values) if self.values and max(self.values) else 1
        slot = self.width / max(1, len(self.values))
        with self.canvas:
            Color(*col("border"))
            Rectangle(pos=self.pos, size=(self.width, dp(1)))
            for i, value in enumerate(self.values):
                if not value:
                    continue
                height = max(dp(2), value / top * (self.height - dp(4)))
                Color(*col("accent", 1 if i == self.highlight else 0.55))
                RoundedRectangle(pos=(self.x + i * slot + slot * 0.18, self.y + dp(1)),
                                 size=(slot * 0.64, height), radius=[dp(2)])


# ---------- pages ----------

class Page(Screen):
    """A scrolling page. Each page rebuilds itself from the ledger whenever it's shown."""

    max_width = dp(1100)

    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.scroll = scroll = ScrollView(do_scroll_x=False, bar_width=dp(4), bar_color=col("muted", 0.5))
        self.body = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(14))
        self.body.bind(minimum_height=self.body.setter("height"))
        scroll.add_widget(self.body)
        self.add_widget(scroll)

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        self.body.clear_widgets()
        side = max(dp(16), (Window.width - self.max_width) / 2)
        self.body.padding = [side, dp(8), side, dp(24)]
        self.build()
        self.scroll.scroll_y = 1  # start at the top

    def build(self):
        raise NotImplementedError

    def two_columns(self, left, right):
        """Side by side on a wide screen, stacked on a narrow one."""
        if not self.app.wide:
            for widget in left + right:
                self.body.add_widget(widget)
            return
        holder = BoxLayout(size_hint_y=None, spacing=dp(14))
        cols = [column(*left), column(*right)]
        for c in cols:
            c.pos_hint = {"top": 1}
            holder.add_widget(c)
        fit = lambda *_: setattr(holder, "height", max(c.height for c in cols))
        for c in cols:
            c.bind(height=fit)
        fit()
        self.body.add_widget(holder)

    def month_switcher(self, month, on_change):
        title = Text(month_name(month), size=22, bold=True, halign="center", size_hint_y=1)
        return row(FlatButton("<", lambda: on_change(shift_month(month, -1)), "ghost", size=20, size_hint_x=None, width=dp(48)),
                   title,
                   FlatButton(">", lambda: on_change(shift_month(month, 1)), "ghost", size=20, size_hint_x=None, width=dp(48)))


class TxRow(ButtonBehavior, BoxLayout):
    """One transaction in a list. Tap to edit it."""

    def __init__(self, tx, app, **kwargs):
        super().__init__(size_hint_y=None, height=dp(64), spacing=dp(12), **kwargs)
        income = tx["kind"] == "income"
        colour = tx["colour"] or ("good" if income else "#8a8f98")
        icon = Label(text=(tx["category"] or ("+" if income else "?"))[:1], bold=True, font_size=sp(16),
                     color=col(colour), size_hint=(None, None), size=(dp(42), dp(42)), pos_hint={"center_y": 0.5})
        backdrop(icon, col(colour, 0.18))

        texts = BoxLayout(orientation="vertical", padding=[0, dp(10)])
        name = Label(text=tx["description"], font_size=sp(16), bold=True, color=col("text"),
                     halign="left", valign="bottom", shorten=True, shorten_from="right")
        meta = Label(text=f"{tx['category'] or ('Income' if income else 'Uncategorised')} · {tx['date'][8:10]}/{tx['date'][5:7]}",
                     font_size=sp(13), color=col("muted"), halign="left", valign="top")
        for lbl in (name, meta):
            lbl.bind(size=lambda w, *_: setattr(w, "text_size", w.size))
            texts.add_widget(lbl)

        amount = Text(("+" if income else "-") + app.money(tx["amount"]), size=16, bold=True,
                      color="good" if income else "text", fit=True, pos_hint={"center_y": 0.5})
        for widget in (icon, texts, amount):
            self.add_widget(widget)
        self.bind(on_release=lambda *_: app.open_form(tx["id"]))


def tx_list(rows, app):
    box = column(spacing=0)
    if not rows:
        box.add_widget(Text("Nothing to show.", color="muted", padding=(0, dp(12))))
    for tx in rows:
        box.add_widget(TxRow(tx, app))
    return box


class HomePage(Page):
    def build(self):
        app, ledger = self.app, self.app.ledger
        self.body.add_widget(self.month_switcher(app.month, app.set_month))

        if not ledger.has_transactions():
            empty = Card(padding=dp(20))
            empty.add_widget(Text("Nothing here yet", size=18, bold=True, halign="center"))
            empty.add_widget(Text("Add your first transaction, or load some example data to see what the app can do.",
                                  color="muted", halign="center"))
            empty.add_widget(row(FlatButton("Add one", lambda: app.open_form()),
                                 FlatButton("Load demo data", app.load_demo, "ghost")))
            self.body.add_widget(empty)

        s = ledger.summary(app.month)

        hero = Card(fill=col("accent", 0.09))
        hero.add_widget(Text("LEFT TO SPEND THIS MONTH", size=12, color="muted"))
        hero.add_widget(Text(app.money(s["left"]), size=38, bold=True, color="bad" if s["left"] < 0 else "text"))
        hero.add_widget(Meter(s["budget_percent"], "bad" if s["left"] < 0 else "accent",
                              s["month_percent"] if 0 < s["month_percent"] < 100 else None))
        hero.add_widget(Text(f"{app.money(s['spent'])} of your {app.money(s['budget'])} budget", size=14, color="muted"))
        message = insight(s, app.money)
        if message:
            mood, words = message
            note = Card(fill=col(mood, 0.16), border=False, padding=dp(12))
            note.add_widget(Text(words, size=15))
            hero.add_widget(note)

        stats = GridLayout(cols=3, spacing=dp(10), size_hint_y=None)
        stats.bind(minimum_height=stats.setter("height"))
        for title, value, colour in (("MONEY IN", s["income"], "good"), ("MONEY OUT", s["spent"], "text"),
                                     ("DIFFERENCE", s["net"], "good" if s["net"] >= 0 else "bad")):
            stat = Card(padding=dp(12), spacing=dp(4))
            stat.add_widget(Text(title, size=11, color="muted"))
            stat.add_widget(Text(app.money(value), size=15, bold=True, color=colour))
            stats.add_widget(stat)

        where = Card()
        where.add_widget(Text("Where it went", size=17, bold=True))
        spent_cats = [c for c in s["categories"] if c["spent"]]
        if spent_cats:
            ring = Donut([(c["spent"], c["colour"]) for c in spent_cats], size_hint=(None, None), size=(dp(150), dp(150)))
            centre = BoxLayout(orientation="vertical", size_hint=(None, None), size=(dp(110), dp(46)),
                               pos_hint={"center_x": 0.5, "center_y": 0.5})
            centre.add_widget(Label(text="SPENT", font_size=sp(11), color=col("muted")))
            centre.add_widget(Label(text=app.money(s["spent"]), font_size=sp(16), bold=True, color=col("text")))
            ring.add_widget(centre)
            legend = column(spacing=4)
            for c in spent_cats:
                line = BoxLayout(size_hint_y=None, height=dp(28), spacing=dp(8))
                line.add_widget(Dot(c["colour"], pos_hint={"center_y": 0.5}))
                line.add_widget(Text(c["name"], size=15, size_hint_y=1))
                line.add_widget(Text(app.money(c["spent"]), size=15, bold=True, fit=True, pos_hint={"center_y": 0.5}))
                legend.add_widget(line)
            pair = BoxLayout(size_hint_y=None, spacing=dp(16))
            legend.pos_hint = {"center_y": 0.5}
            pair.add_widget(ring)
            pair.add_widget(legend)
            fit = lambda *_: setattr(pair, "height", max(dp(150), legend.height))
            legend.bind(height=fit)
            fit()
            where.add_widget(pair)
        else:
            where.add_widget(Text("Nothing spent yet this month.", color="muted"))

        daily = Card()
        daily.add_widget(Text("Day by day", size=17, bold=True))
        daily.add_widget(Bars(s["daily"], s["highlight"]))
        last = len(s["daily"])
        axis = row(Text("1", size=12, color="muted"), Text(str(last // 2 + 1), size=12, color="muted", halign="center"),
                   Text(str(last), size=12, color="muted", halign="right"), height=18)
        daily.add_widget(axis)
        if s["biggest_day"] is not None:
            day = s["biggest_day"] + 1
            suffix = {1: "st", 2: "nd", 3: "rd", 21: "st", 22: "nd", 23: "rd", 31: "st"}.get(day, "th")
            daily.add_widget(Text(f"Biggest day: the {day}{suffix}, at {app.money(s['daily'][day - 1])}.",
                                  size=14, color="muted"))

        limits = Card()
        limits.add_widget(row(Text("Category limits", size=17, bold=True, size_hint_y=1),
                              FlatButton("Edit", lambda: app.go("categories"), "ghost", size=14,
                                         size_hint_x=None, width=dp(72), height=40), height=40))
        limited = [c for c in s["categories"] if c["limit"]]
        for c in limited:
            top = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
            top.add_widget(Dot(c["colour"], pos_hint={"center_y": 0.5}))
            top.add_widget(Text(c["name"], size=15, size_hint_y=1))
            top.add_widget(Text(f"{app.money(c['spent'])} / {app.money(c['limit'])}", size=14,
                                color="bad" if c["over"] else "muted", fit=True, pos_hint={"center_y": 0.5}))
            limits.add_widget(top)
            limits.add_widget(Meter(c["percent"], "bad" if c["over"] else c["colour"], height=8))
        if not limited:
            limits.add_widget(Text("Give a category a monthly limit and it'll show up here.", color="muted"))

        recent = Card(spacing=dp(4))
        recent.add_widget(row(Text("Recent", size=17, bold=True, size_hint_y=1),
                              FlatButton("See all", lambda: app.go("activity"), "ghost", size=14,
                                         size_hint_x=None, width=dp(88), height=40), height=40))
        recent.add_widget(tx_list(s["recent"], app))

        self.two_columns([hero, stats, where], [daily, limits, recent])


class ActivityPage(Page):
    def build(self):
        app = self.app
        self.body.add_widget(self.month_switcher(app.month, app.set_month))

        cats = app.ledger.categories()
        choices = {"All categories": ""} | {c["name"]: str(c["id"]) for c in cats} | {"Uncategorised": "none"}
        current = next((k for k, v in choices.items() if v == app.filter_category), "All categories")
        search = make_input(app.filter_search, "Search descriptions")
        picker = make_spinner(current, list(choices))

        def apply():
            app.filter_search = search.text.strip()
            app.filter_category = choices.get(picker.text, "")
            self.refresh()

        search.bind(on_text_validate=lambda *_: apply())
        filters = Card(padding=dp(12))
        go = FlatButton("Filter", apply, size_hint_x=None, width=dp(96))
        if app.wide:
            filters.add_widget(row(search, picker, go))
        else:
            filters.add_widget(search)
            filters.add_widget(row(picker, go))
        self.body.add_widget(filters)

        rows = app.ledger.transactions(app.month, app.filter_category, app.filter_search)
        totals = GridLayout(cols=2, spacing=dp(10), size_hint_y=None)
        totals.bind(minimum_height=totals.setter("height"))
        for title, value, colour in (("IN", sum(r["amount"] for r in rows if r["kind"] == "income"), "good"),
                                     ("OUT", sum(r["amount"] for r in rows if r["kind"] == "expense"), "text")):
            stat = Card(padding=dp(12), spacing=dp(4))
            stat.add_widget(Text(title, size=11, color="muted"))
            stat.add_widget(Text(app.money(value), size=16, bold=True, color=colour))
            totals.add_widget(stat)
        self.body.add_widget(totals)

        listing = Card(spacing=0, padding=[dp(16), dp(6)])
        listing.add_widget(tx_list(rows, app))
        self.body.add_widget(listing)


class FormPage(Page):
    max_width = dp(600)

    def build(self):
        app = self.app
        tx = app.ledger.transaction(app.editing) if app.editing else None
        cats = app.ledger.categories()
        names = {c["name"]: c["id"] for c in cats}
        state = {"kind": tx["kind"] if tx else "expense"}

        self.body.add_widget(Text("Edit transaction" if tx else "Add a transaction", size=22, bold=True))
        card = Card(spacing=dp(14))

        out_btn = FlatButton("Money out", None, "ghost")
        in_btn = FlatButton("Money in", None, "ghost")

        def choose(kind):
            state["kind"] = kind
            out_btn.set_style("accent" if kind == "expense" else "ghost")
            in_btn.set_style("accent" if kind == "income" else "ghost")

        out_btn.bind(on_release=lambda *_: choose("expense"))
        in_btn.bind(on_release=lambda *_: choose("income"))
        choose(state["kind"])
        card.add_widget(row(out_btn, in_btn))

        amount = make_input(pence_to_plain(tx["amount"]) if tx else "", "0.00", size=28, height=64)
        card.add_widget(label_above(f"Amount ({app.settings['currency']})", amount))
        description = make_input(tx["description"] if tx else "", "e.g. Weekly food shop")
        card.add_widget(label_above("Description", description))

        when = make_input(tx["date"] if tx else date.today().isoformat(), "YYYY-MM-DD")
        today = FlatButton("Today", lambda: setattr(when, "text", date.today().isoformat()), "ghost",
                           size=14, size_hint_x=None, width=dp(88))
        card.add_widget(label_above("Date", row(when, today)))

        current = next((c["name"] for c in cats if tx and c["id"] == tx["category_id"]), "None")
        picker = make_spinner(current, ["None"] + list(names))
        card.add_widget(label_above("Category", picker))

        def save():
            data, errors = check_transaction(state["kind"], amount.text, description.text, when.text,
                                             names.get(picker.text))
            if errors:
                app.popup("Please fix these", errors)
                return
            if tx:
                app.ledger.update_transaction(tx["id"], data)
                app.toast("Changes saved")
            else:
                app.ledger.add_transaction(data)
                app.toast(f"Saved {data['description']}")
            app.month = data["date"][:7]
            app.go("activity" if tx else "home")

        card.add_widget(FlatButton("Save changes" if tx else "Save", save))
        self.body.add_widget(card)

        if tx:
            def really_delete():
                app.ledger.delete_transaction(tx["id"])
                app.toast(f"Deleted {tx['description']}")
                app.go("activity")
            self.body.add_widget(FlatButton("Delete this transaction", lambda: app.confirm(
                "Delete this transaction?", f"“{tx['description']}” will be removed for good.", "Delete", really_delete),
                "danger"))
        self.body.add_widget(FlatButton("Cancel", lambda: app.go("activity" if tx else "home"), "ghost"))


class CategoriesPage(Page):
    def build(self):
        app = self.app
        self.body.add_widget(Text("Categories", size=22, bold=True))
        self.body.add_widget(Text("Pick a colour for each one, and give it a monthly limit if you want the home "
                                  "page to keep an eye on it. Leave the limit empty for no limit.", color="muted"))
        cards = [self.category_card(c) for c in app.ledger.categories()]
        cards.append(self.category_card(None))
        if app.wide:
            grid = GridLayout(cols=2, spacing=dp(14), size_hint_y=None)
            grid.bind(minimum_height=grid.setter("height"))
            for card in cards:
                grid.add_widget(card)
            self.body.add_widget(grid)
        else:
            for card in cards:
                self.body.add_widget(card)

    def category_card(self, cat):
        app = self.app
        card = Card(spacing=dp(10))
        state = {"colour": cat["colour"] if cat else "#54a0ff"}
        if not cat:
            card.add_widget(Text("Add a category", size=17, bold=True))

        swatch = Swatch(state["colour"])
        name = make_input(cat["name"] if cat else "", "Name, e.g. Gym")

        def pick_colour():
            def chosen(colour):
                state["colour"] = colour
                swatch.set_colour(colour)
                chooser.dismiss()
            grid = GridLayout(cols=4, spacing=dp(8), size_hint=(None, None))
            grid.bind(minimum_height=grid.setter("height"), minimum_width=grid.setter("width"))
            for colour in CATEGORY_COLOURS:
                grid.add_widget(Swatch(colour, colour == state["colour"], chosen))
            holder = BoxLayout(size_hint_y=None, height=dp(48) * 3 + dp(16), padding=[0, 0])
            holder.add_widget(Widget())
            holder.add_widget(grid)
            holder.add_widget(Widget())
            chooser = app.popup("Pick a colour", [], extra=holder, ok="Cancel")

        swatch.bind(on_release=lambda *_: pick_colour())
        card.add_widget(row(swatch, name))

        limit = make_input(pence_to_plain(cat["monthly_limit"]) if cat and cat["monthly_limit"] else "",
                           f"Limit ({app.settings['currency']})")

        def save():
            values, errors = check_category(name.text, state["colour"], limit.text)
            if not errors and app.ledger.category_name_taken(values[0], cat["id"] if cat else None):
                errors.append(f"You already have a category called {values[0]}.")
            if errors:
                app.popup("Please fix these", errors)
                return
            if cat:
                app.ledger.update_category(cat["id"], *values)
                app.toast(f"Updated {values[0]}")
            else:
                app.ledger.add_category(*values)
                app.toast(f"Added {values[0]}")
            self.refresh()

        if cat:
            def really_delete():
                app.ledger.delete_category(cat["id"])
                app.toast("Category deleted")
                self.refresh()
            delete = FlatButton("Delete", lambda: app.confirm(
                f"Delete {cat['name']}?", f"{cat['uses']} transaction(s) use it. They'll be kept, but become uncategorised.",
                "Delete", really_delete), "danger", size=14, size_hint_x=None, width=dp(88))
            card.add_widget(row(limit, FlatButton("Save", save, size=14, size_hint_x=None, width=dp(80)), delete))
        else:
            card.add_widget(row(limit, FlatButton("Add", save, size=14, size_hint_x=None, width=dp(80))))
        return card


class SettingsPage(Page):
    max_width = dp(640)

    def build(self):
        app, current = self.app, self.app.settings
        state = {"theme": current["theme"]}
        self.body.add_widget(Text("Settings", size=22, bold=True))

        card = Card(spacing=dp(14))
        card.add_widget(Text("Make it yours", size=17, bold=True))
        name = make_input(current["app_name"])
        card.add_widget(label_above("App name", name))
        currency = make_spinner(current["currency"], CURRENCIES)
        budget = make_input(pence_to_plain(int(current["monthly_budget"])))
        card.add_widget(row(label_above("Currency", currency), label_above("Monthly budget", budget), height=76))

        dark = FlatButton("Dark", None, "ghost")
        light = FlatButton("Light", None, "ghost")

        def choose(theme):
            state["theme"] = theme
            dark.set_style("accent" if theme == "dark" else "ghost")
            light.set_style("accent" if theme == "light" else "ghost")

        dark.bind(on_release=lambda *_: choose("dark"))
        light.bind(on_release=lambda *_: choose("light"))
        choose(state["theme"])
        card.add_widget(label_above("Theme", row(dark, light)))

        accent = make_input(current["accent"], "#3ddc97")
        swatches = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        for colour in ACCENTS:
            swatches.add_widget(Swatch(colour, colour == current["accent"],
                                       lambda c: setattr(accent, "text", c)))
        card.add_widget(label_above("Accent colour (tap one, or type your own)", swatches))
        card.add_widget(accent)

        def save():
            values, errors = check_settings(name.text, currency.text, state["theme"], accent.text, budget.text)
            if errors:
                app.popup("Please fix these", errors)
                return
            app.ledger.save_settings(values)
            app.restyle("Settings saved")

        card.add_widget(FlatButton("Save settings", save))
        self.body.add_widget(card)

        data = Card(spacing=dp(12))
        data.add_widget(Text("Your data", size=17, bold=True))
        data.add_widget(Text("Everything is saved on this phone, in the app's own storage. Nothing is sent anywhere.",
                             color="muted"))
        data.add_widget(row(FlatButton("Export CSV", app.export_csv, "ghost"),
                            FlatButton("Import CSV", app.import_csv, "ghost")))
        if not app.ledger.has_transactions():
            data.add_widget(FlatButton("Load demo data", app.load_demo, "ghost"))
        self.body.add_widget(data)


# ---------- the app ----------

def shift_month(month, step):
    year, number = map(int, month.split("-"))
    number += step
    year += (number - 1) // 12
    number = (number - 1) % 12 + 1
    return f"{year:04d}-{number:02d}"


def month_name(month):
    year, number = map(int, month.split("-"))
    return date(year, number, 1).strftime("%B %Y")


class FinanceTrackerApp(App):
    title = "Lloyds finance tracker"

    def data_dir(self):
        return self.user_data_dir

    def build(self):
        Window.softinput_mode = "below_target"  # keep the box you're typing in above the keyboard
        self.ledger = Ledger(os.path.join(self.data_dir(), "ledger.db"))
        self.month = date.today().strftime("%Y-%m")
        self.editing = None
        self.filter_category, self.filter_search = "", ""
        self.wide = Window.width > WIDE
        self.page = "home"
        Window.bind(size=self.on_resize, on_keyboard=self.on_key)
        self.root_box = FloatLayout()
        self.apply_theme()
        self.assemble()
        return self.root_box

    # ----- look and layout -----

    def apply_theme(self):
        self.settings = self.ledger.settings()
        THEME.clear()
        THEME.update(THEMES[self.settings["theme"]], accent=self.settings["accent"])
        Window.clearcolor = col("bg")
        self.title = self.settings["app_name"]

    def assemble(self):
        """Build the whole window: top bar, pages and tab bar."""
        self.root_box.clear_widgets()
        frame = BoxLayout(orientation="vertical")

        top = BoxLayout(size_hint_y=None, height=dp(64), padding=[dp(16), dp(8)], spacing=dp(12))
        logo = Label(text=self.settings["app_name"][:1].upper(), bold=True, font_size=sp(18), color=col("#0b0d10"),
                     size_hint=(None, None), size=(dp(38), dp(38)), pos_hint={"center_y": 0.5})
        backdrop(logo, col("accent"), radius=11)
        top.add_widget(logo)
        name = Label(text=self.settings["app_name"], bold=True, font_size=sp(18), color=col("text"),
                     halign="left", valign="middle", shorten=True)
        name.bind(size=lambda w, *_: setattr(w, "text_size", w.size))
        top.add_widget(name)
        top.add_widget(FlatButton("+ Add", lambda: self.open_form(), size=15, size_hint_x=None, width=dp(96),
                                  pos_hint={"center_y": 0.5}))
        frame.add_widget(top)

        self.pages = ScreenManager(transition=FadeTransition(duration=0.12))
        for key, page in (("home", HomePage), ("activity", ActivityPage), ("form", FormPage),
                          ("categories", CategoriesPage), ("settings", SettingsPage)):
            self.pages.add_widget(page(self, name=key))
        frame.add_widget(self.pages)

        tabs = BoxLayout(size_hint_y=None, height=dp(68), padding=[dp(8), dp(8)], spacing=dp(6))
        with tabs.canvas.before:
            Color(*col("surface"))
            tab_bg = Rectangle()
            Color(*col("border"))
            tab_line = Rectangle()
        tabs.bind(pos=lambda w, *_: (setattr(tab_bg, "pos", w.pos), setattr(tab_line, "pos", (w.x, w.top - dp(1)))),
                  size=lambda w, *_: (setattr(tab_bg, "size", w.size), setattr(tab_line, "size", (w.width, dp(1)))))
        self.tab_buttons = {}
        for key, label in (("home", "Home"), ("activity", "Activity"), ("categories", "Categories"), ("settings", "Settings")):
            button = FlatButton(label, (lambda k=key: self.go(k)), "tab", size=14, height=52)
            self.tab_buttons[key] = button
            tabs.add_widget(button)
        frame.add_widget(tabs)
        self.root_box.add_widget(frame)

        self.toast_label = Label(text="", font_size=sp(15), bold=True, color=col("text"), opacity=0,
                                 size_hint=(None, None), padding=(dp(18), dp(12)))
        self.toast_label.bind(texture_size=lambda w, *_: setattr(w, "size", w.texture_size))
        backdrop(self.toast_label, col("surface2"))
        self.root_box.add_widget(self.toast_label)
        self.go(self.page)

    def on_resize(self, *_):
        """The Fold moved between screens (or the window was resized): re-lay out if the column count changed."""
        # Kivy doesn't always move the pages back above the tab bar after a resize, so line them up again
        Clock.schedule_once(self._realign, 0.05)
        wide = Window.width > WIDE
        if wide != self.wide:
            self.wide = wide
            # wait a moment so the window has finished changing size before re-laying out
            Clock.schedule_once(lambda *_: self.pages.current_screen.refresh(), 0.05)

    def _realign(self, *_):
        for page in self.pages.screens:
            page.pos = self.pages.pos

    def on_key(self, window, key, *args):
        if key == 27 and self.page != "home":  # Android back button goes home instead of closing the app
            self.go("home")
            return True
        return False

    def restyle(self, message=None):
        self.apply_theme()
        self.assemble()
        if message:
            self.toast(message)

    # ----- moving around -----

    def go(self, page):
        self.page = page
        for key, button in self.tab_buttons.items():
            button.set_style("tab-on" if key == page or (page == "form" and key == "activity") else "tab")
        if self.pages.current == page:
            self.pages.current_screen.refresh()
        else:
            self.pages.current = page

    def open_form(self, tx_id=None):
        self.editing = tx_id
        self.go("form")

    def set_month(self, month):
        self.month = month
        self.pages.current_screen.refresh()

    # ----- helpers the pages use -----

    def money(self, pence):
        return format_money(pence, self.settings["currency"])

    def toast(self, message):
        label = self.toast_label
        label.text = message
        label.texture_update()
        label.size = label.texture_size
        label.center_x = Window.width / 2
        label.y = dp(84)
        Animation.cancel_all(label)
        (Animation(opacity=1, d=0.15) + Animation(d=1.8) + Animation(opacity=0, d=0.3)).start(label)

    def popup(self, title, lines, extra=None, ok="OK", buttons=None):
        content = BoxLayout(orientation="vertical", spacing=dp(12), size_hint_y=None, padding=[dp(4), dp(8)])
        content.bind(minimum_height=content.setter("height"))
        for line in lines:
            content.add_widget(Text(line, size=15))
        if extra:
            content.add_widget(extra)
        window = Popup(title=title, content=content, size_hint=(None, None), auto_dismiss=True,
                       width=min(Window.width - dp(32), dp(460)), background="", background_color=col("surface"),
                       title_color=col("text"), title_size=sp(18), separator_color=col("accent"))
        bar = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        for text, action, style in (buttons or []):
            bar.add_widget(FlatButton(text, (lambda a=action: (window.dismiss(), a())), style))
        bar.add_widget(FlatButton(ok, window.dismiss, "ghost" if buttons else "accent"))
        content.add_widget(bar)
        content.bind(height=lambda *_: setattr(window, "height", content.height + dp(80)))
        window.height = content.height + dp(80)
        window.open()
        return window

    def confirm(self, title, message, action_text, action):
        self.popup(title, [message], ok="Cancel", buttons=[(action_text, action, "danger")])

    def load_demo(self):
        count = self.ledger.load_demo()
        self.toast(f"Added {count} example transactions" if count else "Demo data only loads into an empty ledger")
        self.go("home")

    def export_csv(self):
        folder = os.path.join(self.data_dir(), "exports")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"lloyds-finance-tracker-{date.today().isoformat()}.csv")
        count = self.ledger.export_csv(path)
        self.popup("Exported", [f"Saved {count} transactions to:", path])

    def import_csv(self):
        path = os.path.join(self.data_dir(), "import.csv")
        if not os.path.exists(path):
            self.popup("No file to import", [
                "Put a file called import.csv here, then tap Import again:", path,
                "It needs the columns date, description, amount, type and category."])
            return
        try:
            with open(path, encoding="utf-8-sig") as f:
                text = f.read()
        except UnicodeDecodeError:
            self.popup("Couldn't read the file", ["Save it as CSV (UTF-8) and try again."])
            return
        count, errors = self.ledger.import_csv(text)
        if errors:
            self.popup("Nothing was imported", errors[:12] + ([f"…and {len(errors) - 12} more."] if len(errors) > 12 else []))
        else:
            self.toast(f"Imported {count} transactions")
            self.go("activity")


if __name__ == "__main__":
    FinanceTrackerApp().run()

"""Manim animations for the GARCH market-risk project (no LaTeX needed).

Render:  .venv/bin/manim -qm animations/scenes.py FearVsGreed
         .venv/bin/manim -qm animations/scenes.py RiskThermostat
"""
import json
import os

import numpy as np
from manim import (DOWN, LEFT, RIGHT, UP, UL, Axes, Create, Dot, FadeIn, Flash,
                   Line, Scene, Text, ValueTracker, VGroup, Write, always_redraw)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = json.load(open(os.path.join(ROOT, "results", "garch_results.json")))
BLUE, ORANGE, GRAY, RED = "#2a78d6", "#eb6834", "#8a8984", "#d64545"


def label(s, size=26, color="#ffffff"):
    return Text(s, font_size=size, color=color)


class FearVsGreed(Scene):
    """Sweep today's surprise from -6% to +6%; draw tomorrow's volatility for both models."""

    def construct(self):
        g, j = RES["models"]["garch-n"]["params"], RES["models"]["gjr-t"]["params"]
        lr = lambda p: p["omega"] / (1 - p["persistence"])

        def vol_n(e):
            return np.sqrt(g["omega"] + g["alpha"] * e * e + g["beta"] * lr(g))

        def vol_j(e):
            return np.sqrt(j["omega"] + (j["alpha"] + j["gamma"] * (e < 0)) * e * e + j["beta"] * lr(j))

        title = label("Fear vs greed: how tomorrow's risk reacts to today's surprise", 28).to_edge(UP)
        ax = Axes(x_range=[-6, 6, 2], y_range=[0.8, 2.8, 0.4], x_length=10, y_length=5,
                  axis_config={"include_numbers": True, "font_size": 20, "label_constructor": Text}).shift(DOWN * 0.4)
        xl = label("today's surprise (%)", 20).next_to(ax, DOWN, buff=0.2)
        yl = label("tomorrow's volatility (%)", 20).rotate(np.pi / 2).next_to(ax, LEFT, buff=0.2)
        self.play(Write(title), Create(ax), FadeIn(xl, yl))

        e = ValueTracker(-6)
        trace_n = always_redraw(lambda: ax.plot(vol_n, x_range=[-6, max(e.get_value(), -5.99)], color=BLUE))
        trace_j = always_redraw(lambda: ax.plot(vol_j, x_range=[-6, max(e.get_value(), -5.99)], color=ORANGE))
        dn = always_redraw(lambda: Dot(ax.c2p(e.get_value(), vol_n(e.get_value())), color=BLUE))
        dj = always_redraw(lambda: Dot(ax.c2p(e.get_value(), vol_j(e.get_value())), color=ORANGE))
        legend = VGroup(label("Original GARCH: same reaction to good and bad news", 20, BLUE),
                        label("Revised GJR: bad news raises risk far more", 20, ORANGE)
                        ).arrange(DOWN, aligned_edge=LEFT).to_corner(UL).shift(DOWN * 0.9 + RIGHT * 0.6)
        self.add(trace_n, trace_j, dn, dj)
        self.play(FadeIn(legend))
        self.play(e.animate.set_value(6), run_time=6, rate_func=lambda t: t)
        self.wait(0.5)

        note = label(f"After -3%: GJR {vol_j(-3):.2f}% vs GARCH {vol_n(-3):.2f}%.   "
                     f"After +3%: GJR {vol_j(3):.2f}%.", 22).next_to(xl, DOWN, buff=0.15)
        self.play(Write(note))
        self.wait(2)


class RiskThermostat(Scene):
    """Feb-Apr 2020, day by day: each model's 1% VaR floor moves, breaches flash."""

    def construct(self):
        w = RES["window"]
        d = np.array(w["dates"])
        m = (d >= 20200201) & (d < 20200501)
        r = np.array(w["returns"])[m]
        series = [("Naive 250-day rule", "var_rolling", GRAY),
                  ("Original GARCH", "var_garch-n", BLUE),
                  ("Revised GJR-t", "var_gjr-t", ORANGE)]
        n = len(r)

        title = label("The risk thermostat: Feb - Apr 2020, one day at a time", 28).to_edge(UP)
        ax = Axes(x_range=[0, n, 10], y_range=[-14, 10, 4], x_length=11, y_length=5.2,
                  axis_config={"include_numbers": False}, y_axis_config={"include_numbers": True, "label_constructor": Text,
                                                                         "font_size": 18}).shift(DOWN * 0.5)
        yl = label("daily return / 1% VaR floor (%)", 18).rotate(np.pi / 2).next_to(ax, LEFT, buff=0.15)
        self.play(Write(title), Create(ax), FadeIn(yl))

        counters, counts = VGroup(), {k: 0 for _, k, _ in series}
        for name, k, c in series:
            counters.add(label(f"{name}: 0 breaches", 20, c))
        counters.arrange(RIGHT, buff=0.6).next_to(title, DOWN, buff=0.15)
        self.add(counters)

        prev = {}
        for i in range(n):
            x = i + 0.5
            bar = Line(ax.c2p(x, 0), ax.c2p(x, r[i]), stroke_width=5,
                       color="#cccccc" if r[i] >= 0 else "#999999")
            segs = []
            for name, k, c in series:
                v = np.array(w[k])[m][i]
                if k in prev:
                    segs.append(Line(ax.c2p(x - 1, prev[k]), ax.c2p(x, v), color=c, stroke_width=3))
                prev[k] = v
            self.add(bar, *segs)
            hits = []
            for j_, (name, k, c) in enumerate(series):
                if r[i] < np.array(w[k])[m][i]:
                    counts[k] += 1
                    new = label(f"{name}: {counts[k]} breaches", 20, c).move_to(counters[j_])
                    counters[j_].become(new)
                    hits.append(Flash(Dot(ax.c2p(x, r[i])), color=c, flash_radius=0.25))
            if hits:
                bar.set_color(RED)
                self.play(*hits, run_time=0.35)
            else:
                self.wait(0.06)

        punch = label("Calm 2019 fooled the naive rule. GARCH models turned the heat up within days.",
                      22).to_edge(DOWN, buff=0.15)
        self.play(Write(punch))
        self.wait(2.5)

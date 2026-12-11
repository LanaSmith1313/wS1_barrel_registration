"""Schematic for docs/outputs.md: what ccf_field is, and how a unit with an atlas-space position gets its barrel.
Usage: python docs/figures/ccf_field_explained.py docs/figures/ccf_field_explained  (writes .png and .svg)"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import ConnectionPatch, Ellipse, FancyBboxPatch

OUT = sys.argv[1]
ORANGE, GREEN, GREY, INK, BLUE = "#E07B00", "#1E9E4A", "#B9B9B9", "#222222", "#2A6FDB"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})

# atlas barrels: rows B, C, D (top to bottom) x arcs 1..3 (left to right), atlas coordinates
names = {(r, a): f"{r}{a}" for r in "BCD" for a in (1, 2, 3)}
centre = {k: np.array([k[1] - 1.0, "DCB".index(k[0]) * 1.0]) for k in names}

# this brain: the tissue barrels sit one arc to the left of where the whole-brain registration puts the atlas ones
def tissue(p):
    th = np.deg2rad(8)
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    return R @ (p - [1, 1]) * 0.95 + [1, 1] + [-0.95, 0.12]

v = tissue(centre[("C", 2)])           # a voxel in the brain, inside the tissue barrel C2
g = v.copy()                            # brainreg: brain position -> whole-brain CCF position (drawn as identity)
c = centre[("C", 2)] + [0.08, -0.06]    # barrelreg: corrected CCF position


def space(ax, title, sub, colour):
    ax.set_xlim(-2.3, 4.0)
    ax.set_ylim(-0.95, 3.55)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((-2.2, -0.85), 6.1, 4.3, boxstyle="round,pad=0.02,rounding_size=0.15",
                                fc=colour, ec="#cccccc", lw=1))
    ax.text(-2.05, 3.3, title, fontsize=12.5, fontweight="bold", va="top")
    ax.text(-2.05, 3.0, sub, fontsize=9.5, va="top", color="#555555")


def atlas_barrels(ax, lw=1.4, col=INK, ls="-", labels=True, alpha=1.0):
    for k, n in names.items():
        ax.add_patch(Ellipse(centre[k], 0.86, 0.78, fc="none", ec=col, lw=lw, ls=ls, alpha=alpha))
        if labels:
            ax.text(*centre[k] + [0, 0.24], n, ha="center", va="center", fontsize=9, color=col, alpha=alpha)


def brain(ax, refined=True, glob=True):
    for k in names:
        p = tissue(centre[k])
        ax.add_patch(Ellipse(p, 0.74, 0.66, angle=8, fc=GREY, ec="none", alpha=0.75))
        if refined:
            ax.add_patch(Ellipse(p, 0.84, 0.76, angle=8, fc="none", ec=GREEN, lw=1.6))
            ax.text(*p + [0, -0.25], names[k], ha="center", va="center", fontsize=9, color=GREEN, fontweight="bold")
    if glob:  # the atlas barrels where the whole-brain registration puts them in this brain (registered_atlas)
        for k in names:
            ax.add_patch(Ellipse(centre[k], 0.86, 0.78, fc="none", ec=ORANGE, lw=1.3, ls=(0, (4, 3))))
            ax.text(*centre[k] + [0.0, 0.25], names[k], ha="center", va="center", fontsize=9, color=ORANGE)


def arrow(fig, a1, p1, a2, p2, col, ls="-", rad=0.0, lw=2.0):
    fig.add_artist(ConnectionPatch(p1, p2, "data", "data", axesA=a1, axesB=a2, color=col, lw=lw, ls=ls,
                                   arrowstyle="-|>", mutation_scale=16, connectionstyle=f"arc3,rad={rad}",
                                   shrinkA=6, shrinkB=6, zorder=5))


def dot(ax, p, col, m="o", s=60, z=6):
    ax.scatter(*p, s=s, c=col, marker=m, zorder=z, edgecolors="white", linewidths=1.2)


fig = plt.figure(figsize=(15, 14.5))
fig.text(0.02, 0.985, "a   What ccf_field is", fontsize=15, fontweight="bold", va="top")
fig.text(0.02, 0.49, "b   From a unit to its barrel", fontsize=15, fontweight="bold", va="top")

# ---------------------------------------------------------------- panel a
A1 = fig.add_axes([0.02, 0.6, 0.36, 0.37])
A2 = fig.add_axes([0.62, 0.6, 0.36, 0.37])
space(A1, "Brain (sample space)", "the brainreg downsampled image of this brain:\ngrey = barrels seen in the tissue",
      "#fafafa")
space(A2, "Atlas space (Allen CCF)", "the reference brain: atlas barrels", "#f4f7fb")
brain(A1)
atlas_barrels(A2)
dot(A1, v, INK, s=80)
A1.annotate("voxel v", v, xytext=(-2.05, -0.6), fontsize=10.5, fontweight="bold",
            arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
dot(A2, g, ORANGE, s=80)
dot(A2, c, GREEN, s=80)
A2.text(g[0] - 0.55, g[1], "whole-brain\nposition of v", ha="right", va="center", fontsize=9, color=ORANGE)
A2.text(c[0] + 1.6, c[1] + 0.06, "corrected\nposition of v", ha="left", va="center", fontsize=9, color=GREEN)
arrow(fig, A1, v, A2, g, ORANGE, ls=(0, (5, 3)), rad=-0.22)
arrow(fig, A1, v, A2, c, GREEN, rad=0.22)
fig.text(0.5, 0.915, "brainreg  deformation_field_{0,1,2}.tiff", ha="center", color=ORANGE, fontsize=11.5,
         fontweight="bold")
fig.text(0.5, 0.897, "whole-brain registration: v lands in C1", ha="center", color=ORANGE, fontsize=10)
fig.text(0.5, 0.655, "barrelreg  ccf_field_{0,1,2}.tif", ha="center", color=GREEN, fontsize=11.5, fontweight="bold")
fig.text(0.5, 0.637, "barrel fit: v lands in C2", ha="center", color=GREEN, fontsize=10)

legend_a = (
    "Both files are 3 volumes on the brain's own grid: for every brain voxel v they store an Allen CCF position\n"
    "(ap, dv, ml in mm; × 100 = 10 µm atlas voxel). deformation_field is the whole-brain answer, everywhere.\n"
    "ccf_field is barrelreg's answer, only in the barrel field (NaN elsewhere): it replaces deformation_field there.\n"
    "barrels_corrected_full.tif is on the same grid: the barrel of every voxel (here v → C2), i.e. the atlas barrel at\n"
    "its corrected position. Dashed orange in the brain = atlas barrels where the whole-brain registration puts them;\n"
    "green = where the barrel fit puts them, on the tissue barrels."
)
fig.text(0.04, 0.6, legend_a, fontsize=10.2, va="top", linespacing=1.45)

# ---------------------------------------------------------------- panel b
B1 = fig.add_axes([0.02, 0.115, 0.36, 0.355])
B2 = fig.add_axes([0.62, 0.115, 0.36, 0.355])
space(B1, "Brain (sample space)", "barrelreg output: barrels_corrected_full.tif, ccf_field_{0,1,2}.tif", "#fafafa")
space(B2, "Atlas space (Allen CCF)", "where your ephys alignment puts the unit", "#f4f7fb")
brain(B1, glob=False)
atlas_barrels(B2, col="#888888")
u = g + [0.03, 0.04]
dot(B2, u, BLUE, m="*", s=320)
B2.text(u[0] - 1.55, u[1] - 0.05, "1  unit u", fontsize=11, color=BLUE, fontweight="bold")
dot(B1, v, INK, s=80)
dot(B2, c, GREEN, s=80)


def badge(fig, x, y, n, text, col):
    fig.text(x, y, f" {n} ", fontsize=11, fontweight="bold", color="white", va="center", ha="center",
             bbox=dict(boxstyle="circle,pad=0.25", fc=col, ec="none"))
    fig.text(x + 0.018, y, text, fontsize=10.2, va="center", ha="left", linespacing=1.35)


arrow(fig, B2, u, B1, v, BLUE, rad=0.25)
arrow(fig, B1, v, B2, c, GREEN, rad=0.25)
fig.text(0.5, 0.345, "2", fontsize=11, fontweight="bold", color="white", ha="center", va="center",
         bbox=dict(boxstyle="circle,pad=0.25", fc=BLUE, ec="none"))
fig.text(0.5, 0.325, "find v: the brain voxel whose\ndeformation_field position is nearest u",
         ha="center", va="top", fontsize=10, color=BLUE)
fig.text(0.5, 0.185, "4", fontsize=11, fontweight="bold", color="white", ha="center", va="center",
         bbox=dict(boxstyle="circle,pad=0.25", fc=GREEN, ec="none"))
fig.text(0.5, 0.165, "ccf_field at v = corrected position c\nlayer = atlas annotation at c",
         ha="center", va="top", fontsize=10, color=GREEN)
B1.annotate("3  barrels_corrected_full at v = C2", v, xytext=(-2.05, -0.6), fontsize=10.5, fontweight="bold",
            arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
B2.text(c[0] + 1.6, c[1] + 0.06, "c: in C2,\nlayer e.g. L4", ha="left", va="center", fontsize=9, color=GREEN)

steps = [
    (1, "Unit position u: the CCF position of the unit's peak channel from your ephys alignment (atlas space). The\n"
        "alignment is built on the whole-brain registration, so u is a whole-brain position: in the atlas it falls in C1.", BLUE),
    (2, "Take u back into the brain: v = the voxel whose deformation_field value is nearest u (k-d tree). This inverts the\n"
        "whole-brain registration, the step the alignment was built on.", BLUE),
    (3, "Barrel: read barrels_corrected_full.tif at v → C2 (0 = septum or outside the barrel field).", INK),
    (4, "Corrected position and layer: read ccf_field at v → c; the layer is the barrel-atlas structure at c\n"
        "(e.g. SSp-bfd-C2-4). Brains decided use_global: keep the alignment's labels.", GREEN),
]
y = 0.085
for n, t, col in steps:
    badge(fig, 0.04, y, n, t, col)
    y -= 0.03 if "\n" not in t else 0.043
fig.savefig(OUT + ".png", dpi=110, bbox_inches="tight", facecolor="white")
fig.savefig(OUT + ".svg", bbox_inches="tight", facecolor="white")

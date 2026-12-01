"""Charts for chapter 4 (static, print). Numbers from EVALUATION.md, 2026-11-18 and 2026-10-30."""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = pathlib.Path(__file__).parent / "fig"
BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, MUTED, GRID = "#2b2b2b", "#6b6b6b", "#e4e4e4"
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.edgecolor": "#bdbdbd"})


def tidy(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_axisbelow(True)


# 4.1 live runs, real window, 18 Nov (night), branch fix/live-checkout
tasks = ["Readings order\n(to final screen)", "Readings price", "Pakistan Railways\nsearch", "OLX price", "PakWheels car",
         "Zameen rent", "Dawn top story"]
passed = [5, 2, 1, 2, 2, 2, 2]
runs = [6, 2, 2, 2, 2, 2, 2]
fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=200)
y = range(len(tasks))[::-1]
ax.barh(list(y), runs, height=0.55, color="#ffffff", edgecolor="#9e9e9e", linewidth=0.8, label="runs")
ax.barh(list(y), passed, height=0.55, color=BLUE, label="passed")
for yy, p, r in zip(y, passed, runs):
    ax.text(r + 0.12, yy, f"{p} of {r}", va="center", fontsize=9.5, color=INK)
ax.set_yticks(list(y), tasks, fontsize=9)
ax.set_xlim(0, 7)
ax.set_xlabel("runs (outline) and passes (filled)")
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
tidy(ax)
ax.legend(frameon=False, loc="lower right", fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "f41_live_runs.png", facecolor="white")

# 4.2 model calls: first run against a later run of the same goal (recipes)
t2 = ["Readings price", "OLX price", "PakWheels", "Zameen", "Dawn"]
first = [3, 5, 3, 4, 2]
later = [1, 4, 2, 1, 1]
fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=200)
x = range(len(t2))
w = 0.34
ax.bar([i - w / 2 - 0.01 for i in x], first, width=w, color=BLUE, label="first run")
ax.bar([i + w / 2 + 0.01 for i in x], later, width=w, color=ORANGE, label="later run (recipe kept)")
for i, (a, b) in enumerate(zip(first, later)):
    ax.text(i - w / 2 - 0.01, a + 0.08, str(a), ha="center", fontsize=9)
    ax.text(i + w / 2 + 0.01, b + 0.08, str(b), ha="center", fontsize=9)
ax.set_xticks(list(x), t2, fontsize=9)
ax.set_ylabel("model calls")
ax.set_ylim(0, 6)
ax.yaxis.grid(True, color=GRID, linewidth=0.8)
tidy(ax)
ax.legend(frameon=False, fontsize=9, loc="upper right")
fig.tight_layout()
fig.savefig(OUT / "f42_model_calls.png", facecolor="white")

# 4.3 estimator against the provisional rules (two measures, two panels)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.8), dpi=200)
names = ["trained\nestimator", "hand-written\nrules"]
a1.bar([0, 1], [6, 2], width=0.5, color=[BLUE, "#9e9e9e"])
for i, v in enumerate([6, 2]):
    a1.text(i, v + 0.15, f"{v} of 8", ha="center", fontsize=9.5)
a1.set_xticks([0, 1], names, fontsize=9)
a1.set_ylim(0, 8.5)
a1.set_title("Overwhelming pages caught", fontsize=10, loc="left")
a1.yaxis.grid(True, color=GRID, linewidth=0.8)
tidy(a1)
a2.bar([0, 1], [0.778, 0.492], width=0.5, color=[BLUE, "#9e9e9e"])
for i, v in enumerate([0.778, 0.492]):
    a2.text(i, v + 0.02, f"{v:.3f}", ha="center", fontsize=9.5)
a2.set_xticks([0, 1], names, fontsize=9)
a2.set_ylim(0, 1)
a2.set_title("Rank correlation with human ratings", fontsize=10, loc="left")
a2.yaxis.grid(True, color=GRID, linewidth=0.8)
tidy(a2)
fig.tight_layout()
fig.savefig(OUT / "f43_estimator.png", facecolor="white")
print("charts written")

# 4.4 live look-ups and comparisons on nine websites, 27 Nov, one run each (Haiku 5.5)
sites = ["dgip.gov.pk\nurgent passport fee", "nadra.gov.pk\nnew CNIC fee", "en.wikipedia.org\nKarachi population",
         "priceoye.pk\ncheapest Samsung", "pakwheels.com\ncheapest Alto", "daraz.pk\ncheapest Casio",
         "olx.com.pk\ncheapest laptop", "mega.pk\nphone under 40k", "shophive.com\ncheapest HP laptop"]
secs = [44, 34, 46, 66, 52, 49, 27, 38, 33]
first_time = [False, True, True, True, False, False, False, True, True]
fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=200)
y = list(range(len(sites)))[::-1]
cols = [ORANGE if f else BLUE for f in first_time]
ax.barh(y, secs, height=0.6, color=cols)
for yy, v in zip(y, secs):
    ax.text(v + 0.8, yy, f"{v} s", va="center", fontsize=9.5, color=INK)
ax.set_yticks(y, sites, fontsize=8.5)
ax.set_xlim(0, 75)
ax.set_xlabel("seconds to the answer (one run each; every answer checked by hand and right)")
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
tidy(ax)
import matplotlib.patches as mpatches
ax.legend(handles=[mpatches.Patch(color=BLUE, label="website used before"),
                   mpatches.Patch(color=ORANGE, label="never run before this night")],
          frameon=False, fontsize=9, loc="lower right")
fig.tight_layout()
fig.savefig(OUT / "f44_live_lookups.png", facecolor="white")
print("chart 4.4 written")

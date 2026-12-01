"""Diagrams added in revision 2.0: the two data flow diagrams, the package
diagram, the communication diagram, two more sequence diagrams and the view
layering figure. Run: python figs_extra.py  (writes fig/*.svg), then render.py.

Kept in its own module so that figs.py, which is long, is left alone.
"""
import pathlib

from diag import *  # noqa: F403

OUT = pathlib.Path(__file__).parent / "fig"
OUT.mkdir(exist_ok=True)
FIGS = {}


def fig(name):
    def wrap(f):
        FIGS[name] = f
        return f
    return wrap


# --------------------------------------------------------------- geometry
def ell_pt(cx, cy, rx, ry, tx, ty):
    """The point on an ellipse's edge in the direction of (tx, ty)."""
    dx, dy = tx - cx, ty - cy
    k = ((dx / rx) ** 2 + (dy / ry) ** 2) ** 0.5 or 1
    return cx + dx / k, cy + dy / k


def box_pt(x, y, w, h, tx, ty):
    """The point on a rectangle's edge in the direction of (tx, ty)."""
    cx, cy = x + w / 2, y + h / 2
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    sx = (w / 2) / abs(dx) if dx else 1e9
    sy = (h / 2) / abs(dy) if dy else 1e9
    s = min(sx, sy)
    return cx + dx * s, cy + dy * s


def perp(p, q, off):
    """p and q moved sideways by `off`, square to the line p->q."""
    (x1, y1), (x2, y2) = p, q
    dx, dy = x2 - x1, y2 - y1
    n = (dx * dx + dy * dy) ** 0.5 or 1
    ox, oy = -dy / n * off, dx / n * off
    return (x1 + ox, y1 + oy), (x2 + ox, y2 + oy)


def flow(p, q, label, off=0, lab_off=0, ret=False, size=11):
    """One data flow: an arrow from p to q with a label beside its middle."""
    a, b = perp(p, q, off) if off else (p, q)
    out = [line([a, b], marker_end="open", sw=1.25)]
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    if lab_off:
        (mx, my), _ = perp((mx, my), b, lab_off)
    out.append(label_on(mx, my, label, size, style="italic" if ret else "normal"))
    return "".join(out)


# ------------------------------------------------- context diagram (DFD 0)
@fig("f3a_context")
def context():
    b = []
    W, H = 1480, 730
    cx, cy, rx, ry = 740, 330, 170, 110

    def entity(x, y, w, h, label, fill=GREY):
        return rect(x, y, w, h, fill, LINE) + text(x + w / 2, y + h / 2, label, 12.5)

    b.append(entity(60, 282, 210, 100, "The person\n(and, at setup,\na helper)", "#eef4ff"))
    b.append(entity(1200, 80, 230, 100, "Target website\n(live, over HTTPS)"))
    b.append(entity(1200, 520, 230, 100, "Language model service\n(OpenRouter, Gemini, Groq)"))
    b.append(entity(600, 580, 280, 86, "Windows DPAPI\n(this account's own key store)"))

    b.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{BLUE}" stroke="{BLUE_S}" stroke-width="1.6"/>')
    b.append(text(cx, cy - 46, "0", 15, weight="bold"))
    b.append(line([(cx - rx * 0.84, cy - 30), (cx + rx * 0.84, cy - 30)], sw=1.1, color=BLUE_S))
    b.append(text(cx, cy + 16, "SIMBA\nSimplified Interface for\nMindful Browsing Assistance", 12.5))

    arrow = lambda pts: line(pts, marker_end="open", sw=1.25)
    # the person
    b.append(arrow([(572, 312), (274, 312)]))
    b.append(label_on(424, 284, "one step at a time, the choices,\nthe final screen, the result", 11))
    b.append(arrow([(274, 352), (570, 352)]))
    b.append(label_on(424, 382, "the goal, the answers,\n\"Do it\", \"Pay now\", the typed card", 11))
    # the website
    b.append(arrow([(884, 266), (1050, 266), (1050, 112), (1198, 112)]))
    b.append(label_on(968, 240, "clicks, typing, navigation,\nin the person's own session", 11))
    b.append(arrow([(1198, 152), (1092, 152), (1092, 300), (908, 300)]))
    b.append(label_on(1012, 330, "the page: accessibility\ntree, document, layout", 11))
    # the model
    b.append(arrow([(884, 394), (1050, 394), (1050, 554), (1198, 554)]))
    b.append(label_on(968, 424, "the goal and the numbered\nelements: no secret, nothing\nthe person typed, no card", 11))
    b.append(arrow([(1198, 592), (1092, 592), (1092, 362), (908, 362)]))
    b.append(label_on(1150, 470, "one move by number:\nclick(14), fill(7, ...)", 11))
    # the key store
    b.append(line([(740, 442), (740, 578)], marker_end="open", marker_start="open", sw=1.25))
    b.append(label_on(516, 508, "the profile and the saved key: encrypted\nhere, and decrypted in memory only\nlong enough to be typed into a page", 11))

    b.append(note(40, 30, 340, 96, "Data flow diagram, level 0 (context).\nEverything SIMBA keeps stays on this\ncomputer. The only data that leaves it\ngoes to the website the person asked\nfor, and to the model service."))
    b.append(note(1120, 650, 320, 56, "The card never crosses this boundary: the\nperson types it into the website's own page."))
    return svg(W, H, b)


# ------------------------------------------------------ DFD level 1
def proc(cx, cy, num, name, r=66, fill=BLUE, stroke=BLUE_S):
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            + line([(cx - r * 0.84, cy - r + 30), (cx + r * 0.84, cy - r + 30)], sw=1.1, color=stroke)
            + text(cx, cy - r + 16, str(num), 12.5, weight="bold")
            + text(cx, cy + 10, name, 10.8))


def store_box(x, y, w, tag, name, h=42):
    return (rect(x, y, w, h, GREY, LINE) + line([(x + 34, y), (x + 34, y + h)], sw=1.1)
            + text(x + 17, y + h / 2, tag, 11.5, weight="bold")
            + text(x + 34 + (w - 34) / 2, y + h / 2, name, 11))


@fig("f3b_dfd1")
def dfd1():
    b = []
    W, H = 1340, 1020
    R = 66
    arrow = lambda pts: line(pts, marker_end="open", sw=1.25)

    for x, y, w, h, lab, fill in [(40, 416, 180, 112, "The person", "#eef4ff"),
                                  (1120, 104, 190, 92, "Target website", GREY),
                                  (1120, 476, 190, 92, "Language model\nservice", GREY)]:
        b.append(rect(x, y, w, h, fill, LINE))
        b.append(text(x + w / 2, y + h / 2, lab, 12.5))

    P = {1: (430, 150), 2: (800, 150), 3: (430, 330), 4: (800, 510),
         5: (430, 510), 6: (800, 690), 7: (430, 870)}
    names = {1: "Settle the goal\nand the website", 2: "Read the page", 3: "Score the\ncognitive load",
             4: "Decide the\nnext move", 5: "Ask the person;\nshow the final screen",
             6: "Act on the page\nand verify", 7: "Present and\nkeep the result"}
    for n, (x, y) in P.items():
        b.append(proc(x, y, n, names[n]))

    b.append(store_box(120, 32, 250, "D2", "website catalogue"))
    b.append(store_box(40, 952, 250, "D1", "profile and vault"))
    b.append(store_box(320, 952, 250, "D3", "routines and recipes"))
    b.append(store_box(640, 952, 210, "D4", "traces"))
    b.append(store_box(880, 952, 250, "D5", "bookings and tiles"))

    # the person
    b.append(arrow([(220, 446), (392, 204)]))
    b.append(label_on(286, 296, "the goal; the website\ntyped or picked", 11))
    b.append(arrow([(220, 470), (375, 367)]))
    b.append(label_on(300, 408, "hesitation, pointer path, re-reads", 11))
    b.append(arrow([(364, 492), (222, 492)]))
    b.append(label_on(293, 464, "one question, one choice,\nthe final screen", 11))
    b.append(arrow([(222, 530), (366, 530)]))
    b.append(label_on(293, 556, "the answer,\n\"Do it\", \"Pay now\"", 11))
    b.append(arrow([(390, 817), (172, 528)]))
    b.append(label_on(252, 700, "the answer, ticket or\nreceipt, in plain words", 11))

    # the catalogue
    b.append(arrow([(330, 74), (377, 110)]))
    b.append(label_on(248, 112, "genre, notes, tested", 11))

    # the loop
    b.append(arrow([(496, 150), (734, 150)]))
    b.append(label_on(648, 128, "the start address", 11))
    b.append(arrow([(741, 179), (489, 301)]))
    b.append(label_on(626, 224, "page features: density,\ncontrols, overlays", 11))
    b.append(arrow([(430, 396), (430, 444)]))
    b.append(label_on(546, 420, "the detail level, and why", 11))
    b.append(arrow([(800, 216), (800, 444)]))
    b.append(label_on(800, 330, "the numbered\nelement list", 11))
    b.append(arrow([(734, 510), (496, 510)]))
    b.append(label_on(615, 486, "a move that needs the person", 11))
    b.append(arrow([(800, 576), (800, 624)]))
    b.append(label_on(876, 600, "a safe move", 11))
    b.append(arrow([(489, 539), (741, 661)]))
    b.append(label_on(668, 622, "the confirmed move", 11))
    b.append(arrow([(741, 719), (489, 841)]))
    b.append(label_on(626, 804, "the verified result,\nor the setback", 11))
    b.append(arrow([(734, 690), (590, 690), (590, 64), (800, 64), (800, 84)]))
    b.append(label_on(590, 540, "read the page again, to\ncheck the move took effect", 11))

    # the website and the model
    b.append(arrow([(866, 170), (1118, 170)]))
    b.append(label_on(992, 194, "a read over CDP", 11))
    b.append(arrow([(1118, 130), (868, 130)]))
    b.append(label_on(992, 108, "the page as it is now", 11))
    b.append(arrow([(866, 690), (1215, 690), (1215, 198)]))
    b.append(label_on(1215, 400, "click, fill, select,\nnavigate", 11))
    b.append(arrow([(866, 492), (1118, 492)]))
    b.append(label_on(992, 468, "elements, goal, history", 11))
    b.append(arrow([(1118, 532), (868, 532)]))
    b.append(label_on(992, 556, "one move by number", 11))

    # the stores
    b.append(arrow([(380, 556), (165, 556), (165, 952)]))
    b.append(label_on(165, 752, "the person's details,\ndecrypted only to type", 11))
    b.append(arrow([(430, 936), (430, 952)]))
    b.append(label_on(596, 934, "a completed task kept as a recipe", 11))
    b.append(arrow([(492, 888), (745, 888), (745, 952)]))
    b.append(label_on(790, 882, "every step, for replay", 11, anchor="start"))
    b.append(arrow([(496, 856), (1005, 856), (1005, 952)]))
    b.append(label_on(1005, 834, "the booking or order", 11))

    b.append(note(1030, 700, 290, 110, "Data flow diagram, level 1.\nProcess 6 never carries out a move that\nprocess 5 has not had confirmed, when\nthat move would change a record. The\nrule is one function, and every planner\nreaches the page through it."))
    return svg(W, H, b)


def _dfd1_old():
    b = []
    W, H = 1340, 1020
    R = 66

    person = (50, 420, 180, 104)
    site = (1120, 104, 190, 92)
    model = (1120, 476, 190, 92)
    for x, y, w, h, lab in [(*person, "The person"), (*site, "Target website"),
                            (*model, "Language model\nservice")]:
        b.append(rect(x, y, w, h, GREY if lab != "The person" else "#eef4ff", LINE))
        b.append(text(x + w / 2, y + h / 2, lab, 12.5))

    P = {1: (430, 150), 2: (800, 150), 3: (800, 330), 4: (800, 510),
         5: (430, 510), 6: (800, 690), 7: (430, 870)}
    names = {1: "Settle the goal\nand the website", 2: "Read the page", 3: "Score the\ncognitive load",
             4: "Decide the\nnext move", 5: "Ask the person;\nshow the final screen",
             6: "Act on the page\nand verify", 7: "Present and\nkeep the result"}
    for n, (x, y) in P.items():
        b.append(proc(x, y, n, names[n]))

    b.append(store_box(300, 32, 250, "D2", "website catalogue"))
    b.append(store_box(40, 952, 250, "D1", "profile and vault"))
    b.append(store_box(320, 952, 250, "D3", "routines and recipes"))
    b.append(store_box(600, 952, 230, "D4", "traces"))
    b.append(store_box(860, 952, 250, "D5", "bookings and tiles"))

    def pc(n):
        return P[n]

    def pp(n, m, label, off=0, lo=0):
        a = ell_pt(*pc(n), R, R, *pc(m))
        c = ell_pt(*pc(m), R, R, *pc(n))
        return flow(a, c, label, off=off, lab_off=lo)

    # the person's side
    px, py, pw, ph = person
    b.append(flow(box_pt(px, py, pw, ph, *pc(1)), ell_pt(*pc(1), R, R, px + pw, py),
                  "the goal; the website\ntyped or picked", lab_off=-6))
    b.append(flow(box_pt(px, py, pw, ph, *pc(3)), ell_pt(*pc(3), R, R, px + pw / 2, py + ph / 2),
                  "hesitation, pointer path,\nre-reads", off=0, lab_off=14))
    b.append(flow(ell_pt(*pc(5), R, R, px + pw, py + ph / 2), box_pt(px, py, pw, ph, *pc(5)),
                  "one question, one choice,\nthe final screen", off=14))
    b.append(flow(box_pt(px, py, pw, ph, *pc(5)), ell_pt(*pc(5), R, R, px + pw, py + ph / 2),
                  "the answer, \"Do it\", \"Pay now\"", off=14))
    b.append(flow(ell_pt(*pc(7), R, R, px + pw / 2, py + ph), box_pt(px, py, pw, ph, *pc(7)),
                  "the answer, ticket or receipt,\nin plain words", lab_off=-10))

    # the loop
    b.append(pp(1, 2, "the start address"))
    b.append(pp(2, 3, "page features: density,\ncontrols, overlays"))
    b.append(pp(3, 5, "the detail level,\nand why"))
    b.append(pp(4, 5, "a move that needs\nthe person"))
    b.append(pp(5, 6, "the confirmed move"))
    b.append(pp(4, 6, "a safe move"))
    b.append(pp(6, 7, "the verified result,\nor the setback"))
    # elements straight from 2 to 4, routed clear of 3
    b.append(line([(876, 150), (960, 150), (960, 510), (868, 510)], marker_end="open", sw=1.25))
    b.append(label_on(960, 330, "the numbered\nelement list", 11))
    # verification reads the page again
    b.append(line([(734, 690), (590, 690), (590, 150), (734, 150)], marker_end="open", sw=1.25, dash=None))
    b.append(label_on(590, 420, "read again, to check\nthe move took effect", 11))

    # the website and the model
    sx, sy, sw_, sh = site
    b.append(flow(box_pt(sx, sy, sw_, sh, *pc(2)), ell_pt(*pc(2), R, R, sx, sy + sh / 2),
                  "the page as it is now", off=12))
    b.append(flow(ell_pt(*pc(2), R, R, sx, sy + sh / 2), box_pt(sx, sy, sw_, sh, *pc(2)),
                  "a read over CDP", off=12))
    b.append(line([(866, 690), (1215, 690), (1215, 196)], marker_end="open", sw=1.25))
    b.append(label_on(1215, 430, "click, fill, select,\nnavigate", 11))
    mx, my, mw, mh = model
    b.append(flow(ell_pt(*pc(4), R, R, mx, my + mh / 2), box_pt(mx, my, mw, mh, *pc(4)),
                  "elements, goal, history", off=12))
    b.append(flow(box_pt(mx, my, mw, mh, *pc(4)), ell_pt(*pc(4), R, R, mx, my + mh / 2),
                  "one move by number", off=12))

    # the stores
    b.append(flow((430, 74), (425, 74), "", off=0))
    b.append(line([(430, 84), (430, 74)], marker_start="open", sw=1.25))
    b.append(label_on(486, 96, "genre, notes, tested", 11, anchor="start"))
    b.append(line([(370, 510), (165, 510), (165, 952)], marker_end="open", sw=1.25))
    b.append(label_on(165, 740, "the person's details,\ndecrypted only to type", 11))
    b.append(line([(430, 936), (430, 952)], marker_end="open", sw=1.25))
    b.append(label_on(500, 922, "a completed task\nkept as a recipe", 11, anchor="start"))
    b.append(line([(480, 912), (660, 912), (660, 952)], marker_end="open", sw=1.25))
    b.append(label_on(700, 898, "every step, for replay", 11, anchor="start"))
    b.append(line([(492, 880), (985, 880), (985, 952)], marker_end="open", sw=1.25))
    b.append(label_on(985, 862, "the booking or order", 11))

    b.append(note(1040, 740, 280, 96, "Data flow diagram, level 1.\nProcess 6 never runs a move that\nprocess 5 has not had confirmed,\nwhen the move would change a\nrecord. That rule is one function."))
    return svg(W, H, b)


# ------------------------------------------------------- package diagram
@fig("f3c_packages")
def packages():
    b = []
    W, H = 1280, 820
    RAHAM, NAHAIL, ALY = "#dae8fc", "#d5e8d4", "#fff2cc"

    b.append(package(30, 56, 390, 470, "frontend/  (TypeScript)", fill="#fcfcfc", tab_w=250))
    b.append(package(470, 56, 780, 470, "backend/  (Python 3.12)", fill="#fcfcfc", tab_w=230))

    def sub(x, y, w, h, name, inner, fill):
        return package(x, y, w, h, name, fill=fill, tab_w=min(w - 40, len(name) * 7.6 + 18), size=11.5) + \
            ltext(x + 12, y + 44, inner, 10.6, line_h=14)

    b.append(sub(52, 96, 346, 96, "electron/", "main.ts  window, the two views, placement\npreload.ts  the only bridge\nviews.ts  covering, fitting, help-me zoom", ALY))
    b.append(sub(52, 206, 346, 108, "src/screens/", "Home, Task, Final, HelpMe, Teach,\nBookings, Settings, Welcome\nthree detail levels, folding", ALY))
    b.append(sub(52, 328, 346, 86, "src/state/, src/lib/", "store.ts (Zustand), connection.ts\ntelemetry.ts  hesitation, pointer path", ALY))
    b.append(sub(52, 428, 346, 82, "src/design/", "copy.ts  every sentence said\nindex.css  the ledger design language", ALY))

    b.append(sub(492, 96, 360, 104, "orchestrator/", "loop.py  perceive, decide, act, verify\ncarry_out  the final screen and payment\nrouter.py, details.py, app.py", RAHAM))
    b.append(sub(492, 214, 360, 96, "orchestrator/planners/", "flows.py  written plans\nai.py  the language model planner\nroutines.py, recipes.py, traces.py", RAHAM))
    b.append(sub(492, 324, 360, 88, "llm/, tools/rating/", "llm.py  providers and the fallback chain\nthe rating tool and its corpus", RAHAM))
    b.append(sub(492, 426, 360, 84, "estimator/", "page_features.py, page_model.py\n(ridge regression), rules.py, fuse.py", RAHAM))

    b.append(sub(876, 96, 352, 104, "perception/", "serializer.py  one numbered list\noverlays.py  what covers what\ninteractivity.py  controls the tree misses", NAHAIL))
    b.append(sub(876, 214, 352, 96, "perception/readers/", "tables.py, facts.py, compare.py\nthe answer read word for word", NAHAIL))
    b.append(sub(876, 324, 352, 88, "vault/, profile/", "vault.py, profile.py\nWindows DPAPI; never in a prompt", ALY))
    b.append(sub(876, 426, 352, 84, "catalogue/, bookings/", "catalogue.py  31 websites by genre\nbookings.py, tiles.py, site_check.py", ALY))

    b.append(package(470, 556, 780, 92, "shared/  (the contract, mirrored in both languages)", fill="#f3f3f3", tab_w=430))
    b.append(ltext(492, 620, "CONTRACT.md      schema.py      schema.ts          every message between the two processes, and nothing else", 11.5))

    # dependencies
    dep = lambda pts: line(pts, marker_end="open", dash="6 4", sw=1.2)
    b.append(dep([(398, 376), (440, 376), (440, 148), (492, 148)]))
    b.append(label_on(440, 268, "«use»\nWebSocket", 10.5))
    b.append(dep([(672, 200), (672, 214)]))
    b.append(dep([(672, 310), (672, 324)]))
    b.append(dep([(492, 160), (478, 160), (478, 468), (492, 468)]))
    b.append(dep([(852, 148), (876, 148)]))
    b.append(dep([(852, 262), (876, 262)]))
    b.append(dep([(1052, 200), (1052, 214)]))
    b.append(dep([(852, 180), (864, 180), (864, 468), (876, 468)]))
    b.append(dep([(864, 368), (876, 368)]))
    b.append(dep([(225, 510), (225, 556)]))
    b.append(dep([(860, 510), (860, 556)]))
    b.append(label_on(300, 540, "«use»", 10.5))
    b.append(label_on(930, 540, "«use»", 10.5))

    # legend: who owns what
    b.append(rect(30, 680, 1220, 110, "#fcfcfc", LINE))
    b.append(ltext(46, 704, "Colour shows the owner of the package: the member who designed it, wrote the greater part of it, and reviews every change to it (see Division of Work).", 11.5))
    for i, (c, who) in enumerate([(RAHAM, "M. Raham Wasim  —  orchestrator, planners, estimator"),
                                  (NAHAIL, "Nahail Irfan  —  perception and the readers"),
                                  (ALY, "Aly Mujtaba  —  interface, Electron host, vault, catalogue, installer")]):
        x = 46 + i * 400
        b.append(rect(x, 728, 26, 26, c, LINE))
        b.append(ltext(x + 36, 746, who, 11.2))
    b.append(ltext(46, 778, "Arrows are «use» dependencies. The two processes depend on shared/ and on nothing else of each other's: no frontend module imports a backend module, or the reverse.", 11.2))
    return svg(W, H, b)


# -------------------------------------------------- communication diagram
@fig("f3d_collab")
def collab():
    b = []
    W, H = 1280, 680

    def obj(x, y, w, h, name, fill=WHITE):
        return rect(x, y, w, h, fill, LINE) + text(x + w / 2, y + h / 2, name, 12, weight="bold") + \
            line([(x + 14, y + h / 2 + 15), (x + w - 14, y + h / 2 + 15)], sw=0)

    O = {
        "person": (40, 320, 150, 76),
        "overlay": (268, 320, 180, 76),
        "loop": (556, 320, 190, 76),
        "perc": (556, 90, 190, 76),
        "est": (860, 90, 190, 76),
        "plan": (860, 320, 190, 76),
        "gate": (556, 560, 190, 76),
        "view": (1060, 560, 190, 76),
    }
    labels = {"person": "the person", "overlay": ":Overlay", "loop": ":TaskLoop", "perc": ":Perception",
              "est": ":Estimator", "plan": ":Planner", "gate": ":SafetyGate", "view": ":SiteView"}
    fills = {"person": "#eef4ff", "gate": RED, "view": YELLOW}
    for k, (x, y, w, h) in O.items():
        if k == "person":
            b.append(actor(x + w / 2, y - 6, "the person"))
            continue
        b.append(obj(x, y, w, h, labels[k], fills.get(k, WHITE)))

    def link(a, c, num, label, lo=0, both=False):
        xa, ya, wa, ha = O[a]
        xc, yc, wc, hc = O[c]
        pa = box_pt(xa, ya, wa, ha, xc + wc / 2, yc + hc / 2)
        pc_ = box_pt(xc, yc, wc, hc, xa + wa / 2, ya + ha / 2)
        out = [line([pa, pc_], sw=1.3)]
        mx, my = (pa[0] + pc_[0]) / 2, (pa[1] + pc_[1]) / 2
        # the numbered message arrow sits beside the link
        d = 12
        (ax, ay), (bx, by) = perp(pa, pc_, d)
        out.append(line([((ax + bx) / 2 - (bx - ax) * 0.1, (ay + by) / 2 - (by - ay) * 0.1),
                         ((ax + bx) / 2 + (bx - ax) * 0.1, (ay + by) / 2 + (by - ay) * 0.1)],
                        marker_end="filled", sw=1.3))
        out.append(label_on(mx, my + lo, f"{num}: {label}", 10.8))
        return "".join(out)

    b.append(link("person", "overlay", "1", "says the goal in plain words", lo=30))
    b.append(link("overlay", "loop", "2", "task.start"))
    b.append(link("loop", "perc", "3", "perceive()", lo=-6))
    b.append(link("perc", "est", "4", "page features", lo=-6))
    b.append(link("est", "plan", "5", "level, reason"))
    b.append(link("loop", "plan", "6", "next_move(elements)"))
    b.append(link("loop", "gate", "7", "carry_out(move)"))
    b.append(link("gate", "overlay", "8", "step / final screen"))
    b.append(link("overlay", "person", "9", "one question", lo=-16))
    b.append(link("gate", "view", "10", "click(14) resolved"))
    b.append(link("loop", "view", "11", "perceive again: verify"))

    b.append(note(40, 60, 420, 150, "Communication (collaboration) diagram of one\nstep. The same collaboration as Figure 3.7, drawn\nby who talks to whom rather than in time order.\nNumbers are the order of the messages.\n\nThe gate (7, 8, 10) is the only object that may\ntouch the page when a move would change a\nrecord, and it may do so only after message 9\nhas come back with the person's \"Do it\"."))
    b.append(note(1000, 240, 250, 74, "The planner never names an\nelement: message 6 returns a\nnumber, which the gate resolves\nto a live handle at message 10."))
    return svg(W, H, b)


# ----------------------------------- sequence: an unfamiliar website, by AI
def lifelines2(names, xs, top, bottom, actor_at=()):
    out = []
    for i, (n, x) in enumerate(zip(names, xs)):
        if i in actor_at:
            out.append(actor(x, top - 4, ""))
            out.append(text(x, top + 76, n, 12, weight="bold"))
            y0 = top + 88
        else:
            w = max(130, max(len(l) for l in n.split("\n")) * 7.4 + 22)
            out.append(rect(x - w / 2, top, w, 46, WHITE, LINE))
            out.append(text(x, top + 23, n, 12, weight="bold"))
            y0 = top + 46
        out.append(line([(x, y0), (x, bottom)], dash="5 4", sw=1))
    return "".join(out)


def msg2(x1, x2, y, label, ret=False, size=11.2):
    out = [line([(x1, y), (x2, y)], marker_end="open" if ret else "filled",
                dash="6 4" if ret else None, sw=1.1)]
    out.append(label_on(min(x1, x2) + 14, y - 10, label, size, anchor="start"))
    return "".join(out)


def self2(x, y, label, h=24, size=11.2):
    ls = label.split("\n")
    w = max(len(l) for l in ls) * size * 0.54 + 8
    hh = len(ls) * size * 1.3 + 4
    return (line([(x + 6, y), (x + 42, y), (x + 42, y + h), (x + 8, y + h)], marker_end="filled", sw=1.1)
            + f'<rect x="{x + 46}" y="{y + h / 2 - hh / 2}" width="{w}" height="{hh}" fill="#fff"/>'
            + ltext(x + 50, y + h / 2 + 4 - (len(ls) - 1) * size * 0.65, label, size))


@fig("f3e_seq_ai")
def seq_ai():
    b, frames = [], []
    W = 1600
    names = ["Person", "Overlay", "Orchestrator", "Website settling\n(site_check)", "Perception\nand readers",
             "Language model\nplanner", "The website"]
    xs = [60, 200, 400, 620, 840, 1030, 1480]
    y = 150
    b.append(msg2(xs[0], xs[1], y, "\"Compare Samsung phones under Rs 50,000\"; website box: price.oye.pk")); y += 34
    b.append(msg2(xs[1], xs[2], y, "task.start {goal, site}")); y += 30
    b.append(self2(xs[2], y, "read the goal once: kind = compare;\nordering, paying and the cart forbidden", h=30)); y += 58
    b.append(msg2(xs[2], xs[3], y, "settle(\"price.oye.pk\")")); y += 30
    b.append(self2(xs[3], y, "no such website; try the endings\nin the order they are used here", h=30)); y += 56
    b.append(msg2(xs[3], xs[2], y, "no such site; nearest real one: priceoye.pk (0.7 s)", ret=True)); y += 30
    o0 = y
    y += 44
    b.append(msg2(xs[2], xs[1], y, "step.presented: \"Did you mean priceoye.pk?\"")); y += 32
    b.append(msg2(xs[0], xs[1], y, "\"yes\"")); y += 24
    frames.append(frame(40, o0, 1510, y - o0, "opt", "[the website had to be guessed]"))
    y += 34
    b.append(msg2(xs[2], xs[6], y, "GET /robots.txt")); y += 30
    b.append(msg2(xs[6], xs[2], y, "rules (RFC 9309): this path is allowed", ret=True)); y += 34
    b.append(msg2(xs[2], xs[6], y, "open the website")); y += 34
    lt = y
    y += 44
    b.append(msg2(xs[2], xs[4], y, "perceive()")); y += 30
    b.append(msg2(xs[4], xs[6], y, "accessibility tree, document, layout, over CDP")); y += 30
    b.append(self2(xs[4], y, "join by node; number what a person\ncould use; find what covers the page", h=30)); y += 56
    b.append(msg2(xs[4], xs[2], y, "numbered elements; the pop-up on arrival", ret=True)); y += 34
    a0 = y
    y += 46
    b.append(self2(xs[4], y, "the readers answer it: the search\nform's own address, then the table", h=30)); y += 54
    b.append(msg2(xs[4], xs[2], y, "\"Galaxy A06, Rs 22,499\", read word for word  —  0 model calls", ret=True)); y += 24
    div = y
    y += 44
    b.append(msg2(xs[2], xs[5], y, "next_move(elements, goal, what happened so far)")); y += 30
    b.append(self2(xs[5], y, "the prompt carries numbers and page text;\nno credential, no card, nothing the person typed", h=30)); y += 56
    b.append(msg2(xs[5], xs[2], y, "Move: fill(7, \"Samsung phones\"), expect: results", ret=True)); y += 24
    frames.append(frame(40, a0, 1510, y - a0, "alt", "[a reader can answer from the page]"))
    frames.append(operand(40, div, 1510, "[it cannot: ask the model, one move only]"))
    y += 40
    b.append(msg2(xs[2], xs[6], y, "the move, resolved to a live handle")); y += 30
    b.append(msg2(xs[2], xs[4], y, "perceive again")); y += 30
    b.append(self2(xs[2], y, "did the page change as the Move expected?\nif not: one different retry, then stop and say so", h=30)); y += 54
    frames.append(frame(24, lt, 1545, y - lt, "loop", "[until the answer is found, or the task stops]"))
    y += 36
    b.append(msg2(xs[2], xs[1], y, "task.completed {sentence, the evidence it was read from}")); y += 32
    b.append(msg2(xs[1], xs[0], y, "\"The cheapest Samsung under Rs 50,000 is the Galaxy A06 at Rs 22,499.\"")); y += 30
    H = int(y + 16)
    return svg(W, H, [lifelines2(names, xs, 20, H - 10, actor_at=(0,))] + frames + b)


# ------------------------------- sequence: taught once, then run with no AI
@fig("f3f_seq_teach")
def seq_teach():
    b, frames = [], []
    W = 1760
    names = ["Helper", "Teach bar\n(overlay)", "Teach recorder", "The website", "Routine store\n(JSON)",
             "Orchestrator", "Person"]
    xs = [60, 230, 450, 660, 860, 1040, 1640]
    y = 150
    t0 = y - 26
    b.append(msg2(xs[0], xs[1], y, "\"Show me once\", with the website open")); y += 30
    b.append(msg2(xs[1], xs[2], y, "teach.start {site}")); y += 30
    b.append(self2(xs[2], y, "the site view moves below the bar,\nstill 1280x800, and is shown, not covered", h=30)); y += 58
    r0 = y
    y += 44
    b.append(msg2(xs[0], xs[3], y, "clicks and types on the real website")); y += 30
    b.append(msg2(xs[3], xs[2], y, "the event, with the element under the pointer", ret=True)); y += 30
    b.append(self2(xs[2], y, "describe the element the way it will be\nfound again: its role, its words, its place\n— never a brittle selector", h=42)); y += 70
    b.append(msg2(xs[2], xs[1], y, "step added: \"press Check bill\"")); y += 24
    frames.append(frame(40, r0, 1660, y - r0, "loop", "[for every action the helper takes]"))
    y += 36
    b.append(msg2(xs[0], xs[1], y, "\"That's it\"")); y += 30
    b.append(msg2(xs[2], xs[4], y, "save the routine: the steps, and nothing typed into a secret box")); y += 30
    b.append(msg2(xs[1], xs[0], y, "a tile under \"Your tasks\"", ret=True)); y += 26
    frames.append(frame(24, t0, 1700, y - t0, "ref", "[Teach a task, once, with a helper present]"))

    y += 50
    p0 = y - 26
    b.append(msg2(xs[6], xs[5], y, "presses the tile")); y += 30
    b.append(msg2(xs[5], xs[4], y, "load the routine for this website")); y += 30
    b.append(msg2(xs[4], xs[5], y, "the steps, in order", ret=True)); y += 34
    l0 = y
    y += 44
    b.append(self2(xs[5], y, "find the element on the page as it is now,\nby the description, not by position", h=30)); y += 56
    b.append(msg2(xs[5], xs[3], y, "do the step")); y += 30
    b.append(self2(xs[5], y, "verify it took effect; a step that changes\na record still goes to the final screen", h=30)); y += 54
    frames.append(frame(24, l0, 1700, y - l0, "loop", "[every step: no model call at any point]"))
    y += 36
    b.append(msg2(xs[5], xs[6], y, "the result; \"I did this the way you were shown.\"")); y += 26
    frames.append(frame(10, p0, 1730, y - p0, "ref", "[Run the taught task, any time, with no language model]"))
    y += 30
    H = int(y + 16)
    return svg(W, H, [lifelines2(names, xs, 20, H - 10, actor_at=(0, 6))] + frames + b)


# --------------------------------------------------- the two views, layered
@fig("f3g_views")
def views():
    b = []
    W, H = 1270, 700

    def win(x, y, w, h, title):
        out = [rect(x, y, w, h + 30, "#f7f7f7", LINE, sw=1.4),
               rect(x, y, w, 30, "#e8e8e8", LINE, sw=1.4),
               text(x + w / 2, y + 15, title, 12, weight="bold")]
        return "".join(out)

    # 1: normal
    b.append(text(210, 40, "Normal: the overlay covers the site view", 13, weight="bold"))
    b.append(win(40, 60, 340, 300, "SIMBA window  (fitted to the screen)"))
    b.append(rect(52, 102, 420, 280, YELLOW, YELLOW_S, sw=1.3, dash="7 4"))
    b.append(text(260, 118, "site view  —  1280x800, setVisible(true)", 10.8))
    b.append(rect(52, 102, 316, 246, "#eef4ff", BLUE_S, sw=1.4))
    b.append(text(210, 230, "overlay view\nadded to the window after the site view,\nso it is composited on top of every part\nof the site view the window shows", 11))
    b.append(line([(472, 300), (472, 382), (380, 382)], sw=1.1, dash="4 3"))
    b.append(label_on(430, 404, "the rest of the site view lies past the\nwindow's edge. It is never positioned\noutside the parent: 0x0 bounds, or an\norigin past the edge, collapses the\nviewport to 0x0 and every click fails.", 10.6, anchor="middle"))

    # 2: help-me
    b.append(text(700, 40, "Help-me step: placed and zoomed, inside the window", 13, weight="bold"))
    b.append(win(560, 60, 340, 300, "SIMBA window"))
    b.append(rect(572, 102, 316, 246, "#eef4ff", BLUE_S, sw=1.4))
    b.append(rect(600, 150, 260, 150, WHITE, RED_S, sw=1.5))
    b.append(text(730, 176, "the real card boxes, zoomed", 10.8, weight="bold"))
    b.append(text(730, 228, "only this part of the real page,\nscrollable, over the overlay.\nThe person types here; SIMBA\nlearns a count of characters,\nnever the text.", 10.6))
    b.append(text(730, 324, "the overlay's own frame and sentence", 10.6, fill="#444"))

    # 3: teach bar
    b.append(text(1090, 40, "Teach a task: the bar, and the site shown", 13, weight="bold"))
    b.append(win(950, 60, 290, 300, "SIMBA window"))
    b.append(rect(962, 102, 266, 54, "#eef4ff", BLUE_S, sw=1.4))
    b.append(text(1095, 129, "teach bar: \"Show me once\"", 10.8))
    b.append(rect(962, 162, 266, 186, YELLOW, YELLOW_S, sw=1.3))
    b.append(text(1095, 250, "the site view starts below the bar,\nstill 1280x800, and is visible:\nthe helper is working on the\nreal website", 10.6))

    # the measured table
    b.append(rect(40, 470, 1190, 196, "#fcfcfc", LINE))
    b.append(ltext(58, 498, "Why it is covered and not hidden (measured in the spike; Table 3.3 and Section 4.1, TC-1):", 12, weight="bold"))
    rows = [("Covered by the overlay, setVisible(true)", "1280x800", "20 of 20", "works", GREEN),
            ("Hidden with setVisible(false)", "1280x800", "2 of 5", "works", YELLOW),
            ("Positioned outside the parent window", "collapses to 0x0", "0 of 5", "every click times out", RED)]
    b.append(rect(58, 516, 560, 28, "#eeeeee", LINE))
    b.append(rect(618, 516, 180, 28, "#eeeeee", LINE))
    b.append(rect(798, 516, 180, 28, "#eeeeee", LINE))
    b.append(rect(978, 516, 234, 28, "#eeeeee", LINE))
    for t, x, w in (("Approach", 58, 560), ("Viewport", 618, 180), ("Screenshots", 798, 180), ("Click", 978, 234)):
        b.append(text(x + w / 2, 530, t, 11.5, weight="bold"))
    for i, (a, v, s, c, fill) in enumerate(rows):
        yy = 544 + i * 30
        for t, x, w, f in ((a, 58, 560, WHITE), (v, 618, 180, WHITE), (s, 798, 180, fill), (c, 978, 234, WHITE)):
            b.append(rect(x, yy, w, 30, f, LINE))
            b.append(text(x + w / 2, yy + 15, t, 11.2))
    b.append(ltext(58, 652, "Chromium keeps compositing a covered view, so a screenshot always has a frame to return; it stops repainting reliably once a view is marked invisible.", 11.2))
    return svg(W, H, b)


def main():
    import sys
    only = sys.argv[1:]
    for name, f in FIGS.items():
        if only and name not in only:
            continue
        (OUT / f"{name}.svg").write_text(f(), encoding="utf8")
        print("wrote", name)


if __name__ == "__main__":
    main()

"""The report's diagrams. Run: python figs.py  (writes fig/*.svg)."""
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


# ---------------------------------------------------------------- use cases
@fig("f21_use_cases")
def use_cases():
    b = []
    W, H = 1150, 1180
    row = lambda i: 82 + 56 * i
    AX, BX, EW, EH = 420, 765, 250, 44
    b.append(rect(255, 28, 680, 1122, "#ffffff", LINE, sw=1.4))
    b.append(ltext(268, 50, "SIMBA desktop application", 14, weight="bold"))
    colA = [
        ("UC-1", "Complete first-time setup"),
        ("UC-2", "Start a task in plain words"),
        ("UC-3", "Pick a website from the catalogue"),
        ("UC-4", "Use any other website"),
        ("UC-5", "Answer a question"),
        ("UC-6", "Choose one of several matches"),
        ("UC-7", "Approve or refuse the final screen"),
        ("UC-10", "See the real page"),
        ("UC-11", "Change an earlier answer"),
        ("UC-12", "Stop or pause a task"),
        ("UC-13", "Change how much is shown"),
        ("UC-14", "Have a step read aloud"),
        ("UC-15", "Run a saved task from its tile"),
        ("UC-16", "View my bookings"),
        ("UC-21", "Get an answer read from the website"),
        ("UC-22", "Compare prices and name the cheapest"),
        ("UC-17", "Teach a task once"),
        ("UC-18", "Share a taught task"),
        ("UC-19", "Set up the AI provider"),
    ]
    pos = {}
    for i, (uid, name) in enumerate(colA):
        pos[uid] = (AX, row(i))
    pos["UC-20"] = (BX, 100)
    pos["UC-9"] = (BX, 205)
    pos["UC-23"] = (BX, 310)
    pos["UC-8"] = (BX, 478)
    pos["UC-24"] = (BX, 583)
    names = dict(colA)
    names.update({"UC-20": "Check every action and recover", "UC-9": "Enter a one-time code or CAPTCHA",
                  "UC-8": "Pay in the help-me step",
                  "UC-23": "Settle which website to use",
                  "UC-24": "Pay on a payment company's page"})

    # actors
    px, py = 110, (row(0) + row(15)) / 2
    hx, hy = 110, row(17)
    b.append(actor(px, py - 40, "Person"))
    b.append(actor(hx, hy - 40, "Helper"))
    wx, wy = 1065, 205
    lx, ly = 1065, 640
    b.append(actor(wx, wy - 40, "Website\n(live or replica)"))
    b.append(actor(lx, ly - 40, "AI model service\n(OpenRouter)"))

    def assoc(ax, ay, uid):
        cx, cy = pos[uid]
        ex = cx - EW / 2 if ax < cx else cx + EW / 2
        return line([(ax, ay), (ex, cy)], sw=1.1)

    for i in range(16):
        b.append(assoc(px + 22, py - 4, colA[i][0]))
    for i in range(16, 19):
        b.append(assoc(hx + 22, hy - 4, colA[i][0]))
    for uid in ("UC-20", "UC-9", "UC-8", "UC-23", "UC-24"):
        b.append(assoc(wx - 22, wy - 4, uid))
    for uid in ("UC-20",):
        b.append(assoc(lx - 22, ly - 4, uid))

    # include / extend
    def dep(src, dst, label, lx_off=0, ly_off=-10):
        sx, sy = pos[src]
        dx, dy = pos[dst]
        a = ellipse_edge(sx, sy, EW, EH, dx, dy)
        c = ellipse_edge(dx, dy, EW, EH, sx, sy)
        mx, my = (a[0] + c[0]) / 2 + lx_off, (a[1] + c[1]) / 2 + ly_off
        return line([a, c], marker_end="open", dash="6 4") + label_on(mx, my, label, 11, style="italic")

    b.append(dep("UC-2", "UC-20", "«include»", 0, -12))
    b.append(dep("UC-9", "UC-2", "«extend»", 0, 14))
    b.append(dep("UC-8", "UC-7", "«extend»", 0, -14))
    b.append(dep("UC-23", "UC-2", "«extend»", 0, 14))
    b.append(dep("UC-24", "UC-8", "«extend»", 42, 0))

    for uid, (cx, cy) in pos.items():
        b.append(ellipse(cx, cy, EW, EH, f"{uid}: {names[uid]}" if len(names[uid]) < 24 else f"{uid}\n{names[uid]}",
                         fill="#ffffff", size=12))
    return svg(W, H, b)


def comp(x, y, w, h, name, sub, fill=WHITE):
    return component(x, y, w, h, name, fill=fill, sub=sub, size=12.5)


# ------------------------------------------------------- component diagram
@fig("f31_components")
def components():
    b = []
    W, H = 1270, 850
    b.append(package(20, 20, 430, 610, "Electron desktop application (TypeScript, React)", fill="#fbfbfb", tab_w=380))
    b.append(package(560, 20, 660, 610, "SIMBA engine (Python 3.12, FastAPI)", fill="#fbfbfb", tab_w=290))
    lx, lw = 50, 375
    b.append(comp(lx, 62, lw, 80, "Main process", "main.ts: window, view placement,\nCDP port 9222, help-me zoom"))
    b.append(comp(lx, 168, lw, 80, "Overlay view", "React + Zustand: home, task frame, final\nscreen, help-me step, teach bar, settings"))
    b.append(comp(lx, 274, lw, 70, "Connection", "connection.ts, schema.ts: typed messages"))
    b.append(comp(lx, 370, lw, 70, "Telemetry", "telemetry.ts: hesitation, pointer path"))
    b.append(comp(lx, 466, lw, 80, "Site view", "WebContentsView, 1280x800,\ncovered by the overlay, never hidden", fill=YELLOW))
    c1, c2, cw = 580, 905, 300
    b.append(comp(c1, 62, cw, 74, "WebSocket endpoint", "app.py, router.py, details.py"))
    b.append(comp(c1, 160, cw, 80, "Orchestrator", "loop.py: perceive, decide, act,\nverify, retry once, then stop"))
    b.append(comp(c1, 264, cw, 80, "Planners", "written plans, AI planner,\ntrace and routine replay"))
    b.append(comp(c1, 368, cw, 80, "Safety gate", "carry_out: final screen, help-me\nstep, never more than one", fill=RED))
    b.append(comp(c1, 472, cw, 74, "Teach and recipes", "teach.py, routines.py, recipes.py"))
    b.append(comp(c2, 62, cw, 80, "Perception", "serializer, overlays,\ninteractivity, content"))
    b.append(comp(c2, 160, cw, 80, "Estimator", "page_features, page_model\n(ridge regression), rules"))
    b.append(comp(c2, 264, cw, 80, "LLM providers", "llm.py: Anthropic, OpenAI-\ncompatible, fallback chain"))
    b.append(comp(c2, 368, cw, 80, "Vault and profile", "vault.py, profile.py:\nWindows DPAPI encryption"))
    b.append(comp(c2, 472, cw, 74, "Catalogue and bookings", "catalogue.py, bookings.py, tiles.py"))

    # overlay internals
    b.append(line([(237, 248), (237, 274)], marker_end="open", dash="6 4"))
    b.append(line([(237, 370), (237, 344)], marker_end="open", dash="6 4"))
    b.append(line([(50, 208), (34, 208), (34, 506), (50, 506)], marker_end="open", dash="6 4"))
    b.append(f'<text x="30" y="360" font-size="11" font-style="italic" transform="rotate(-90 30 360)" text-anchor="middle">«covers»</text>')
    b.append(line([(237, 142), (237, 168)], marker_end="open", dash="6 4"))
    # websocket ball and socket
    b.append(line([(580, 99), (538, 99)], sw=1.2))
    b.append(f'<circle cx="530" cy="99" r="8" fill="#fff" stroke="{LINE}" stroke-width="1.3"/>')
    b.append(line([(425, 309), (494, 309), (494, 99), (514, 99)], sw=1.2))
    b.append(f'<path d="M524,87 A12,12 0 0 0 524,111" fill="none" stroke="{LINE}" stroke-width="1.3"/>')
    b.append(label_on(530, 74, "WebSocket\n(CONTRACT.md)", 10.5))
    # CDP
    b.append(line([(425, 506), (525, 506), (525, 200), (580, 200)], marker_start="open", dash="6 4"))
    b.append(label_on(476, 526, "Playwright over\nCDP, port 9222", 10.5))
    # engine internals
    for y0, y1 in ((136, 160), (240, 264), (344, 368)):
        b.append(line([(730, y0), (730, y1)], marker_end="open", dash="6 4"))
    b.append(line([(580, 509), (566, 509), (566, 304), (580, 304)], marker_end="open", dash="6 4"))
    b.append(line([(880, 180), (892, 180), (892, 102), (905, 102)], marker_end="open", dash="6 4"))
    b.append(line([(880, 214), (905, 214)], marker_end="open", dash="6 4"))
    b.append(line([(880, 304), (905, 304)], marker_end="open", dash="6 4"))
    b.append(line([(880, 408), (905, 408)], marker_end="open", dash="6 4"))
    # data stores
    b.append(cylinder(590, 655, 135, 66, "traces.db\n(SQLite)"))
    b.append(cylinder(740, 655, 135, 66, "routines,\nrecipes (JSON)"))
    b.append(cylinder(910, 655, 135, 66, "catalogue,\nbookings (JSON)"))
    b.append(cylinder(1060, 655, 135, 66, "profile, vault\n(encrypted)", fill=RED))
    b.append(line([(657, 546), (657, 655)], marker_end="open", dash="6 4"))
    b.append(line([(807, 546), (807, 655)], marker_end="open", dash="6 4"))
    b.append(line([(977, 546), (977, 655)], marker_end="open", dash="6 4"))
    b.append(line([(1205, 408), (1213, 408), (1213, 625), (1127, 625), (1127, 655)], marker_end="open", dash="6 4"))
    # externals
    ext = lambda x, y, w, h, s: rect(x, y, w, h, GREY, LINE) + text(x + w / 2, y + 13, "«external system»", 10.5, style="italic") + text(x + w / 2, y + h / 2 + 8, s, 12)
    b.append(ext(40, 755, 180, 72, "Target website\n(live, over HTTPS)"))
    b.append(ext(245, 755, 200, 72, "Local replicas and test\npayment gateway (Flask)"))
    b.append(ext(900, 765, 270, 64, "AI model providers\n(OpenRouter, Gemini, Groq)"))
    b.append(line([(130, 546), (130, 755)], marker_end="open"))
    b.append(line([(345, 546), (345, 755)], marker_end="open"))
    b.append(label_on(130, 700, "loads", 11, style="italic"))
    b.append(label_on(345, 700, "loads", 11, style="italic"))
    b.append(line([(1205, 304), (1240, 304), (1240, 797), (1170, 797)], marker_end="open"))
    b.append(label_on(1105, 744, "HTTPS: element numbers, no secrets", 10.5))
    return svg(W, H, b)


# ----------------------------------------------------------- class diagram
@fig("f32_classes")
def classes():
    b = []
    W, H = 1280, 830
    s, h_loop = uml_class(20, 30, 300, "loop", ["(functions over one task run)"],
                          ["+run_task(page, planner, task, conn)", "+perceive(page): elements, Snapshot",
                           "+carry_out(run, planner, task)", "+attempt_move(...): str | None",
                           "+act(page, elements, id, operation)", "+verify(page, before, expect)",
                           "+would_change(move, planner): bool"], stereo="«module»")
    b.append(s)
    s, _ = uml_class(470, 30, 320, "Planner", ["+calls_made: int"],
                     ["+next_move(elements, history, setback): Move"], stereo="«interface»")
    b.append(s)
    s, _ = uml_class(920, 30, 320, "Connection", ["-websocket: WebSocket", "-task_id: str"],
                     ["+send(type, payload)", "+receive(...): dict", "+poll(seconds): list[dict]"])
    b.append(s)
    impl = [("HardcodedPlanner", 340), ("TripPlanner", 488), ("LLMPlanner", 636), ("TracePlanner", 784), ("RoutinePlanner", 932)]
    for name, x in impl:
        s, _ = uml_class(x, 186, 136, name, [], ["+next_move(...)"], size=11.5)
        b.append(s.replace('font-size="13" font-weight="bold"', 'font-size="12" font-weight="bold"'))
    # realisation bus
    for _, x in impl:
        b.append(line([(x + 68, 186), (x + 68, 170)], dash="6 4"))
    b.append(line([(408, 170), (1000, 170)], dash="6 4"))
    b.append(line([(630, 170), (630, 122)], marker_end="hollow", dash="6 4"))
    s, _ = uml_class(690, 300, 175, "OpenGoalPlanner", ["-site notes, page text"], ["+next_move(...)"], size=11.5)
    b.append(s)
    b.append(line([(750, 300), (750, 264)], marker_end="hollow"))
    # loop uses
    b.append(line([(320, 75), (470, 75)], marker_end="open"))
    b.append(label_on(395, 63, "asks for moves", 10.5, style="italic"))
    b.append(line([(170, 30), (170, 14), (1080, 14), (1080, 30)], marker_end="open"))
    b.append(label_on(625, 14, "sends steps, reads answers", 10.5, style="italic"))
    s, _ = uml_class(20, 270, 300, "Element", ["+id: int", "+role: str", "+label: str", "+value: str", "+rect: Rect",
                                               "+overlay: bool", "+occluded: bool", "+inferred: bool"], None)
    b.append(s)
    b.append(line([(170, 218), (170, 270)], marker_end="open", dash="6 4"))
    b.append(label_on(170, 244, "«creates»", 10.5, style="italic"))
    s, _ = uml_class(20, 490, 300, "Snapshot", ["+url: str", "+title: str", "+labels: tuple[str]", "+values: tuple[str]",
                                                "+content: Content"], None)
    b.append(s)
    b.append(line([(170, 490), (170, 434)], marker_end="open", dash="6 4"))
    b.append(label_on(170, 462, "labels and values of", 10.5, style="italic"))
    # Move, Operation, Expectation
    s, mh = uml_class(930, 300, 310, "Move", ["+instruction: str", "+detail: str", "+operations: list[Operation]",
                                              "+expect: Expectation", "+fields: list[StepField]", "+actions: list[StepAction]",
                                              "+question: bool", "+safe: bool", "+changes: bool"], None)
    b.append(s)
    b.append(line([(1000, 264), (1000, 300)], marker_end="open", dash="6 4"))
    b.append(label_on(1000, 282, "«creates»", 10.5, style="italic"))
    mb = 300 + mh
    s, _ = uml_class(930, mb + 50, 310, "Operation", ["+kind: fill | click | select | press", "+target: Target",
                                                      "+element_id: int | None", "+value: str | None"], None)
    b.append(s)
    b.append(line([(1000, mb), (1000, mb + 50)], marker_start="diamond"))
    b.append(text(1018, mb + 40, "1..*", 11))
    s, eh = uml_class(930, mb + 50 + 110 + 30, 310, "Expectation", ["+url_contains: str | None", "+label_gone: str | None",
                                                                     "+label_present: str | None", "+list_opens: bool",
                                                                     "+content_says: str | None"], None)
    b.append(s)
    ey = mb + 190 + eh / 2
    b.append(line([(1240, 400), (1262, 400), (1262, ey), (1240, ey)], marker_start="diamond"))
    b.append(text(1250, ey - 10, "1", 11))
    # providers
    s, _ = uml_class(470, 470, 330, "Provider", [], ["+decide(system, user, ...): Action"], stereo="«interface»")
    b.append(s)
    b.append(line([(655, 264), (655, 470)], marker_end="open"))
    b.append(label_on(655, 430, "uses", 10.5, style="italic"))
    pv = [("AnthropicProvider", 340, 170), ("OpenAICompatibleProvider", 525, 210), ("FallbackProvider", 750, 160)]
    for name, x, w in pv:
        s, _ = uml_class(x, 640, w, name, ["-model: str"], ["+decide(...)"], size=11.5)
        b.append(s)
        b.append(line([(x + w / 2, 640), (x + w / 2, 610)], dash="6 4"))
    b.append(line([(425, 610), (830, 610)], dash="6 4"))
    b.append(line([(635, 610), (635, 562)], marker_end="hollow", dash="6 4"))
    b.append(line([(880, 640), (880, 516), (800, 516)], marker_start="odiamond"))
    b.append(text(816, 506, "1..*", 11))
    b.append(note(20, 640, 290, 92, "The model never returns a selector:\nit names an Element by its id, and\nloop.act resolves the id to a live\nhandle on the page."))
    return svg(W, H, b)


# --------------------------------------------------------------- data model
def entity(x, y, w, name, rows, fill=WHITE):
    """Crow's-foot entity: rows are (key, name, type)."""
    lh = 18
    h = 26 + len(rows) * lh + 8
    out = [rect(x, y, w, h, fill, LINE), rect(x, y, w, 26, BLUE, LINE), text(x + w / 2, y + 13, name, 12.5, weight="bold")]
    for i, (k, n, t) in enumerate(rows):
        yy = y + 26 + 17 + i * lh
        out.append(ltext(x + 6, yy, k, 10.5, weight="bold"))
        out.append(ltext(x + 34, yy, n, 11.5, weight="bold" if k == "PK" else "normal"))
        out.append(f'<text x="{x + w - 7}" y="{yy}" font-size="10.5" fill="#555" text-anchor="end">{t}</text>')
    return "".join(out), h


def crow(x, y, direction, many=True, optional=False):
    """Crow's-foot end at (x, y); direction is the way the line leaves the entity: 'r','l','u','d'."""
    dx, dy = {"r": (1, 0), "l": (-1, 0), "u": (0, -1), "d": (0, 1)}[direction]
    px, py = -dy, dx
    out = []
    if many:
        for s in (-1, 0, 1):
            out.append(line([(x + dx * 14, y + dy * 14), (x + px * 7 * s, y + py * 7 * s)], sw=1.1))
    else:
        out.append(line([(x + dx * 8 + px * 7, y + dy * 8 + py * 7), (x + dx * 8 - px * 7, y + dy * 8 - py * 7)], sw=1.1))
    bar = 20
    if optional:
        out.append(f'<circle cx="{x + dx * bar}" cy="{y + dy * bar}" r="4.5" fill="#fff" stroke="{LINE}" stroke-width="1.1"/>')
    else:
        out.append(line([(x + dx * bar + px * 7, y + dy * bar + py * 7), (x + dx * bar - px * 7, y + dy * bar - py * 7)], sw=1.1))
    return "".join(out)


@fig("f33_data_model")
def data_model():
    b = []
    W, H = 1260, 700
    ents = {}

    def put(key, x, y, w, name, rows, fill=WHITE):
        s, h = entity(x, y, w, name, rows, fill)
        ents[key] = (x, y, w, h)
        b.append(s)

    put("site", 440, 30, 260, "SITE  (catalogue.json)", [("PK", "id", "str"), ("", "name", "str"), ("", "address", "url"),
        ("", "genre", "str"), ("", "tested", "bool"), ("", "look_up_only", "bool"), ("", "notes", "str")])
    put("task", 870, 40, 240, "SITE_TASK", [("PK", "id", "str"), ("FK", "site_id", "str"), ("", "label", "str"), ("", "flow", "str")])
    put("trace", 20, 30, 250, "TRACE  (traces.db)", [("PK", "goal", "str"), ("PK", "site", "str"), ("", "created_at", "datetime"), ("", "steps", "JSON")])
    put("tstep", 20, 250, 250, "TRACE_STEP", [("FK", "trace (goal, site)", ""), ("", "kind", "fill|click|select"), ("", "role", "str"),
        ("", "label", "str"), ("", "value", "str?")])
    put("routine", 440, 330, 260, "ROUTINE  (routines/*.json)", [("PK", "id", "str"), ("", "label", "str"), ("FK", "start", "url"),
        ("", "answer_name", "str"), ("", "answer_reads", "str")])
    put("rstep", 440, 520, 260, "ROUTINE_STEP", [("FK", "routine_id", "str"), ("", "order", "int"), ("", "kind", "str"), ("", "role, label", "str"),
        ("", "secret", "bool"), ("", "changes", "bool")])
    put("booking", 870, 250, 240, "BOOKING  (bookings.json)", [("PK", "id", "str"), ("", "title", "str"), ("FK", "site", "str"),
        ("", "when", "date"), ("", "number", "str?"), ("", "amount", "str?")])
    put("cred", 870, 470, 240, "CREDENTIAL  (vault)", [("FK", "site", "str"), ("", "username", "encrypted"), ("", "password", "encrypted")], fill="#fdf1f0")
    put("profile", 20, 480, 250, "PROFILE  (profile.json)", [("PK", "kind", "name|phone|email|..."), ("", "label", "str"), ("", "value", "encrypted")], fill="#fdf1f0")

    def mid(k, side):
        x, y, w, h = ents[k]
        return {"l": (x, y + h / 2), "r": (x + w, y + h / 2), "t": (x + w / 2, y), "b": (x + w / 2, y + h)}[side]

    def rel(a, sa, bk, sb, label, a_many=False, b_many=True, b_opt=True):
        p, q = mid(a, sa), mid(bk, sb)
        d = {"l": "l", "r": "r", "t": "u", "b": "d"}
        pts = [p, q]
        if p[0] != q[0] and p[1] != q[1]:
            if sa in "lr":
                mx = (p[0] + q[0]) / 2
                pts = [p, (mx, p[1]), (mx, q[1]), q]
            else:
                my = (p[1] + q[1]) / 2
                pts = [p, (p[0], my), (q[0], my), q]
        b.append(line(pts, sw=1.1))
        b.append(crow(p[0], p[1], d[sa], many=a_many))
        b.append(crow(q[0], q[1], d[sb], many=b_many, optional=b_opt))
        lx = (pts[1][0] + pts[-2][0]) / 2 if len(pts) == 4 else (p[0] + q[0]) / 2
        ly = (pts[1][1] + pts[-2][1]) / 2 if len(pts) == 4 else (p[1] + q[1]) / 2
        b.append(label_on(lx, ly - 2, label, 10.5, style="italic"))

    rel("site", "r", "task", "l", "offers")
    rel("trace", "b", "tstep", "t", "holds", b_opt=False)
    rel("site", "l", "trace", "r", "remembered on")
    rel("site", "b", "routine", "t", "starts at")
    rel("routine", "b", "rstep", "t", "made of", b_opt=False)
    rel("site", "r", "booking", "l", "booked on") if False else None
    # SITE -> BOOKING and SITE -> CREDENTIAL routed down the right of SITE
    x, y, w, h = ents["site"]
    bx, by, bw, bh = ents["booking"]
    cx, cy, cw, ch = ents["cred"]
    b.append(line([(x + w, y + h - 30), (790, y + h - 30), (790, by + bh / 2), (bx, by + bh / 2)], sw=1.1))
    b.append(crow(x + w, y + h - 30, "r", many=False))
    b.append(crow(bx, by + bh / 2, "l", many=True, optional=True))
    b.append(label_on(790, (y + h - 30 + by + bh / 2) / 2 + 30, "booked on", 10.5, style="italic"))
    b.append(line([(790, by + bh / 2), (790, cy + ch / 2), (cx, cy + ch / 2)], sw=1.1))
    b.append(crow(cx, cy + ch / 2, "l", many=True, optional=True))
    b.append(label_on(830, cy + ch / 2 - 12, "signs in to", 10.5, style="italic"))
    b.append(note(20, 590, 400, 84, "PROFILE and CREDENTIAL are encrypted with\nWindows DPAPI and never committed. No card\nnumber, expiry or security code is stored\nanywhere (the final-step rule)."))
    return svg(W, H, b)


# -------------------------------------------------------- sequence diagrams
def lifelines(names, xs, top, bottom, kinds=None):
    out = []
    for i, (n, x) in enumerate(zip(names, xs)):
        k = (kinds or {}).get(i, "box")
        if k == "actor":
            out.append(actor(x, top - 4, ""))
            out.append(text(x, top + 76, n, 12.5, weight="bold"))
            y0 = top + 88
        else:
            w = max(120, len(n.split("\n")[0]) * 8 + 24)
            out.append(rect(x - w / 2, top, w, 44, WHITE, LINE))
            out.append(text(x, top + 22, n, 12.5, weight="bold"))
            y0 = top + 44
        out.append(line([(x, y0), (x, bottom)], dash="5 4", sw=1))
    return "".join(out)


def msg(x1, x2, y, label, ret=False, size=11.5, above=True):
    out = [line([(x1, y), (x2, y)], marker_end="open" if ret else "filled", dash="6 4" if ret else None, sw=1.1)]
    out.append(label_on(min(x1, x2) + 16, y - 10, label, size, anchor="start"))
    return "".join(out)


def self_msg(x, y, label, h=24, size=11.5):
    lines_ = label.split("\n")
    w = max(len(l) for l in lines_) * size * 0.54 + 8
    hh = len(lines_) * size * 1.3 + 4
    return (line([(x + 6, y), (x + 40, y), (x + 40, y + h), (x + 8, y + h)], marker_end="filled", sw=1.1)
            + f'<rect x="{x + 44}" y="{y + h / 2 - hh / 2}" width="{w}" height="{hh}" fill="#fff"/>'
            + ltext(x + 48, y + h / 2 + 4 - (len(lines_) - 1) * size * 0.65, label, size))


def act_bar(x, y0, y1):
    return rect(x - 6, y0, 12, y1 - y0, "#f2f2f2", LINE, sw=1)


@fig("f34_seq_step")
def seq_step():
    b = []
    frames = []
    W = 1260
    names = ["Person", "Overlay\n(React)", "Orchestrator\n(loop.py)", "Perception", "Planner and\nLLM provider", "Site view\n(via CDP)"]
    xs = [70, 250, 470, 690, 900, 1130]
    y = 150
    b.append(msg(xs[0], xs[1], y, "types the goal, presses Start")); y += 36
    b.append(msg(xs[1], xs[2], y, "task.start {goal, site}")); y += 30
    b.append(self_msg(xs[2], y, "route the goal, read its details;\nask for anything missing", h=30)); y += 58
    b.append(msg(xs[2], xs[5], y, "open the start address")); y += 30
    lt = y
    y += 44
    b.append(msg(xs[2], xs[3], y, "perceive(page)")); y += 34
    b.append(msg(xs[3], xs[5], y, "AX tree, DOM, layout snapshot")); y += 34
    b.append(msg(xs[5], xs[3], y, "nodes, bounds, styles", ret=True)); y += 34
    b.append(msg(xs[3], xs[2], y, "numbered elements, content", ret=True)); y += 30
    b.append(self_msg(xs[2], y, "score the page's load (estimator);\nset the detail level", h=30)); y += 56
    b.append(msg(xs[2], xs[1], y, "load.updated {level, reason}")); y += 36
    b.append(msg(xs[2], xs[4], y, "next_move(elements, history, setback)")); y += 30
    b.append(self_msg(xs[4], y, "prompt: element numbers,\npersonal data redacted", h=30)); y += 58
    b.append(msg(xs[4], xs[2], y, "Move: click(14), expect, safe / changes", ret=True)); y += 26
    a0 = y
    y += 48
    b.append(msg(xs[2], xs[1], y, "step.presented {instruction, actions}")); y += 34
    b.append(msg(xs[1], xs[0], y, "one plain question or choice")); y += 34
    b.append(msg(xs[0], xs[1], y, "presses an answer")); y += 34
    b.append(msg(xs[1], xs[2], y, "step.response {action_id}")); y += 22
    div = y
    y += 40
    b.append(self_msg(xs[2], y, "nothing to ask: the move is safe\nand runs in the checklist", h=30)); y += 50
    frames.append(frame(40, a0, 1190, y - a0, "alt", "[a real choice, a detail to type, or a change]"))
    frames.append(operand(40, div, 1190, "[a safe move]"))
    y += 30
    b.append(self_msg(xs[2], y, "resolve 14 to a live element handle", h=22)); y += 50
    b.append(msg(xs[2], xs[5], y, "click / fill / select")); y += 34
    b.append(msg(xs[2], xs[3], y, "perceive again (after)")); y += 30
    b.append(self_msg(xs[2], y, "verify: did the page change\nthe way the Move expected?", h=30)); y += 50
    o0 = y
    y += 44
    b.append(self_msg(xs[2], y, "retry once with a different strategy", h=22)); y += 56
    b.append(msg(xs[2], xs[1], y, "help.requested: says why, offers \"Show me once\"")); y += 22
    frames.append(frame(40, o0, 1190, y - o0, "opt", "[not as expected, after the retry]"))
    y += 24
    frames.append(frame(20, lt, 1225, y - lt, "loop", "[until the goal is met, or the task stops]"))
    y += 36
    b.append(msg(xs[2], xs[1], y, "task.completed {answer, booking}")); y += 34
    b.append(msg(xs[1], xs[0], y, "the result in plain words")); y += 30
    H = int(y + 20)
    head = [lifelines(names, xs, 20, H - 10, {0: "actor"})]
    return svg(W, H, head + frames + b)


@fig("f35_seq_final_pay")
def seq_final():
    b = []
    frames = []
    W = 1220
    names = ["Person", "Overlay", "Safety gate\n(carry_out)", "Planner", "Site view\n(real page)"]
    xs = [70, 260, 520, 780, 1060]
    y = 150
    b.append(msg(xs[3], xs[2], y, "Move: press \"Place order\" (changes = true)")); y += 30
    b.append(self_msg(xs[2], y, "would_change? yes: read what,\nhow much and when from the page", h=30)); y += 58
    b.append(msg(xs[2], xs[1], y, "step.presented: final screen (no default, no timer)")); y += 34
    b.append(msg(xs[1], xs[0], y, "\"I'll press Place order for Rs 465.\"")); y += 24
    a0 = y
    y += 48
    b.append(msg(xs[0], xs[1], y, "Don't")); y += 34
    b.append(msg(xs[1], xs[2], y, "step.response {cancel}")); y += 34
    b.append(msg(xs[2], xs[1], y, "task.failed: \"Nothing was changed.\"", ret=True)); y += 22
    div = y
    y += 44
    b.append(msg(xs[0], xs[1], y, "Do it")); y += 34
    b.append(msg(xs[1], xs[2], y, "step.response {confirm}")); y += 34
    b.append(msg(xs[2], xs[4], y, "press Place order (once only)")); y += 30
    b.append(self_msg(xs[2], y, "does the page ask for a card?", h=22)); y += 44
    o0 = y
    y += 46
    b.append(msg(xs[2], xs[1], y, "help-me step: only the card boxes, zoomed")); y += 34
    b.append(msg(xs[1], xs[0], y, "\"Enter your card details here.\"")); y += 34
    b.append(msg(xs[0], xs[4], y, "types card number, expiry and code into the real page")); y += 34
    b.append(msg(xs[2], xs[4], y, "poll: how many characters are filled?")); y += 34
    b.append(msg(xs[4], xs[2], y, "counts only, never the text", ret=True)); y += 34
    b.append(msg(xs[2], xs[1], y, "pay screen: the amount as the page states it")); y += 34
    b.append(msg(xs[0], xs[1], y, "Pay now")); y += 34
    b.append(msg(xs[1], xs[2], y, "step.response {pay}")); y += 34
    b.append(msg(xs[2], xs[4], y, "press the page's own Pay button")); y += 22
    frames.append(frame(40, o0, 1160, y - o0, "opt", "[a card form is on the page]"))
    y += 40
    b.append(msg(xs[2], xs[4], y, "read the confirmation (order number)")); y += 34
    b.append(msg(xs[2], xs[1], y, "task.completed; booking kept on this computer")); y += 22
    frames.append(frame(25, a0, 1185, y - a0, "alt", "[the person presses \"Don't\"]"))
    frames.append(operand(25, div, 1185, "[the person presses \"Do it\"]"))
    y += 30
    H = int(y)
    head = [lifelines(names, xs, 20, H - 10, {0: "actor"})]
    return svg(W, H, head + frames + b)


# ----------------------------------------------------- deployment diagram
def node3d(x, y, w, h, title, fill="#ffffff", d=12):
    return (f'<path d="M{x},{y + d} L{x + d},{y} L{x + w + d},{y} L{x + w + d},{y + h - d} L{x + w},{y + h} L{x + w},{y + d} z" fill="#eeeeee" stroke="{LINE}" stroke-width="1.2"/>'
            + line([(x + w, y + d), (x + w + d, y)], sw=1.2)
            + rect(x, y + d, w, h - d, fill, LINE)
            + ltext(x + 10, y + d + 20, title, 12.5, weight="bold"))


@fig("f36_deployment")
def deployment():
    b = []
    W, H = 1240, 700
    b.append(node3d(20, 20, 820, 600, "«device»  Person's Windows 10/11 PC"))
    b.append(node3d(45, 75, 380, 420, "«execution environment»  Electron 32 (SIMBA.exe)"))
    b.append(node3d(460, 75, 350, 420, "«execution environment»  Python 3.12 runtime"))
    art = lambda x, y, w, h, s: rect(x, y, w, h, WHITE, LINE) + text(x + w / 2, y + h / 2, s, 12) + \
        f'<path d="M{x + w - 18},{y + 6} L{x + w - 10},{y + 6} L{x + w - 6},{y + 10} L{x + w - 6},{y + 20} L{x + w - 18},{y + 20} z" fill="#fff" stroke="{LINE}" stroke-width="0.9"/>'
    b.append(art(70, 130, 320, 60, "«artifact» main process\nwindow, views, CDP :9222"))
    b.append(art(70, 215, 320, 60, "«artifact» overlay renderer\n(React bundle, dist/)"))
    b.append(art(70, 300, 320, 60, "«artifact» site renderer\nWebContentsView 1280x800"))
    b.append(art(70, 395, 320, 70, "«artifact» Chromium compositor\n(covered view keeps painting)"))
    b.append(art(485, 130, 300, 60, "«artifact» uvicorn + FastAPI\nbackend.orchestrator.app"))
    b.append(art(485, 215, 300, 60, "«artifact» Playwright client\n(connect_over_cdp)"))
    b.append(art(485, 300, 300, 60, "«artifact» estimator.json\n(trained ridge weights)"))
    b.append(art(485, 395, 300, 70, "«artifact» data/ folder\ntraces.db, routines, profile (DPAPI)"))
    b.append(rect(45, 520, 765, 80, GREY, LINE))
    b.append(text(427, 560, "«installer» SIMBA-Setup-0.0.1.exe (NSIS, 199.7 MB): bundles Electron, the Python runtime\nwith its packages, and Playwright's Chromium; first-time setup asks for a name and an optional AI key", 12))
    # links
    b.append(line([(390, 245), (485, 160)], sw=1.3))
    b.append(label_on(437, 192, "WebSocket\n127.0.0.1:8000/ws", 10.5))
    b.append(line([(390, 330), (485, 245)], sw=1.3))
    b.append(label_on(437, 296, "CDP\n127.0.0.1:9222", 10.5))
    # external nodes
    b.append(node3d(910, 40, 290, 150, "«cloud»  AI model providers"))
    b.append(ltext(925, 100, "OpenRouter (default),\nGoogle Gemini, Groq\n(automatic fallback)", 12))
    b.append(node3d(910, 240, 290, 150, "«server»  Target websites"))
    b.append(ltext(925, 300, "Pakistan Railways, Readings,\nOLX, PakWheels, Zameen, Dawn,\nFCCU, DGIP passports, ...", 12))
    b.append(node3d(910, 440, 290, 160, "«test environment»  localhost"))
    b.append(ltext(925, 500, "Flask replicas :5000, :5100,\n:5200 and the test payment\ngateway (published test cards)", 12))
    b.append(line([(785, 160), (910, 160)], sw=1.3))
    b.append(label_on(872, 150, "HTTPS", 10.5))
    b.append(line([(330, 495), (330, 507), (884, 507), (884, 315), (910, 315)], sw=1.3))
    b.append(label_on(884, 420, "HTTPS", 10.5))
    b.append(line([(380, 495), (380, 514), (896, 514), (896, 525), (910, 525)], sw=1.3))
    b.append(label_on(640, 514, "the site view loads pages", 10.5, style="italic"))
    b.append(label_on(870, 560, "HTTP", 10.5))
    return svg(W, H, b)


# --------------------------------------------------------- activity diagram
@fig("f37_activity")
def activity():
    b = []
    W, H = 1240, 1370
    lanes = ["Person", "SIMBA overlay", "SIMBA engine", "Website"]
    lw = [250, 300, 440, 230]
    x = 10
    lx = []
    for name, w in zip(lanes, lw):
        b.append(rect(x, 10, w, H - 20, WHITE, LINE))
        b.append(rect(x, 10, w, 34, GREY, LINE))
        b.append(text(x + w / 2, 27, name, 13.5, weight="bold"))
        lx.append(x + w / 2)
        x += w
    P, O, E, Wb = lx
    ar = lambda pts: line(pts, marker_end="filled", sw=1.2)
    g = lambda x, y, s, anchor="start": label_on(x, y, s, 11, style="italic", anchor=anchor)
    # start and routing
    b.append(start_node(P, 72))
    b.append(ar([(P, 82), (P, 105)]))
    b.append(action(P, 125, 200, 40, "Type a goal, or pick\na website"))
    b.append(ar([(P + 100, 125), (O - 115, 125)]))
    b.append(action(O, 125, 230, 40, "Send task.start"))
    b.append(ar([(O + 115, 125), (E - 150, 125)]))
    b.append(action(E, 125, 300, 40, "Route the goal; read its details\n(place, date, item)"))
    b.append(ar([(E, 145), (E, 175), (O, 175), (O, 195)]))
    b.append(action(O, 215, 230, 40, "Ask what is missing, one\nquestion; read the plan back"))
    b.append(ar([(O - 115, 215), (P + 100, 215)]))
    b.append(action(P, 215, 200, 40, "Answer; agree with\n\"Yes, go ahead\""))
    b.append(ar([(P, 235), (P, 290), (E - 150, 290)]))
    b.append(action(E, 290, 300, 40, "Open the site in the covered view"))
    b.append(ar([(E + 150, 290), (Wb - 85, 290)]))
    b.append(action(Wb, 290, 170, 40, "Page loads"))
    b.append(ar([(Wb, 310), (Wb, 325), (E, 325), (E, 342)]))
    b.append(diamond(E, 355, 26, 26))
    # perceive and decide
    b.append(ar([(E, 368), (E, 400)]))
    b.append(action(E, 420, 300, 40, "Perceive: numbered elements;\nscore the page's load"))
    b.append(line([(E - 150, 420), (O + 115, 420)], marker_end="open", dash="6 4"))
    b.append(label_on((E - 150 + O + 115) / 2, 408, "load.updated", 10.5, style="italic"))
    b.append(action(O, 420, 230, 40, "Fold or unfold detail;\nsay why in one line"))
    b.append(ar([(E, 440), (E, 470)]))
    b.append(action(E, 490, 300, 40, "Decide one move\n(written plan, routine or AI)"))
    b.append(ar([(E, 510), (E, 542)]))
    b.append(diamond(E, 560, 36, 36))
    b.append(g(E + 26, 546, "[safe move]"))
    b.append(g(E - 26, 546, "[needs the person]", anchor="end"))
    # person branch
    b.append(ar([(E - 18, 560), (O, 560), (O, 592)]))
    b.append(action(O, 615, 230, 44, "Show one step: a choice,\na box, or the final screen"))
    b.append(ar([(O - 115, 615), (P, 615), (P, 682)]))
    b.append(diamond(P, 700, 36, 36))
    b.append(g(P - 24, 686, "[Don't]", anchor="end"))
    b.append(g(P + 10, 760, "[answers, or\n presses Do it]"))
    b.append(ar([(P, 718), (P, 830), (E - 150, 830)]))
    # safe branch
    b.append(ar([(E + 18, 560), (E + 200, 560), (E + 200, 820), (E + 150, 820)]))
    # act, verify
    b.append(action(E, 830, 300, 44, "Resolve the element number;\nact on it once"))
    b.append(ar([(E + 150, 832), (Wb - 85, 832)]))
    b.append(action(Wb, 832, 170, 40, "Page changes"))
    b.append(ar([(E, 852), (E, 880)]))
    b.append(action(E, 900, 300, 40, "Verify against the move's\nexpectation"))
    b.append(ar([(E, 920), (E, 952)]))
    b.append(diamond(E, 970, 36, 36))
    b.append(g(E + 26, 958, "[wrong once: retry]"))
    b.append(ar([(E + 18, 970), (E + 180, 970), (E + 180, 842), (E + 150, 842)]))
    b.append(g(E - 26, 958, "[wrong after the retry]", anchor="end"))
    b.append(ar([(E - 18, 970), (O, 970), (O, 1010)]))
    b.append(action(O, 1030, 230, 40, "Stop; say why; offer\n\"Show me once\""))
    b.append(ar([(O, 1050), (O, 1072)]))
    b.append(end_node(O, 1084))
    b.append(g(E + 10, 1000, "[as expected]"))
    b.append(ar([(E, 988), (E, 1042)]))
    b.append(diamond(E, 1060, 36, 36))
    b.append(g(E + 26, 1046, "[goal not met]"))
    b.append(ar([(E + 18, 1060), (1215, 1060), (1215, 355), (E + 13, 355)]))
    b.append(g(E + 10, 1100, "[goal met]"))
    b.append(ar([(E, 1078), (E, 1150), (O + 115, 1150)]))
    b.append(action(O, 1150, 230, 40, "Show the result; keep the\nbooking or the recipe"))
    b.append(ar([(O, 1170), (O, 1196)]))
    b.append(end_node(O, 1208))
    # don't
    b.append(ar([(P - 18, 700), (P - 95, 700), (P - 95, 1290), (O - 115, 1290)]))
    b.append(action(O, 1290, 230, 40, "Say \"Nothing was\nchanged\""))
    b.append(ar([(O, 1310), (O, 1328)]))
    b.append(end_node(O, 1340))
    return svg(W, H, b)


# ------------------------------------------------------------ state machine
@fig("f38_states")
def states():
    b = []
    W, H = 1130, 560
    st = lambda x, y, w, h, name, sub="": rect(x, y, w, h, WHITE, LINE, rx=14) + text(x + w / 2, y + 18, name, 12.5, weight="bold") + \
        line([(x, y + 32), (x + w, y + 32)], sw=1) + text(x + w / 2, y + 32 + (h - 32) / 2, sub, 11)
    ar = lambda pts, lab=None, lx=0, ly=0, anchor="middle": line(pts, marker_end="open", sw=1.2) + (label_on(lx, ly, lab, 10.8, style="italic", anchor=anchor) if lab else "")
    b.append(start_node(40, 100))
    b.append(st(90, 60, 190, 80, "Reading the goal", "routing; asking what\nis missing"))
    b.append(st(400, 60, 210, 80, "Working", "\"SIMBA is working\";\nsafe moves as a checklist"))
    b.append(st(760, 60, 200, 80, "Your turn", "a choice or a detail\nonly the person has"))
    b.append(st(90, 260, 190, 86, "Paused", "window minimised, or\nPause pressed"))
    b.append(st(400, 260, 210, 86, "Your decision", "final screen or pay screen:\nwhat, how much, when"))
    b.append(st(760, 260, 200, 86, "Help-me step", "card, one-time code or\nCAPTCHA on the real page"))
    b.append(st(90, 450, 190, 80, "Done", "answer or booking shown;\nkept on this computer"))
    b.append(st(760, 450, 200, 80, "Stopped", "a plain reason; \"Nothing\nwas changed\" when true"))
    b.append(ar([(50, 100), (90, 100)]))
    b.append(ar([(280, 100), (400, 100)], "plan agreed", 340, 88))
    b.append(ar([(610, 88), (760, 88)], "real choice", 685, 76))
    b.append(ar([(760, 114), (610, 114)], "answered", 685, 127))
    b.append(ar([(530, 140), (530, 260)], "move changes\na record", 532, 205, anchor="start"))
    b.append(ar([(585, 260), (585, 140)], "Do it /\nPay now", 590, 225, anchor="start"))
    b.append(ar([(610, 290), (760, 290)], "Do it; page asks\nfor a card", 685, 270))
    b.append(ar([(760, 325), (610, 325)], "boxes filled", 685, 338))
    # pause and resume
    b.append(ar([(415, 140), (415, 200), (160, 200), (160, 260)], "Pause", 290, 200))
    b.append(ar([(210, 260), (210, 220), (440, 220), (440, 140)], "Resume", 325, 220))
    # goal met
    b.append(ar([(470, 140), (470, 236), (350, 236), (350, 490), (280, 490)], "goal met", 352, 400, anchor="start"))
    # stopping
    b.append(ar([(505, 60), (505, 30), (1060, 30), (1060, 470), (960, 470)], "stuck for 3 moves, or a\nstep fails after its retry", 1060, 250))
    b.append(ar([(540, 346), (800, 450)], "Don't", 690, 386))
    b.append(ar([(960, 320), (1010, 320), (1010, 500), (960, 500)], "Stop", 1010, 410))
    b.append(end_node(1100, 515))
    b.append(line([(960, 515), (1086, 515)], marker_end="open", sw=1.2))
    b.append(end_node(330, 535, 10))
    b.append(line([(280, 520), (318, 532)], marker_end="open", sw=1.2))
    return svg(W, H, b)


# ------------------------------------------------------ perception pipeline
@fig("f39_perception")
def perception():
    b = []
    W, H = 1240, 470
    ar = lambda pts, lab=None, lx=0, ly=0: line(pts, marker_end="filled", sw=1.2) + (label_on(lx, ly, lab, 10.8, style="italic") if lab else "")
    srcs = [("Accessibility.getFullAXTree", "roles, accessible names,\nwhat is hidden"), ("DOM.getDocument", "tags, attributes,\nbackend node ids"),
            ("DOMSnapshot.captureSnapshot", "bounds, computed styles,\ntext of the whole page")]
    for i, (n, s) in enumerate(srcs):
        y = 40 + i * 120
        b.append(rect(20, y, 230, 80, GREY, LINE))
        b.append(text(135, y + 20, n, 11.5, weight="bold"))
        b.append(text(135, y + 52, s, 11))
        b.append(ar([(250, y + 40), (330, y + 40), (330, 200), (370, 200)]))
    b.append(label_on(300, 18, "one CDP session", 11, style="italic"))
    b.append(rect(370, 150, 210, 100, BLUE, BLUE_S))
    b.append(text(475, 178, "serializer.build_elements", 12, weight="bold"))
    b.append(text(475, 215, "joins the three by node;\nkeeps what a person could use", 11))
    mods = [("overlays.py", "pop-ups with no dialog markup;\nwhat covers what (occluded)"),
            ("interactivity.py", "cursor: pointer, repeated sibling\nclasses: controls the tree calls text"),
            ("content.py", "headings, table rows with headers,\nlabel/value pairs, large text")]
    for i, (n, s) in enumerate(mods):
        y = 30 + i * 130
        b.append(rect(650, y, 250, 86, GREEN, GREEN_S))
        b.append(text(775, y + 18, n, 12, weight="bold"))
        b.append(text(775, y + 54, s, 11))
        b.append(line([(580, 200), (615, 200), (615, y + 43), (650, y + 43)], marker_end="filled", sw=1.2))
    b.append(rect(970, 110, 250, 70, YELLOW, YELLOW_S))
    b.append(text(1095, 133, "Numbered element list", 12, weight="bold"))
    b.append(text(1095, 160, "[14] button \"Search trains\"\n[15] option \"LAHORE CANTT\" (inferred)", 10.5))
    b.append(rect(970, 230, 250, 70, YELLOW, YELLOW_S))
    b.append(text(1095, 253, "Content and PageFeatures", 12, weight="bold"))
    b.append(text(1095, 280, "what the page says; nine\nload features for the estimator", 10.5))
    for i in range(3):
        y = 30 + i * 130 + 43
        b.append(line([(900, y), (935, y), (935, 145 if i < 2 else 265), (970, 145 if i < 2 else 265)], marker_end="filled", sw=1.2))
    b.append(rect(970, 350, 250, 90, WHITE, LINE, rx=8))
    b.append(text(1095, 373, "Prompt renderer (llm_loop)", 12, weight="bold"))
    b.append(text(1095, 410, "personal values redacted; card boxes\nmasked; the model answers click(15)", 10.5))
    b.append(line([(1230, 145), (1236, 145), (1236, 395), (1220, 395)], marker_end="filled", sw=1.2))
    b.append(note(20, 395, 560, 60, "Measured on the live Pakistan Railways search: six station options on screen, none\nin the accessibility tree. interactivity.py is what finds them (role worked out\nfrom layout, flagged inferred)."))
    return svg(W, H, b)


# ------------------------------------------------------- estimator pipeline
@fig("f310_estimator")
def estimator():
    b = []
    W, H = 1220, 420
    ar = lambda pts: line(pts, marker_end="filled", sw=1.2)
    feats = ["controls", "links", "inferred controls", "text density", "nesting depth", "overlays", "form fields", "dead-link ratio", "reading grade"]
    b.append(rect(20, 20, 220, 30 + 9 * 26 + 10, WHITE, LINE))
    b.append(rect(20, 20, 220, 30, GREY, LINE))
    b.append(text(130, 35, "Page features (9)", 12.5, weight="bold"))
    for i, f in enumerate(feats):
        b.append(ltext(36, 72 + i * 26, f"{i + 1}.  {f}", 12))
    b.append(ar([(240, 160), (300, 160)]))
    b.append(rect(300, 110, 230, 100, BLUE, BLUE_S))
    b.append(text(415, 135, "Ridge regression", 12.5, weight="bold"))
    b.append(text(415, 175, "trained on 23 raters,\n63 pages, 5-point scale\n(estimator.json)", 11))
    b.append(ar([(530, 160), (590, 160)]))
    b.append(rect(590, 120, 200, 80, WHITE, LINE, rx=10))
    b.append(text(690, 145, "Predicted load", 12.5, weight="bold"))
    b.append(text(690, 175, "1 (calm) to 5 (very\noverwhelming)", 11))
    b.append(ar([(790, 160), (850, 160)]))
    b.append(diamond(895, 160, 90, 70, "starting\nlevel"))
    lv = [("Level 1: full detail", "everything inline, step count"), ("Level 2: usual", "the open column"), ("Level 3: simplest", "one sentence, one action")]
    for i, (n, s) in enumerate(lv):
        y = 40 + i * 90
        b.append(rect(1000, y, 200, 66, GREEN if i == 2 else WHITE, LINE))
        b.append(text(1100, y + 22, n, 12, weight="bold"))
        b.append(text(1100, y + 46, s, 11))
        b.append(line([(940, 160), (970, 160), (970, y + 33), (1000, y + 33)], marker_end="filled", sw=1.2))
    b.append(rect(300, 300, 230, 90, WHITE, LINE))
    b.append(text(415, 322, "Person's behaviour", 12.5, weight="bold"))
    b.append(text(415, 358, "hesitation before a press,\npointer path, undo, repeated\n\"Show more\"", 11))
    b.append(ar([(530, 345), (590, 345)]))
    b.append(rect(590, 305, 200, 80, WHITE, LINE, rx=10))
    b.append(text(690, 328, "LevelRules", 12.5, weight="bold"))
    b.append(text(690, 357, "fold one step simpler;\nsay why in one line", 11))
    b.append(line([(790, 345), (970, 345), (970, 300)], marker_end="filled", sw=1.2, dash="6 4"))
    b.append(note(20, 300, 250, 90, "The person can always\noverride the level (\"Show\")\nand lock it; the override\nwins over the model."))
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

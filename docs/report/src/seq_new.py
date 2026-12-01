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
    b.append(self_msg(xs[2], y, "retry once with a different strategy", h=22)); y += 40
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
    frames.append(frame(150, o0, 1050, y - o0, "opt", "[a card form is on the page]"))
    y += 40
    b.append(msg(xs[2], xs[4], y, "read the confirmation (order number)")); y += 34
    b.append(msg(xs[2], xs[1], y, "task.completed; booking kept on this computer")); y += 22
    frames.append(frame(25, a0, 1185, y - a0, "alt", "[the person presses \"Don't\"]"))
    frames.append(operand(25, div, 1185, "[the person presses \"Do it\"]"))
    y += 30
    H = int(y)
    head = [lifelines(names, xs, 20, H - 10, {0: "actor"})]
    return svg(W, H, head + frames + b)

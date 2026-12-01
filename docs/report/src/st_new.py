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

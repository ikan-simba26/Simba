"""Assemble the SIMBA report into the FCC template. Output: out/SIMBA_FYP_Report.docx"""
import pathlib
import re
import shutil
import sys
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import engine
from engine import Doc, esc
from split import split
import c_front as F
from c_ch1 import ch1
from c_ch2 import ch2
from c_ch3 import ch3
from c_ch4 import ch4
from c_ch5 import ch5, back, plag_report

HERE = pathlib.Path(__file__).parent
TPL = HERE / "tpl"
OUT = HERE / "out"
WORK = OUT / "pkg"

if WORK.exists():
    shutil.rmtree(WORK)
shutil.copytree(TPL, WORK)

x = (TPL / "word/document.xml").read_text(encoding="utf8")
b0 = x.index("<w:body>") + len("<w:body>")
b1 = x.rindex("</w:body>")
head, body, tail = x[:b0], x[b0:b1], x[b1:]
els = [body[s:e] for s, e in split(body)]
assert len(els) == 292, len(els)


def E(i):
    return els[i]


def set_text(xml, old, new):
    assert old in xml, old
    return xml.replace(old, esc(new), 1)


TNR = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'


def cover_line(text, size, bold=False, after=0):
    b = "<w:b/>" if bold else ""
    return (f'<w:p><w:pPr><w:spacing w:before="0" w:after="{after}" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>'
            f'<w:r><w:rPr>{TNR}{b}<w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr><w:t xml:space="preserve">{esc(text)}</w:t></w:r></w:p>')


out = []
# ---------------------------------------------------------------- cover
out.append(cover_line(F.TITLE, 56, bold=True, after=120))
out.append(cover_line(F.SUBTITLE, 30, after=200))
out += [E(1)] + [E(i) for i in range(2, 8)]
out.append(set_text(E(8), "&lt;Advisor Name&gt;", F.ADVISOR))
out.append(set_text(E(9), "&lt;Advisor Name&gt;", F.SECOND_ADVISOR))
out += [E(10), E(11), E(12), E(13)]


def cell(t, w, bold=False, jc="left"):
    b = "<w:b/>" if bold else ""
    return (f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:spacing w:before="20" w:after="20" '
            f'w:line="240" w:lineRule="auto"/><w:jc w:val="{jc}"/></w:pPr><w:r><w:rPr>{TNR}{b}'
            f'<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
            f'<w:t xml:space="preserve">{esc(t)}</w:t></w:r></w:p></w:tc>')


REG_W, NAME_W = 1800, 2400
rows = [("Student Reg#", "Student Name", True)] + [(r, n, False) for r, n in F.TEAM]
out.append('<w:tbl><w:tblPr><w:tblW w:w="3800" w:type="dxa"/><w:jc w:val="center"/>'
           '<w:tblInd w:w="0" w:type="dxa"/><w:tblBorders><w:top w:val="nil"/>'
           '<w:left w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/><w:insideH w:val="nil"/><w:insideV w:val="nil"/>'
           '</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="60" w:type="dxa"/>'
           '<w:right w:w="60" w:type="dxa"/></w:tblCellMar></w:tblPr>'
           f'<w:tblGrid><w:gridCol w:w="{REG_W}"/><w:gridCol w:w="{NAME_W}"/></w:tblGrid>'
           + "".join(f"<w:tr>{cell(a, REG_W, b, jc='right')}{cell(c, NAME_W, b, jc='left')}</w:tr>"
                     for a, c, b in rows) + "</w:tbl>")
out += [E(i) for i in range(21, 28)]
# The date the report is submitted, under the college (the advisor's review of
# 1 December: "missing date/session").
out.append(cover_line(F.SESSION, 28, after=0))
out.append(cover_line(F.SUBMITTED, 28, after=0))
p28 = E(28).replace("Topic of Project ", esc(f"{F.TITLE}: {F.SUBTITLE}"))
p28 = p28.replace('<w:sz w:val="56"/>', '<w:sz w:val="40"/>')
out.append(p28)
out += [E(i) for i in range(29, 35)]
for _, name in F.TEAM:
    out.append(E(37).replace("NAME(S) OF PARTICIPTANT(s)", esc(name)))
out += [E(i) for i in range(38, 63)]
t63 = E(63).replace("<w:t>Project Advisor</w:t>", "<w:t>Project Advisor</w:t></w:r><w:r><w:br/><w:t>" + esc(F.ADVISOR) + "</w:t>")
# This project has no secondary advisor, so that column is left without a signature line.
t63 = t63.replace("<w:t>Secondary Project Advisor</w:t>", "<w:t xml:space=\"preserve\"> </w:t>")
out.append(t63)
out += [E(69)]

# ------------------------------------------------------------ front matter
fm = Doc()
for t in F.ABSTRACT:
    fm.p(t)
fm.lead("Keywords:", F.KEYWORDS)
out.append(E(70))
out += fm.parts
out.append(E(73))
fm.parts = []
for t in F.ACK:
    fm.p(t)
out.append(E(74))
out += fm.parts
out.append(E(76))

# ------------------------------------------------------- division of work
# The template has no such section; its Acknowledgement heading is reused so
# that the entry still reaches the table of contents.
fm.parts = []
fm.p(F.CONTRIB_INTRO)
engine.BODY_W = 9029
fm.table(["Member", "Module owned", "What they designed, built and reviewed", "Where in this report"],
         [list(r) for r in F.CONTRIB], [14, 15, 56, 15], size=19)
engine.BODY_W = 9029
out.append(E(74).replace("<w:t>Acknowledgement</w:t>", "<w:t>Division of Work</w:t>"))
out += fm.parts
out.append(E(76))

LOF_AT = len(out) + 1
out += [E(77), "@@LOF@@", E(81), E(82), "@@LOT@@", E(124), E(125)]

TOC = ('<w:p><w:pPr><w:pStyle w:val="TOC1"/><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs></w:pPr>'
       '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> TOC \\o "1-2" \\h \\z \\u </w:instrText></w:r>'
       '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>Table of contents: update this field.</w:t></w:r>'
       '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
out.append(TOC)
out.append(E(167))
# revision history table, front-matter width
fm.parts = []
engine.BODY_W = 9029
fm.table(["Name", "Date", "Reason For Changes", "Version"], [list(r) for r in F.REVISIONS], [30, 18, 40, 12], size=20)
engine.BODY_W = 9029
out += fm.parts
out += [E(169), E(170), E(171)]

# ------------------------------------------------------------------- body
d = Doc()
d.bm = 6000
ch1(d)
ch2(d)
ch3(d)
ch4(d)
ch5(d)
back(d)
# Student information sheet (appendix D) table
d.table(["Roll No", "Name", "Email Address (FC College)", "Frequently Checked Email Address", "Personal Cell Phone Number"],
        [[reg, name, "", "", ""] for reg, name in F.TEAM], [12, 20, 26, 26, 16], size=20)
d.h1("Plagiarism Free Certificate", kind="appendix")
body_parts = d.parts + [E(i) for i in range(278, 289)]
d.parts = []
plag_report(d)
body_parts += d.parts

# lists of figures and tables (built after the body numbered them)
lof = d.list_entries(d.figures, "Figure")
lot = d.list_entries(d.tables, "Table")
out = [lof if o == "@@LOF@@" else lot if o == "@@LOT@@" else o for o in out]
out += body_parts
out.append(E(291))

doc = head + "".join(out) + tail
# images
rels = (WORK / "word/_rels/document.xml.rels").read_text(encoding="utf8")
media = WORK / "word/media"
add = []
for k, (rid, path) in enumerate(d.images, 1):
    name = f"fig{k:02d}.png"
    shutil.copy(HERE / path, media / name)
    add.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{name}"/>')
rels = rels.replace("</Relationships>", "".join(add) + "</Relationships>")
(WORK / "word/_rels/document.xml.rels").write_text(rels, encoding="utf8")
ct = (WORK / "[Content_Types].xml").read_text(encoding="utf8")
if 'Extension="png"' not in ct:
    ct = ct.replace("<Default Extension=\"rels\"", '<Default Extension="png" ContentType="image/png"/><Default Extension="rels"', 1)
(WORK / "[Content_Types].xml").write_text(ct, encoding="utf8")
# namespaces needed by inline drawings
for ns, uri in (("wp", "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"),
                ("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")):
    assert f'xmlns:{ns}="' in doc, ns
A4 = '<w:pgSz w:w="11909" w:h="16834" w:code="9"/>'
MARGINS = ('<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
           'w:header="720" w:footer="720" w:gutter="0"/>')
doc = re.sub(r"<w:pgSz[^/]*/>", A4, doc)
doc = re.sub(r"<w:pgMar[^/]*/>", MARGINS, doc)
assert doc.count("<w:pgSz") == doc.count("<w:pgMar") >= 4, "a section lost its page setup"
(WORK / "word/document.xml").write_text(doc, encoding="utf8")

# numbering: bullet list (90) and decimal lists
num = (WORK / "word/numbering.xml").read_text(encoding="utf8")
bullet = ('<w:abstractNum w:abstractNumId="90"><w:multiLevelType w:val="hybridMultilevel"/>'
          '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val=""/><w:lvlJc w:val="left"/>'
          '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr><w:rPr><w:rFonts w:ascii="Symbol" w:hAnsi="Symbol" w:hint="default"/></w:rPr></w:lvl>'
          '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="o"/><w:lvlJc w:val="left"/>'
          '<w:pPr><w:ind w:left="1080" w:hanging="360"/></w:pPr><w:rPr><w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:hint="default"/></w:rPr></w:lvl>'
          '</w:abstractNum>'
          '<w:abstractNum w:abstractNumId="91"><w:multiLevelType w:val="hybridMultilevel"/>'
          '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
          '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>')
first_num = num.index("<w:num ")
num = num[:first_num] + bullet + num[first_num:]
nums = '<w:num w:numId="90"><w:abstractNumId w:val="90"/></w:num>'
for nid in fm.nums + d.nums:
    nums += (f'<w:num w:numId="{nid}"><w:abstractNumId w:val="91"/><w:lvlOverride w:ilvl="0">'
             f'<w:startOverride w:val="1"/></w:lvlOverride></w:num>')
num = num.replace("</w:numbering>", nums + "</w:numbering>")
(WORK / "word/numbering.xml").write_text(num, encoding="utf8")

# settings: ask Word to update fields when the file is opened
st = (WORK / "word/settings.xml").read_text(encoding="utf8")
if False and "w:updateFields" not in st:   # Word COM updates the fields instead (finish.ps1)
    st = re.sub(r"(<w:settings[^>]*>)", r'\1<w:updateFields w:val="true"/>', st, count=1)
(WORK / "word/settings.xml").write_text(st, encoding="utf8")

# zip
OUT.mkdir(exist_ok=True)
target = OUT / "SIMBA_FYP_Report_raw.docx"
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(WORK.rglob("*")):
        if f.is_file():
            z.write(f, f.relative_to(WORK).as_posix())
print("wrote", target, "figures", len(d.figures), "tables", len(d.tables), "images", len(d.images))

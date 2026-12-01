"""Writes WordprocessingML into the FCC report template."""
from __future__ import annotations

import re
from xml.sax.saxutils import escape

from PIL import Image

BODY_W = 9029          # body section text width, twips (A4, 1in margins, no gutter)
EMU_PER_TWIP = 635


def esc(s: str) -> str:
    return escape(s, {'"': "&quot;"})


def keep_together(out: list[str]) -> str:
    """Rows are out[1:-1]; give every paragraph in every row but the last keepNext."""
    rows = out[1:-1]
    rows = [r.replace('<w:pStyle w:val="NoSpacing"/>', '<w:pStyle w:val="NoSpacing"/><w:keepNext/>') if k < len(rows) - 1 else r
            for k, r in enumerate(rows)]
    return out[0] + "".join(rows) + out[-1]


def keep_heads(out: list[str]) -> str:
    """Specification tables may split between steps, but a label row, a section header row and the S# row
    stay with the row after them, and the first block (Identifier to Post-conditions) stays together."""
    rows = out[1:-1]
    kept = []
    for k, r in enumerate(rows):
        is_step = ">S#<" not in r and 'w:fill="E7E6E6"' not in r and 'w:fill="F2F2F2"' not in r
        if k < len(rows) - 1 and not is_step:
            r = r.replace('<w:pStyle w:val="NoSpacing"/>', '<w:pStyle w:val="NoSpacing"/><w:keepNext/>')
        kept.append(r)
    return out[0] + "".join(kept) + out[-1]


class Doc:
    def __init__(self):
        self.parts: list[str] = []
        self.bm = 5000
        self.images: list[tuple[str, str]] = []   # (rId, source path)
        self.nums: list[int] = []                 # decimal list num ids to create
        self.next_num = 91
        self.figures: list[tuple[str, str, str]] = []   # (number, title, bookmark)
        self.tables: list[tuple[str, str, str]] = []
        self.chapter = 0
        self.fig_n = 0
        self.tab_n = 0
        self.app = None

    # ------------------------------------------------------------ text runs
    def runs(self, text: str, size: int | None = None, bold=False, italic=False, font=None, color=None) -> str:
        out = []
        for tok in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text):
            if not tok:
                continue
            b, i, code = bold, italic, False
            if tok.startswith("**"):
                tok, b = tok[2:-2], True
            elif tok.startswith("`"):
                tok, code = tok[1:-1], True
            elif tok.startswith("*") and len(tok) > 2:
                tok, i = tok[1:-1], True
            rpr = []
            if code:
                rpr.append('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>')
            elif font:
                rpr.append(f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>')
            if b:
                rpr.append("<w:b/>")
            if i:
                rpr.append("<w:i/>")
            if color:
                rpr.append(f'<w:color w:val="{color}"/>')
            sz = size if size else None
            if code:
                sz = (size or 24) - 3
            if sz:
                rpr.append(f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>')
            r = f"<w:rPr>{''.join(rpr)}</w:rPr>" if rpr else ""
            out.append(f'<w:r>{r}<w:t xml:space="preserve">{esc(tok)}</w:t></w:r>')
        return "".join(out)

    def para_xml(self, inner: str, style=None, jc="both", after=140, before=0, line=288, keep_next=False,
                 ind=None, num=None, extra="") -> str:
        ppr = []
        if style:
            ppr.append(f'<w:pStyle w:val="{style}"/>')
        if keep_next:
            ppr.append("<w:keepNext/>")
        if num:
            ppr.append(f'<w:numPr><w:ilvl w:val="{num[1]}"/><w:numId w:val="{num[0]}"/></w:numPr>')
        ppr.append(f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>')
        if ind:
            ppr.append(ind)
        if jc:
            ppr.append(f'<w:jc w:val="{jc}"/>')
        ppr.append(extra)
        return f"<w:p><w:pPr>{''.join(ppr)}</w:pPr>{inner}</w:p>"

    # ------------------------------------------------------------- blocks
    def p(self, text: str, **kw):
        self.parts.append(self.para_xml(self.runs(text), **kw))

    def ps(self, *texts):
        for t in texts:
            self.p(t)

    def lead(self, label: str, text: str):
        """A paragraph that starts with a bold run-in label."""
        self.parts.append(self.para_xml(self.runs(f"**{label}** " + text)))

    def bullets(self, items, level=0):
        for k, it in enumerate(items):
            self.parts.append(self.para_xml(self.runs(it), num=(90, level), after=160 if k == len(items) - 1 else 80,
                                            ind=f'<w:ind w:left="{720 + 360 * level}" w:hanging="360"/>'))

    def numbered(self, items):
        nid = self.next_num
        self.next_num += 1
        self.nums.append(nid)
        for k, it in enumerate(items):
            self.parts.append(self.para_xml(self.runs(it), num=(nid, 0), after=160 if k == len(items) - 1 else 80,
                                            ind='<w:ind w:left="720" w:hanging="360"/>'))

    def _bookmark(self, inner: str, name: str) -> str:
        self.bm += 1
        return f'<w:bookmarkStart w:id="{self.bm}" w:name="{name}"/>{inner}<w:bookmarkEnd w:id="{self.bm}"/>'

    def h1(self, text: str, kind="chapter"):
        """kind: chapter (Chapter n.), appendix (Appendix X), plain (no number)."""
        if kind == "chapter":
            self.chapter += 1
            self.fig_n = self.tab_n = 0
            num = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
        elif kind == "appendix":
            self.app = "ABCDEFGH"[(ord(self.app) - 64) if self.app else 0]
            self.fig_n = self.tab_n = 0
            self.app_h2 = 0
            num = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="10"/></w:numPr>'
        else:
            num = ""
        self.parts.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/>{num}<w:pageBreakBefore/></w:pPr>'
                          f'{self.runs(text)}</w:p>')

    def h2(self, text: str):
        if self.app:
            self.app_h2 = getattr(self, "app_h2", 0) + 1
            self.parts.append(f'<w:p><w:pPr><w:pStyle w:val="Heading2"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="0"/></w:numPr>'
                              f'</w:pPr>{self.runs(f"{self.app}.{self.app_h2}  {text}")}</w:p>')
            return
        self.parts.append(f'<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr>{self.runs(text)}</w:p>')

    def h3(self, text: str):
        self.parts.append(f'<w:p><w:pPr><w:pStyle w:val="Heading3"/><w:keepNext/></w:pPr>{self.runs(text)}</w:p>')

    def h4(self, text: str):
        self.parts.append(self.para_xml(self.runs(text, bold=True, italic=True), keep_next=True, after=80, before=120, jc="left"))

    def page_break(self):
        self.parts.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def _prefix(self) -> str:
        return str(self.chapter) if not self.app else self.app

    # ------------------------------------------------------------ captions
    def _caption(self, kind: str, title: str, keep_next: bool) -> str:
        if kind == "Figure":
            self.fig_n += 1
            n = f"{self._prefix()}.{self.fig_n}"
        else:
            self.tab_n += 1
            n = f"{self._prefix()}.{self.tab_n}"
        name = f"_{kind[:3]}{n.replace('.', '_')}"
        (self.figures if kind == "Figure" else self.tables).append((n, title, name))
        inner = self._bookmark(self.runs(f"{kind} {n}: {title}", size=20, bold=True, font="Arial"), name)
        return self.para_xml(inner, jc="center", after=200 if kind == "Figure" else 80,
                             before=60 if kind == "Figure" else 160, keep_next=keep_next)

    # --------------------------------------------------------------- figure
    def figure(self, path: str, title: str, width_in: float = 6.6, max_h_in: float = 8.4):
        im = Image.open(path)
        w, h = im.size
        wi = min(width_in, BODY_W / 1440)   # never wider than the text column
        hi = wi * h / w
        if hi > max_h_in:
            hi = max_h_in
            wi = hi * w / h
        cx, cy = int(wi * 914400), int(hi * 914400)
        rid = f"rIdFig{len(self.images) + 1}"
        self.images.append((rid, path))
        n = len(self.images)
        drawing = (
            f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{100 + n}" name="Figure {n}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks '
            f'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            f'<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData '
            f'uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic '
            f'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="{100 + n}" '
            f'name="fig{n}.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{rid}"/><a:stretch>'
            f'<a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/>'
            f'</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:ln w="6350"><a:solidFill><a:srgbClr val="BFBFBF"/>'
            f'</a:solidFill></a:ln></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
        self.parts.append(self.para_xml(drawing, jc="center", after=40, before=120, line=240, keep_next=True))
        self.parts.append(self._caption("Figure", title, keep_next=False))

    # ---------------------------------------------------------------- table
    def table(self, headers, rows, widths, title=None, size=20, header_fill="D9D9D9", first_col_bold=False,
              center_cols=()):
        total = sum(widths)
        widths = [round(w * BODY_W / total) for w in widths]
        widths[-1] += BODY_W - sum(widths)
        if title:
            self.parts.append(self._caption("Table", title, keep_next=True))
        out = [f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="{BODY_W}" w:type="dxa"/>'
               f'<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
               f'<w:bottom w:w="40" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>'
               f'<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/></w:tblPr><w:tblGrid>'
               + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + "</w:tblGrid>"]

        def cell(text, w, fill=None, bold=False, span=1, jc="left"):
            sh = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
            gs = f'<w:gridSpan w:val="{span}"/>' if span > 1 else ""
            paras = "".join(self.para_xml(self.runs(t, size=size, bold=bold), style="NoSpacing", jc=jc, after=0, line=252)
                            for t in str(text).split("\n"))
            return f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{gs}{sh}</w:tcPr>{paras}</w:tc>'

        if headers:
            out.append('<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' +
                       "".join(cell(h, w, header_fill, True) for h, w in zip(headers, widths)) + "</w:tr>")
        for r in rows:
            if isinstance(r, tuple) and r and r[0] == "__span__":
                _, text, fill, bold = r
                out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + cell(text, BODY_W, fill, bold, span=len(widths)) + "</w:tr>")
                continue
            out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + "".join(
                cell(v, w, None, bold=(first_col_bold and k == 0), jc="center" if k in center_cols else "left")
                for k, (v, w) in enumerate(zip(r, widths))) + "</w:tr>")
        out.append("</w:tbl>")
        self.parts.append(keep_together(out))
        self.parts.append(self.para_xml("", after=120, line=240))

    def kv_table(self, rows, title, label_w=2300, size=20):
        """Two-column specification table (label | value); a row may be ('__span__', text, fill, bold)
        or ('__grid__', headers, rows, widths) for an embedded S#/actor/system table."""
        self.parts.append(self._caption("Table", title, keep_next=True))
        out = [f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="{BODY_W}" w:type="dxa"/>'
               f'<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
               f'<w:bottom w:w="40" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr>'
               f'<w:tblGrid><w:gridCol w:w="600"/><w:gridCol w:w="{label_w - 600}"/>'
               f'<w:gridCol w:w="{(BODY_W - label_w) // 2}"/><w:gridCol w:w="{BODY_W - label_w - (BODY_W - label_w) // 2}"/></w:tblGrid>']
        cols = [600, label_w - 600, (BODY_W - label_w) // 2, BODY_W - label_w - (BODY_W - label_w) // 2]

        def tc(text, w, span=1, fill=None, bold=False, jc="left"):
            sh = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
            gs = f'<w:gridSpan w:val="{span}"/>' if span > 1 else ""
            paras = "".join(self.para_xml(self.runs(t, size=size, bold=bold), style="NoSpacing", jc=jc, after=0, line=252)
                            for t in str(text).split("\n"))
            return f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{gs}{sh}</w:tcPr>{paras}</w:tc>'

        for r in rows:
            if r[0] == "__span__":
                out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + tc(r[1], BODY_W, 4, r[2], r[3]) + "</w:tr>")
            elif r[0] == "__steps__":
                out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + tc("S#", cols[0], 1, "F2F2F2", True, "center")
                           + tc("Actor Action", cols[1] + cols[2], 2, "F2F2F2", True)
                           + tc("System Response", cols[3], 1, "F2F2F2", True) + "</w:tr>")
                for k, (a, s) in enumerate(r[1], 1):
                    out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + tc(str(k), cols[0], 1, None, False, "center")
                               + tc(a, cols[1] + cols[2], 2) + tc(s, cols[3]) + "</w:tr>")
            else:
                label, value = r
                out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + tc(label, cols[0] + cols[1], 2, "F2F2F2", True)
                           + tc(value, cols[2] + cols[3], 2) + "</w:tr>")
        out.append("</w:tbl>")
        self.parts.append(keep_heads(out))
        self.parts.append(self.para_xml("", after=160, line=240))

    def note(self, text: str):
        """A boxed note (used for 'planned' markers)."""
        inner = self.runs(text, size=21, italic=True)
        self.parts.append(self.para_xml(inner, after=160, before=60, extra=(
            '<w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="808080"/><w:left w:val="single" w:sz="4" w:space="4" w:color="808080"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="4" w:color="808080"/><w:right w:val="single" w:sz="4" w:space="4" w:color="808080"/></w:pBdr>'
            '<w:shd w:val="clear" w:color="auto" w:fill="F7F7F7"/>'), ind='<w:ind w:left="120" w:right="120"/>'))

    # -------------------------------------------------------- lists of things
    def list_entries(self, entries, kind: str) -> str:
        out = []
        for n, title, bm in entries:
            out.append(
                '<w:p><w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs>'
                '<w:spacing w:before="0" w:after="80" w:line="264" w:lineRule="auto"/><w:ind w:left="1200" w:hanging="1200"/></w:pPr>'
                + self.runs(f"{kind} {n}", size=22, bold=True) + self.runs("  " + title, size=22)
                + '<w:r><w:rPr><w:sz w:val="22"/></w:rPr><w:tab/></w:r>'
                + '<w:r><w:rPr><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
                + f'<w:r><w:rPr><w:sz w:val="22"/></w:rPr><w:instrText xml:space="preserve"> PAGEREF {bm} \\h </w:instrText></w:r>'
                + '<w:r><w:rPr><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="separate"/></w:r>'
                + '<w:r><w:rPr><w:sz w:val="22"/></w:rPr><w:t>1</w:t></w:r>'
                + '<w:r><w:rPr><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r></w:p>')
        return "".join(out)

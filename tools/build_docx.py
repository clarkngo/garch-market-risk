"""Build the paper as a Word document in the course-paper format (see README).

Layout: single-column title block and abstract, two-column body, numbered
ALL-CAPS section headings, APA-style "Table n"/"Figure n" labels, hanging-indent
references, and single-column appendices on a new page.

Drafts: sections and references in paper/content.json each carry a "stage"
(1 = Draft 1, 2 = Draft 2, 3 = Final Paper). Draft 1 is front matter only:
title block, abstract, keywords, and the stage-1 references. From Draft 2 on,
the two-column body is included; sections due in a later stage are rendered as
a heading plus a "to be completed" note listing their planned subsections.

Usage:  python3 tools/build_docx.py [--stage N]
        ->  build/garch-market-risk-draft1.docx (stage defaults to content.json "draft.stage")
"""
import argparse
import json
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Course format: Verdana 9 throughout, except the title (18) and the author block (12).
# Code listings and tables are also Verdana but smaller.
FONT, MONO, MATH = "Verdana", "Verdana", "Verdana"
BODY, TITLE, AUTHORS, CODE, TABLE = 9, 18, 12, 7, 7.5
COL_WIDTH = Inches(3.1)


def load():
    with open(os.path.join(ROOT, "paper", "content.json")) as f:
        paper = json.load(f)
    with open(os.path.join(ROOT, "results", "results.json")) as f:
        results = json.load(f)
    return paper, results


def results_table(results):
    header = ["Shock", "OLS RMSE", "Huber RMSE", "OLS ‖β̂−β‖", "Huber ‖β̂−β‖"]
    rows = [[f"{r['contamination']:.0%}", f"{r['ols_rmse']:.1f}", f"{r['hub_rmse']:.1f}",
             f"{r['ols_berr']:.1f}", f"{r['hub_berr']:.1f}"] for r in results["rows"]]
    return header, rows


def set_columns(section, num):
    cols = section._sectPr.xpath("./w:cols")
    col = cols[0] if cols else OxmlElement("w:cols")
    col.set(qn("w:num"), str(num))
    col.set(qn("w:space"), "432")  # 0.3 inch gutter
    if not cols:
        section._sectPr.append(col)


def shade(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def add_marked_runs(p, text, size=None):
    """Add text to paragraph p, italicizing *spans* (used for APA reference titles)."""
    for k, chunk in enumerate(re.split(r"\*", text)):
        if chunk:
            r = p.add_run(chunk)
            r.italic = k % 2 == 1
            if size:
                r.font.size = Pt(size)


def para(doc, text="", size=BODY, bold=False, italic=False, align=None, before=0, after=8,
         font=FONT, keep_next=False):
    p = doc.add_paragraph()
    if text:
        r = p.add_run(text)
        r.font.size, r.font.name, r.bold, r.italic = Pt(size), font, bold, italic
    pf = p.paragraph_format
    pf.space_before, pf.space_after, pf.line_spacing = Pt(before), Pt(after), 1.0
    pf.keep_with_next = keep_next
    if align is not None:
        p.alignment = align
    return p


class Builder:
    def __init__(self, paper, results, stage):
        self.paper, self.results, self.stage = paper, results, stage
        self.labels = paper["draft"]["labels"]
        self.doc = Document()
        self.n_table = self.n_fig = self.n_eq = 0
        self.width = COL_WIDTH          # text width: one column in the body, full page in appendices
        st = self.doc.styles["Normal"]
        st.font.name, st.font.size = FONT, Pt(BODY)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Inches(8.5), Inches(11)
        for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
            setattr(sec, side, Inches(1))
        # Draft marker in the page header so circulated drafts are never confused;
        # the final submission has no running header.
        if stage < 3:
            hp = sec.header.paragraphs[0]
            hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            hr = hp.add_run(f"{self.labels[str(stage)]} · {paper['short_title']}")
            hr.font.size, hr.font.color.rgb = Pt(BODY), RGBColor(0x80, 0x80, 0x80)

    # --- front matter -------------------------------------------------------
    def title_block(self):
        p, a = self.paper, self.paper["affiliation"]
        para(self.doc, p["title"], size=TITLE, align=WD_ALIGN_PARAGRAPH.CENTER, after=18)
        names = [au["name"] for au in p["authors"]]
        emails = [au["email"] for au in p["authors"]]
        for line in names + [a["course"], a["program"], a["school"], a["university"]] + emails:
            para(self.doc, line, size=AUTHORS, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
        para(self.doc, "Abstract", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
             before=16, after=8)
        para(self.doc, p["abstract"], align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=10)
        kp = para(self.doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=10)
        r = kp.add_run("Keywords: ")
        r.bold = True
        kp.add_run(p["keywords"])

    # --- body blocks --------------------------------------------------------
    def heading(self, text):
        para(self.doc, text.upper(), bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
             before=10, after=10, keep_next=True)

    def block(self, b):
        t = b["type"]
        if t == "p":
            para(self.doc, b["text"], align=WD_ALIGN_PARAGRAPH.JUSTIFY)
        elif t == "h3":
            para(self.doc, b["text"], bold=True, before=4, after=8, keep_next=True)
        elif t == "list":
            for item in b["items"]:
                lp = self.doc.add_paragraph(style="List Bullet")
                lr = lp.add_run(item)
                lr.font.name, lr.font.size = FONT, Pt(BODY)
                lp.paragraph_format.space_after = Pt(4)
            para(self.doc, after=2)
        elif t == "eq":
            self.n_eq += 1
            # Segments separated by three spaces go on their own centered line;
            # the equation number sits flush right on the last line.
            parts = b["text"].split("   ")
            for k, part in enumerate(parts):
                last = k == len(parts) - 1
                ep = para(self.doc, after=8 if last else 2, keep_next=not last)
                ep.paragraph_format.tab_stops.add_tab_stop(int(self.width / 2), WD_TAB_ALIGNMENT.CENTER)
                ep.paragraph_format.tab_stops.add_tab_stop(self.width, WD_TAB_ALIGNMENT.RIGHT)
                r = ep.add_run("\t" + part.strip())
                r.font.name, r.italic, r.font.size = MATH, True, Pt(BODY)
                if last:
                    ep.add_run(f"\t({self.n_eq})")
        elif t == "table":
            self.table(b)
        elif t == "figure":
            self.figure(b)
        elif t == "code":
            self.code_lines(b["text"], before=2, after=8)

    def code_lines(self, src, before=0, after=0):
        lines = src.rstrip().split("\n")
        for k, line in enumerate(lines):
            cp = para(self.doc, line or " ", size=CODE, font=MONO, after=after if k == len(lines) - 1 else 0,
                      before=before if k == 0 else 0)
            cp.runs[0].font.color.rgb = RGBColor(0x1F, 0x1F, 0x1F)

    def pending(self, s):
        """Placeholder for a section written in a later draft."""
        para(self.doc, f"[To be completed in {self.labels[str(s['stage'])]}.]", italic=True,
             after=4)
        planned = [b["text"] for b in s["blocks"] if b["type"] == "h3"]
        if planned:
            para(self.doc, "Planned subsections: " + "; ".join(planned) + ".", italic=True,
                 after=10).runs[0].font.color.rgb = RGBColor(0x60, 0x60, 0x60)

    def table(self, b):
        header, rows = (results_table(self.results) if b.get("source") == "results"
                        else (b["header"], b["rows"]))
        if len(header) >= 6 and self.width == COL_WIDTH:
            # Too wide for one column: break to a full-width section for the table, then resume two columns.
            set_columns(self.doc.add_section(WD_SECTION.CONTINUOUS), 1)
            self.width = Inches(6.5)
            self._table(b, header, rows)
            set_columns(self.doc.add_section(WD_SECTION.CONTINUOUS), 2)
            self.width = COL_WIDTH
        else:
            self._table(b, header, rows)

    def _table(self, b, header, rows):
        self.n_table += 1
        para(self.doc, f"Table {self.n_table}", bold=True, after=0, before=4, keep_next=True)
        para(self.doc, b["title"], italic=True, after=4, keep_next=True)
        tbl = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        tbl.style = "Table Grid"
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, row in enumerate([header] + rows):
            for j, val in enumerate(row):
                cell = tbl.cell(i, j)
                cell.text = ""
                r = cell.paragraphs[0].add_run(val)
                r.font.size, r.bold, r.font.name = Pt(TABLE), i == 0, FONT
                if i == 0:
                    shade(cell, "F2F2F2")
                if True:  # keep the table (and its caption) on one page
                    cell.paragraphs[0].paragraph_format.keep_with_next = True
        para(self.doc, b["caption"], italic=True, before=2, after=10)

    def figure(self, b):
        self.n_fig += 1
        para(self.doc, f"Figure {self.n_fig}", bold=True, after=0, before=4, keep_next=True)
        para(self.doc, b["title"], italic=True, after=4, keep_next=True)
        fp = para(self.doc, align=WD_ALIGN_PARAGRAPH.CENTER, after=2, keep_next=True)
        fp.add_run().add_picture(os.path.join(ROOT, b["src"]), width=COL_WIDTH)
        para(self.doc, b["caption"], italic=True, after=10)

    # --- back matter --------------------------------------------------------
    def references(self, number=None):
        self.heading(f"{number}. References" if number else "References")
        refs = [r["text"] for r in self.paper["references"] if r["stage"] <= self.stage]
        for ref in sorted(refs, key=str.lower):
            rp = para(self.doc, after=6)
            add_marked_runs(rp, ref, size=BODY)
            rp.paragraph_format.left_indent = Inches(0.3)
            rp.paragraph_format.first_line_indent = Inches(-0.3)

    def visible_appendices(self):
        return [a for a in self.paper["appendix"] if a.get("stage", 3) <= self.stage]

    def appendix(self):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        set_columns(sec, 1)
        self.width = Inches(6.5)
        for i, a in enumerate(self.visible_appendices()):
            para(self.doc, a["title"].upper(), bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
                 before=12 if i else 0, after=10, keep_next=True)
            if "code" in a:
                with open(os.path.join(ROOT, a["code"])) as f:
                    self.code_lines(f.read())
            elif "blocks" in a:
                for b in a["blocks"]:
                    self.block(b)
            else:
                para(self.doc, a["text"], align=WD_ALIGN_PARAGRAPH.JUSTIFY)

    def build(self, out):
        self.title_block()
        if self.stage == 1:  # Draft 1 is front matter plus references only
            self.references()
            return self.save(out)
        body = self.doc.add_section(WD_SECTION.CONTINUOUS)
        set_columns(body, 2)
        for s in self.paper["sections"]:
            self.heading(f"{s['number']}. {s['title']}")
            if s.get("stage", 1) > self.stage:
                self.pending(s)
                continue
            for b in s["blocks"]:
                self.block(b)
        self.references(len(self.paper["sections"]) + 1)
        if self.visible_appendices():  # each appendix has a stage; code listings default to the final
            self.appendix()
        return self.save(out)

    def save(self, out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        self.doc.save(out)
        return out


if __name__ == "__main__":
    paper, results = load()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stage", type=int, choices=[1, 2, 3], default=paper["draft"]["stage"])
    stage = ap.parse_args().stage
    name = "final" if stage == 3 else f"draft{stage}"
    out = Builder(paper, results, stage).build(
        os.path.join(ROOT, "build", f"garch-market-risk-{name}.docx"))
    print("wrote", os.path.relpath(out, ROOT))

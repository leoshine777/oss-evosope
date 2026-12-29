"""Fill the team information into the finished report and refresh its TOC/PDF.

Usage::

    cp team.json.example team.json    # then edit names and student ids
    python scripts/personalize_report.py --team team.json

The script updates the cover (college, major, leader, student id, advisors,
date) and the four rows of 表1.1, then asks Word to update the table of
contents and export a fresh PDF.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
DEFAULT_DOCX = PROJECT / "报告" / "开源软件仓库演化规律分析平台_大作业报告.docx"
DEFAULT_PDF = DEFAULT_DOCX.with_suffix(".pdf")


def set_underlined_value(paragraph, value: str) -> None:
    """Rewrite a cover field as ``label：value`` with the value underlined."""
    text = paragraph.text
    label = text.split("：", 1)[0] if "：" in text else text.strip()
    for run in list(paragraph.runs):
        run._element.getparent().remove(run._element)
    label_run = paragraph.add_run(label + "：")
    label_run.font.size = Pt(15)
    label_run.font.name = "宋体"
    value_run = paragraph.add_run(value + " " * max(0, 18 - len(value)))
    value_run.underline = True
    value_run.font.size = Pt(15)
    value_run.font.name = "宋体"


def find_cover_paragraph(paragraphs, *keywords: str):
    for paragraph in paragraphs[:30]:
        compact = paragraph.text.replace(" ", "").replace("\u3000", "")
        if all(keyword in compact for keyword in keywords):
            return paragraph
    return None


def update_cover(doc: Document, team: dict) -> None:
    members = team["members"]
    leader = members[0]
    values = [
        (("学院（系）",), team.get("college", "")),
        (("专业：",), team.get("major", "")),
        (("学生姓名",), leader.get("name", "") + "（组长）"),
        (("学号",), leader.get("student_id", "")),
        (("指导教师",), team.get("advisor", "")),
        (("评阅教师",), team.get("reviewer", "")),
        (("完成日期",), team.get("date", "")),
    ]
    for keywords, value in values:
        paragraph = find_cover_paragraph(doc.paragraphs, *keywords)
        if paragraph is not None:
            set_underlined_value(paragraph, value)
    update_member_block(doc, team)


def _cover_run(paragraph, text: str, size: float = 11) -> None:
    run = paragraph.add_run(text)
    run.font.name = "宋体"
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        from docx.oxml import OxmlElement

        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), "宋体")
    rfonts.set(qn("w:hAnsi"), "宋体")
    rfonts.set(qn("w:eastAsia"), "宋体")


def update_member_block(doc: Document, team: dict) -> None:
    """Add the non-leader members to the cover (idempotent)."""
    members = team["members"][1:]
    if not members:
        return
    anchor = None
    field = None
    for paragraph in doc.paragraphs[:40]:
        if paragraph.text.strip() == "大连理工大学":
            anchor = paragraph
        if "完成日期" in paragraph.text.replace(" ", ""):
            field = paragraph
    if anchor is None or field is None:
        return

    names = {member.get("name", "") for member in members}
    ids = {member.get("student_id", "") for member in members}

    # Remove a previously inserted block (and empty spacer paragraphs).
    started = False
    for paragraph in list(doc.paragraphs):
        if paragraph._p is field._p:
            started = True
            continue
        if paragraph._p is anchor._p:
            break
        if not started:
            continue
        text = paragraph.text.strip()
        if not text or text.startswith("组") and "员" in text or text in names or text in ids:
            paragraph._p.getparent().remove(paragraph._p)

    label = anchor.insert_paragraph_before()
    label.paragraph_format.left_indent = Cm(3.7)
    label.paragraph_format.first_line_indent = Cm(0)
    label.paragraph_format.space_before = Pt(0)
    label.paragraph_format.space_after = Pt(0)
    label.paragraph_format.line_spacing = 1.0
    label.paragraph_format.tab_stops.add_tab_stop(Cm(8.0))
    label.paragraph_format.tab_stops.add_tab_stop(Cm(10.9))
    first = members[0]
    _cover_run(label, f"组　　员：\t{first.get('name', '')}\t{first.get('student_id', '')}", 10.5)

    for member in members[1:]:
        p = anchor.insert_paragraph_before()
        p.paragraph_format.left_indent = Cm(8.0)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.tab_stops.add_tab_stop(Cm(10.9))
        _cover_run(p, f"{member.get('name', '')}\t{member.get('student_id', '')}", 10.5)
    anchor.paragraph_format.space_before = Pt(6)


def update_team_table(doc: Document, team: dict) -> None:
    mapping = {
        "成员A": team["members"][0]["name"],
        "成员B": team["members"][1]["name"],
        "成员C": team["members"][2]["name"],
        "成员D": team["members"][3]["name"],
    }
    changed = 0
    for table in doc.tables:
        header = " ".join(cell.text for cell in table.rows[0].cells)
        if "成员" not in header or "角色" not in header:
            continue
        for row in table.rows[1:]:
            cell = row.cells[0]
            replaced = False
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    for old, new in mapping.items():
                        if old in run.text:
                            run.text = run.text.replace(old, new)
                            replaced = True
                            changed += 1
            if not replaced and cell.text.strip() in mapping:
                cell.text = mapping[cell.text.strip()]
                changed += 1
    print(f"team table rows updated: {changed}")


def refresh_with_word(docx_path: Path, pdf_path: Path) -> bool:
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        print("未安装 pywin32，已保存 DOCX，但未刷新目录/导出 PDF。", file=sys.stderr)
        return False

    pythoncom.CoInitialize()
    word = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        document = word.Documents.Open(str(docx_path))
        if document.TablesOfContents.Count:
            document.TablesOfContents(1).Update()
        document.Fields.Update()
        document.Repaginate()
        document.SaveAs2(str(docx_path), 16)
        document.ExportAsFixedFormat(str(pdf_path), 17)
        document.Close(0)
        print(f"PDF refreshed: {pdf_path}")
        return True
    finally:
        if word is not None:
            word.Quit()
        pythoncom.CoUninitialize()


def main() -> int:
    parser = argparse.ArgumentParser(description="填写大作业报告中的团队信息")
    parser.add_argument("--team", default=str(ROOT / "team.json"), help="团队信息 JSON")
    parser.add_argument("--docx", default=str(DEFAULT_DOCX), help="报告 DOCX 路径")
    parser.add_argument("--pdf", default=str(DEFAULT_PDF), help="输出 PDF 路径")
    parser.add_argument("--no-pdf", action="store_true", help="只更新 DOCX，不导出 PDF")
    args = parser.parse_args()

    team_path = Path(args.team)
    if not team_path.exists():
        print(f"团队信息文件不存在: {team_path}", file=sys.stderr)
        print("请先复制 team.json.example 为 team.json 并填写。", file=sys.stderr)
        return 1
    team = json.loads(team_path.read_text(encoding="utf-8-sig"))
    if len(team.get("members", [])) < 4:
        print("team.json 需要包含 4 名成员。", file=sys.stderr)
        return 1

    docx_path = Path(args.docx)
    if not docx_path.exists():
        print(f"报告不存在: {docx_path}", file=sys.stderr)
        return 1

    doc = Document(str(docx_path))
    update_cover(doc, team)
    update_team_table(doc, team)
    doc.save(str(docx_path))
    print(f"DOCX updated: {docx_path}")

    if not args.no_pdf:
        refresh_with_word(docx_path, Path(args.pdf))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


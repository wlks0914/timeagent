#!/usr/bin/env python3
"""Shared Word (.docx) Office Math (OMML) and special-symbol font helpers.

Ensures LaTeX expressions convert cleanly into Word native OMML with explicit
``Cambria Math`` font bindings on every ``<m:r>`` and operator ``<m:ctrlPr>``,
and routes special geometric/math Unicode symbols in prose runs so Microsoft
Word (macOS / Windows) never renders tofu (``□``) fallback glyphs.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import latex2mathml.converter as l2m
import mathml2omml
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Pt, RGBColor
from docx.text.paragraph import Paragraph
from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

WORD_DFONTS_DIR = Path("/Applications/Microsoft Word.app/Contents/Resources/DFonts")

# Pre-styled Unicode letterlike, operator, and delimiter characters that must stay plain (sty="p")
PLAIN_MATH_CHARS = set("ℰ⌈⌉⌊⌋|()[]{}∈∉∀∃⇒⇔∧∨⊆⊂∪∩¬≤≥−·×±∞∑∏√")

# Prose symbol routing sets
MATH_PROSE_CHARS = set("∈∉∀∃⇒⇔∧∨⊆⊂∪∩⌈⌉⌊⌋¬−≥≤≠≈∞∑∏√Δαβγμ→←↔")
CJK_GEOM_CHARS = set("◎○△■□")

# Parent property tags that take <m:ctrlPr> in OOXML schema
CTRL_PR_TAGS = ("naryPr", "fPr", "dPr", "sSubPr", "sSubSupPr", "sSupPr")


def ensure_math_settings(doc: Any) -> None:
    """Ensure ``word/settings.xml`` contains a standard ``<m:mathPr>`` block for Cambria Math."""
    settings = doc.settings.element
    if settings.find(f"{{{M_NS}}}mathPr") is not None:
        return
    math_pr = parse_xml(
        f'<m:mathPr {nsdecls("m")}>'
        '<m:mathFont m:val="Cambria Math"/>'
        '<m:brkBin m:val="before"/>'
        '<m:brkBinSub m:val="--"/>'
        '<m:smallFrac m:val="0"/>'
        '<m:dispDef/>'
        '<m:lMargin m:val="0"/>'
        '<m:rMargin m:val="0"/>'
        '<m:defJc m:val="centerGroup"/>'
        '<m:wrapIndent m:val="1440"/>'
        '<m:intLim m:val="subSup"/>'
        '<m:naryLim m:val="undOvr"/>'
        "</m:mathPr>"
    )
    settings.append(math_pr)


def _needs_plain_math_style(text: str) -> bool:
    for ch in text:
        if ord(ch) > 0xFFFF or ch in PLAIN_MATH_CHARS:
            return True
    return False


def _build_math_wrpr(size_pt: float) -> etree._Element:
    half_pt = str(int(round(size_pt * 2)))
    return parse_xml(
        f'<w:rPr {nsdecls("w")}>'
        '<w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math" w:cs="Cambria Math"/>'
        f'<w:sz w:val="{half_pt}"/>'
        f'<w:szCs w:val="{half_pt}"/>'
        "</w:rPr>"
    )


def _unwrap_redundant_boxes(root: etree._Element) -> None:
    """Replace ``<m:box><m:e>...</m:e></m:box>`` (with no ``<m:boxPr>``) by its children."""
    changed = True
    while changed:
        changed = False
        for box in list(root.findall(f".//{{{M_NS}}}box")):
            if box.find(f"{{{M_NS}}}boxPr") is not None:
                continue
            children = list(box)
            if len(children) != 1 or children[0].tag != f"{{{M_NS}}}e":
                continue
            parent = box.getparent()
            if parent is None:
                continue
            e_el = children[0]
            idx = parent.index(box)
            inner = list(e_el)
            parent.remove(box)
            for offset, child in enumerate(inner):
                parent.insert(idx + offset, child)
            changed = True
            break


def _merge_adjacent_math_runs(root: etree._Element) -> None:
    """Merge adjacent ``<m:r>`` siblings whose ``<m:rPr>`` match (e.g. ``c``+``a``+``l`` -> ``cal``)."""
    m_r_tag = f"{{{M_NS}}}r"
    m_rpr_tag = f"{{{M_NS}}}rPr"
    m_t_tag = f"{{{M_NS}}}t"
    for container in root.iter():
        children = list(container)
        if len(children) < 2:
            continue
        i = 0
        while i < len(children) - 1:
            cur = children[i]
            nxt = children[i + 1]
            if cur.tag != m_r_tag or nxt.tag != m_r_tag:
                i += 1
                continue
            cur_t = cur.find(m_t_tag)
            nxt_t = nxt.find(m_t_tag)
            if cur_t is None or nxt_t is None:
                i += 1
                continue
            # Keep whitespace runs separate so operator/function padding stays clear
            ct = cur_t.text or ""
            nt = nxt_t.text or ""
            if not ct or not nt or ct.isspace() or nt.isspace():
                i += 1
                continue
            cur_rpr = cur.find(m_rpr_tag)
            nxt_rpr = nxt.find(m_rpr_tag)
            sig_cur = etree.tostring(cur_rpr) if cur_rpr is not None else b""
            sig_nxt = etree.tostring(nxt_rpr) if nxt_rpr is not None else b""
            if sig_cur == sig_nxt:
                cur_t.text = ct + nt
                container.remove(nxt)
                children = list(container)
                continue
            i += 1


def latex_to_omml_element(latex_str: str, *, display: bool = False, size_pt: float = 11.5) -> etree._Element:
    """Convert LaTeX math into a Word OMML node with ``Cambria Math`` bindings and clean structure."""
    clean = re.sub(r"\\tag\{[^}]*\}", "", latex_str).strip()
    mml = l2m.convert(clean)
    # Remove negative thinning spaces and map standard spacing to NBSP runs
    mml = re.sub(r'<mspace\s+width="-[^"]*"\s*/>', "", mml)
    mml = re.sub(r'<mspace\s+width="(?:1em|2em)"\s*/>', "<mtext>&#x000A0;&#x000A0;&#x000A0;</mtext>", mml)
    mml = re.sub(r'<mspace\s+width="[^"]*"\s*/>', "<mtext>&#x000A0;</mtext>", mml)

    omml = mathml2omml.convert(mml)
    if display:
        xml_str = f'<m:oMathPara {nsdecls("m", "w")}>{omml}</m:oMathPara>'
    else:
        xml_str = omml.replace("<m:oMath>", f'<m:oMath {nsdecls("m", "w")}>', 1)

    root = parse_xml(xml_str)

    # 1. Strip redundant <m:box><m:e> wrappers and coalesce split \mathrm{} runs
    _unwrap_redundant_boxes(root)
    _merge_adjacent_math_runs(root)

    # 2. Fix <m:rPr> style on pre-styled / delimiter / astral symbols & bind Cambria Math <w:rPr>
    for mr in root.findall(f".//{{{M_NS}}}r"):
        t_el = mr.find(f"{{{M_NS}}}t")
        txt = t_el.text or "" if t_el is not None else ""
        rpr = mr.find(f"{{{M_NS}}}rPr")

        if _needs_plain_math_style(txt):
            if rpr is None:
                rpr = OxmlElement("m:rPr")
                mr.insert(0, rpr)
            nor = rpr.find(f"{{{M_NS}}}nor")
            sty = rpr.find(f"{{{M_NS}}}sty")
            if nor is None:
                if sty is None:
                    sty = OxmlElement("m:sty")
                    rpr.append(sty)
                sty.set(qn("m:val"), "p")

        # Remove any existing <w:rPr> and place freshly bound Cambria Math <w:rPr> right after <m:rPr>
        old_wrpr = mr.find(f"{{{W_NS}}}rPr")
        if old_wrpr is not None:
            mr.remove(old_wrpr)
        insert_pos = (mr.index(rpr) + 1) if rpr is not None else 0
        mr.insert(insert_pos, _build_math_wrpr(size_pt))

    # 3. Hide empty nary sup/sub placeholders before adding ctrlPr
    for nary in root.findall(f".//{{{M_NS}}}nary"):
        nary_pr = nary.find(f"{{{M_NS}}}naryPr")
        if nary_pr is None:
            nary_pr = OxmlElement("m:naryPr")
            nary.insert(0, nary_pr)
        sup = nary.find(f"{{{M_NS}}}sup")
        sub = nary.find(f"{{{M_NS}}}sub")
        if sup is not None and len(sup) == 0 and (sup.text is None or not sup.text.strip()):
            if nary_pr.find(f"{{{M_NS}}}supHide") is None:
                sh = OxmlElement("m:supHide")
                sh.set(qn("m:val"), "1")
                nary_pr.append(sh)
        if sub is not None and len(sub) == 0 and (sub.text is None or not sub.text.strip()):
            if nary_pr.find(f"{{{M_NS}}}subHide") is None:
                sbh = OxmlElement("m:subHide")
                sbh.set(qn("m:val"), "1")
                nary_pr.append(sbh)

    # 4. Bind <m:ctrlPr><w:rPr>...</w:rPr></m:ctrlPr> on operator/structure property blocks
    for pr_name in CTRL_PR_TAGS:
        for pr_el in root.findall(f".//{{{M_NS}}}{pr_name}"):
            if pr_el.find(f"{{{M_NS}}}ctrlPr") is None:
                ctrl_pr = OxmlElement("m:ctrlPr")
                ctrl_pr.append(_build_math_wrpr(size_pt))
                pr_el.append(ctrl_pr)

    return root


def _apply_run_style(
    run: Any,
    *,
    size: float | None,
    bold: bool | None,
    italic: bool | None,
    color: RGBColor | None,
    latin_font: str,
    cjk_font: str,
    hint: str | None = None,
) -> None:
    run.font.name = latin_font
    rpr = run._r.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(attr), latin_font)
    rfonts.set(qn("w:eastAsia"), cjk_font)
    if hint is not None:
        rfonts.set(qn("w:hint"), hint)
    elif rfonts.get(qn("w:hint")) is not None:
        del rfonts.attrib[qn("w:hint")]
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _classify_prose_char(ch: str) -> str:
    if ch in MATH_PROSE_CHARS:
        return "math_sym"
    if ch in CJK_GEOM_CHARS:
        return "cjk_geom"
    return "normal"


def add_symbol_safe_runs(
    p: Paragraph,
    text: str,
    *,
    size: float | None = 12,
    bold: bool | None = None,
    italic: bool | None = None,
    color: RGBColor | None = None,
    latin_font: str = "Times New Roman",
    cjk_font: str = "標楷體",
) -> None:
    """Append runs to ``p`` while routing math and East-Asian geometric symbols to safe fonts."""
    normalized = text.replace("\u2715", "×")  # U+2715 ✕ -> U+00D7 ×
    if not normalized:
        return
    # Skip symbol routing when already explicitly targeting Cambria Math
    if latin_font == "Cambria Math":
        run = p.add_run(normalized)
        _apply_run_style(
            run, size=size, bold=bold, italic=italic, color=color,
            latin_font=latin_font, cjk_font=latin_font, hint="default",
        )
        return

    chunks: list[tuple[str, str]] = []
    cur_kind = _classify_prose_char(normalized[0])
    cur_buf = [normalized[0]]
    for ch in normalized[1:]:
        kind = _classify_prose_char(ch)
        if kind == cur_kind:
            cur_buf.append(ch)
        else:
            chunks.append((cur_kind, "".join(cur_buf)))
            cur_kind = kind
            cur_buf = [ch]
    chunks.append((cur_kind, "".join(cur_buf)))

    for kind, seg in chunks:
        run = p.add_run(seg)
        if kind == "math_sym":
            _apply_run_style(
                run, size=size, bold=bold, italic=italic, color=color,
                latin_font="Cambria Math", cjk_font="Cambria Math", hint="default",
            )
        elif kind == "cjk_geom":
            _apply_run_style(
                run, size=size, bold=bold, italic=italic, color=color,
                latin_font=cjk_font, cjk_font=cjk_font, hint="eastAsia",
            )
        else:
            _apply_run_style(
                run, size=size, bold=bold, italic=italic, color=color,
                latin_font=latin_font, cjk_font=cjk_font,
            )


def _load_word_font_cmaps() -> dict[str, set[int]] | None:
    """Load Unicode cmaps for Cambria Math, Times New Roman, and Kaiti if available locally."""
    cambria_p = WORD_DFONTS_DIR / "Cambria.ttc"
    times_p = WORD_DFONTS_DIR / "times.ttf"
    kaiti_p = WORD_DFONTS_DIR / "Kaiti.ttf"
    menlo_p = Path("/System/Library/Fonts/Menlo.ttc")
    if not (cambria_p.exists() and times_p.exists() and kaiti_p.exists()):
        return None
    try:
        from fontTools.ttLib import TTCollection, TTFont
    except ImportError:
        return None

    cmaps: dict[str, set[int]] = {}
    ttc = TTCollection(str(cambria_p))
    cmaps["Cambria Math"] = set((ttc.fonts[1] if len(ttc.fonts) > 1 else ttc.fonts[0]).getBestCmap().keys())
    cmaps["Times New Roman"] = set(TTFont(str(times_p)).getBestCmap().keys())
    cmaps["標楷體"] = set(TTFont(str(kaiti_p)).getBestCmap().keys())
    if menlo_p.exists():
        cmaps["Consolas"] = set(TTCollection(str(menlo_p)).fonts[0].getBestCmap().keys())
    return cmaps


def audit_docx_fonts_and_math(
    docx_path: Path,
    *,
    require_omath: bool = True,
    expected_omath_para: int | None = None,
    forbidden_terms: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Audit rendered DOCX XML for OMML validity, Cambria Math bindings, zero raw LaTeX, and glyph safety."""
    import zipfile

    with zipfile.ZipFile(docx_path) as z:
        doc_root = etree.fromstring(z.read("word/document.xml"))
        settings_root = etree.fromstring(z.read("word/settings.xml"))

    math_font_el = settings_root.find(f".//{{{M_NS}}}mathFont")
    assert math_font_el is not None and math_font_el.get(f"{{{M_NS}}}val") == "Cambria Math", (
        f"{docx_path.name}: settings.xml missing <m:mathFont m:val='Cambria Math'/>"
    )

    wt_texts = [el.text or "" for el in doc_root.findall(f".//{{{W_NS}}}t")]
    joined_wt = "\n".join(wt_texts)
    assert "$" not in joined_wt, f"{docx_path.name}: raw '$' leaked into w:t"
    # Backslashes must only appear in legitimate Windows/UNC or documented escape literals; never LaTeX commands
    bad_latex = re.findall(r"\\(?:frac|sum|max|min|mathcal|mathbb|mathrm|left|right|lceil|rceil|lfloor|rfloor|tag|alpha|mu|Delta|forall|in\b|le\b|ge\b|subseteq|cdot|land|neg|Rightarrow)", joined_wt)
    assert not bad_latex, f"{docx_path.name}: raw LaTeX commands leaked into w:t: {bad_latex[:10]}"
    assert "\u2715" not in joined_wt, f"{docx_path.name}: U+2715 ('✕') found in w:t"

    omaths = doc_root.findall(f".//{{{M_NS}}}oMath")
    omath_paras = doc_root.findall(f".//{{{M_NS}}}oMathPara")
    if require_omath:
        assert len(omaths) > 0, f"{docx_path.name}: expected native OMML equations"
    if expected_omath_para is not None:
        assert len(omath_paras) == expected_omath_para, (
            f"{docx_path.name}: expected {expected_omath_para} oMathPara, got {len(omath_paras)}"
        )

    for om in omaths:
        xml = etree.tostring(om, encoding="unicode")
        assert not re.search(r"<m:e\s*/>|<m:e></m:e>", xml), f"{docx_path.name}: empty <m:e/> in OMML"
        assert not re.search(r"<m:t\s*/>|<m:t></m:t>", xml), f"{docx_path.name}: empty <m:t/> in OMML"
        for mr in om.findall(f".//{{{M_NS}}}r"):
            rfonts = mr.find(f"{{{W_NS}}}rPr/{{{W_NS}}}rFonts")
            assert rfonts is not None and rfonts.get(f"{{{W_NS}}}ascii") == "Cambria Math", (
                f"{docx_path.name}: <m:r> missing Cambria Math w:rFonts: {etree.tostring(mr, encoding='unicode')[:140]}"
            )
            t_el = mr.find(f"{{{M_NS}}}t")
            txt = t_el.text or "" if t_el is not None else ""
            assert "\u2715" not in txt, f"{docx_path.name}: U+2715 in OMML <m:t>"
            sty = mr.find(f"{{{M_NS}}}rPr/{{{M_NS}}}sty")
            if sty is not None and sty.get(f"{{{M_NS}}}val") == "i":
                bad_ital = [ch for ch in txt if ord(ch) > 0xFFFF or ch in "ℰ⌈⌉⌊⌋"]
                assert not bad_ital, f"{docx_path.name}: italic sty on astral/delimiter chars {bad_ital!r}"

    if forbidden_terms:
        low = joined_wt.lower()
        hits = [term for term in forbidden_terms if term in low]
        assert not hits, f"{docx_path.name}: forbidden terms found: {hits}"

    cmaps = _load_word_font_cmaps()
    missing_glyphs: list[str] = []
    if cmaps is not None:
        cam = cmaps["Cambria Math"]
        for mr in doc_root.findall(f".//{{{M_NS}}}r"):
            t_el = mr.find(f"{{{M_NS}}}t")
            for ch in (t_el.text or "" if t_el is not None else ""):
                if not ch.isspace() and ord(ch) not in cam:
                    missing_glyphs.append(f"OMML:{ch}(U+{ord(ch):04X})")
        check_chars = MATH_PROSE_CHARS | CJK_GEOM_CHARS | {"×", "·", "−"}
        for wr in doc_root.findall(f".//{{{W_NS}}}r"):
            txt = "".join(t.text or "" for t in wr.findall(f"{{{W_NS}}}t"))
            if not any(ch in check_chars for ch in txt):
                continue
            rfonts = wr.find(f"{{{W_NS}}}rPr/{{{W_NS}}}rFonts")
            ascii_f = rfonts.get(f"{{{W_NS}}}ascii", "Times New Roman") if rfonts is not None else "Times New Roman"
            ea_f = rfonts.get(f"{{{W_NS}}}eastAsia", "標楷體") if rfonts is not None else "標楷體"
            hint = rfonts.get(f"{{{W_NS}}}hint", "") if rfonts is not None else ""
            for ch in txt:
                if ch not in check_chars:
                    continue
                target_font = ea_f if (hint == "eastAsia" or ch in CJK_GEOM_CHARS) else ascii_f
                cmap = cmaps.get(target_font)
                if cmap is not None and ord(ch) not in cmap:
                    # Fallback if ASCII font is Cambria Math or Times New Roman covers Latin math
                    missing_glyphs.append(f"PROSE[{target_font}]:{ch}(U+{ord(ch):04X})")
        assert not missing_glyphs, f"{docx_path.name}: missing font glyphs: {missing_glyphs[:15]}"

    return {
        "omath": len(omaths),
        "omath_para": len(omath_paras),
        "missing_glyphs": len(missing_glyphs),
    }


if os.environ.get("TA_DOCX_MATH_SELF_TEST") == "1":
    pass

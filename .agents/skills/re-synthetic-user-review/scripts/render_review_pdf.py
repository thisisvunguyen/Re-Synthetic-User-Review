#!/usr/bin/env python3
"""Render a person-led Markdown review as a local PDF."""
import argparse
from io import BytesIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit
from xml.sax.saxutils import escape

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode
from PIL import Image as Raster
import reportlab
from reportlab.lib import colors
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable, Image, ListFlowable, ListItem, Paragraph, Table, TableStyle,
)

INK = "#172725"
REPORT_HEADER = "SMG Real Estate - Synthetic User Review"
TEAL = "#12605A"
MUTED = "#4C5F59"
LINE = "#D6DFDA"
PAPER = "#EAF3EF"
BACKGROUND = "#FAFBF9"
PAGE_WIDTH, PAGE_HEIGHT = 960, 540
MARGIN = 48
TOP, BOTTOM = 91, 49
PERSONA_ID = r"persona-[a-z0-9]+(?:-[a-z0-9]+)*"
FINDING_ID = r"finding-f[0-9]+"
SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL_ROOT / "references" / "review-template.md"
LOGO = SKILL_ROOT / "assets" / "brand" / "smg-logo.png"
CURRENT_OPENING = ("Review at a glance", "What to change first", "What helped",
                   "Whose perspective we used", "Which steps we could check")
CURRENT_CLOSING = ("Before the next prototype", "What was checked",
                   "Questions for a real-user check")
CURRENT_FIELDS = ("What happened.", "Why it matters.", "Imagined question",
                  "Suggested change.", "What to check with real users.")
AVENIR = Path("/System/Library/Fonts/Avenir Next.ttc")
FONT_DIR = Path(reportlab.__file__).parent / "fonts"
for weight, index, fallback in (
    ("Regular", 7, "Vera.ttf"), ("Medium", 5, "Vera.ttf"),
    ("Demi", 2, "VeraBd.ttf"), ("Italic", 4, "VeraIt.ttf"),
    ("BoldItalic", 3, "VeraBI.ttf"),
):
    font = TTFont(weight, str(AVENIR), subfontIndex=index) if AVENIR.is_file() else TTFont(
        weight, str(FONT_DIR / fallback))
    pdfmetrics.registerFont(font)
pdfmetrics.registerFontFamily("Regular", normal="Regular", bold="Demi",
                              italic="Italic", boldItalic="BoldItalic")


def style(name, **settings):
    return ParagraphStyle(name, fontName="Regular", textColor=INK, **settings)


BODY = style("Body", fontSize=13, leading=17, spaceAfter=9)
CAPTION = ParagraphStyle("Caption", parent=BODY, fontSize=11, leading=14,
                         textColor=MUTED, spaceBefore=4, spaceAfter=8)
META = ParagraphStyle("Metadata", parent=CAPTION, fontName="Medium")
QUOTE = ParagraphStyle("Quote", parent=BODY, fontName="Italic", leftIndent=10,
                       rightIndent=10, borderPadding=6, backColor=PAPER,
                       spaceBefore=1, spaceAfter=9)
HEADINGS = {
    1: ParagraphStyle("Title", parent=BODY, fontName="Medium", fontSize=34, leading=38,
                      spaceAfter=12, keepWithNext=True),
    2: ParagraphStyle("Section", parent=BODY, fontName="Medium", fontSize=24, leading=29,
                      spaceAfter=12, keepWithNext=True),
    3: ParagraphStyle("Finding", parent=BODY, fontName="Demi", fontSize=17, leading=21,
                      spaceBefore=3, spaceAfter=5, keepWithNext=True),
}
SMALL = ParagraphStyle("Label", parent=CAPTION, fontName="Demi",
                       textColor=TEAL, keepWithNext=True)
OVERVIEW_BODY = ParagraphStyle("OverviewBody", parent=BODY, fontSize=12.5, leading=16, spaceAfter=7)
LIST_BODY = ParagraphStyle("ListBody", parent=BODY, fontSize=12.5, leading=16, spaceAfter=5)
TABLE_BODY = ParagraphStyle("TableBody", parent=BODY, fontSize=12, leading=15, spaceAfter=0)
TABLE_HEADER = ParagraphStyle("TableHeader", parent=TABLE_BODY, fontName="Demi")
MOMENT_TITLE = ParagraphStyle("MomentTitle", parent=HEADINGS[3], fontName="Medium",
                              fontSize=24, leading=28, spaceAfter=9)
PERSONA_TITLE = ParagraphStyle("PersonaTitle", parent=HEADINGS[3], spaceBefore=0, spaceAfter=1)
PERSONA_LABEL = ParagraphStyle("PersonaLabel", parent=CAPTION, spaceBefore=0, spaceAfter=0)


def persona_link(node):
    if node.type == "link":
        href = node.attrGet("href") or ""
        if match := re.fullmatch(f"#({PERSONA_ID})", href):
            return match[1]
    return None


def persona_anchor(node):
    if node.type == "html_inline":
        if match := re.fullmatch(f'<a id="({PERSONA_ID})">', node.content):
            return match[1]
    return None


def finding_anchor(node):
    if node.type == "html_inline":
        if match := re.fullmatch(f'<a id="({FINDING_ID})">', node.content):
            return match[1]
    return None


def inline(nodes):
    parts = []
    for node in nodes:
        value = inline(node.children) if node.children else escape(node.content)
        if node.type == "strong":
            value = f"<b>{value}</b>"
        elif node.type == "em":
            value = f"<i>{value}</i>"
        elif node.type == "code_inline":
            value = f'<font name="Courier">{value}</font>'
        elif node.type == "link":
            href = node.attrGet("href") or ""
            if (persona_link(node) or re.fullmatch(f"#{FINDING_ID}", href)
                    or urlsplit(href).scheme in {"https", "http", "mailto"}):
                uri = escape(href, {'"': "&quot;"})
                value = f'<link href="{uri}" color="{TEAL}"><u>{value}</u></link>'
        elif node.type == "hardbreak":
            value = "<br/>"
        elif node.type == "softbreak":
            value = " "
        elif node.type == "html_inline":
            anchor = persona_anchor(node) or finding_anchor(node)
            value = f'<a name="{anchor}"/>' if anchor else ""
        elif node.type == "image":
            value = ""
        parts.append(value)
    return "".join(parts)


def local_image(node, source_dir):
    url = urlsplit(node.attrGet("src") or "")
    relative = Path(unquote(url.path))
    if url.scheme or url.netloc or relative.is_absolute():
        raise ValueError("Use a relative path to a local image.")
    path = (source_dir / relative).resolve()
    if not path.is_relative_to(source_dir):
        raise ValueError(f"Image path must stay inside the review folder: {relative}")
    return path, url.fragment


def screenshot(node, source_dir, width):
    path, crop = local_image(node, source_dir)
    with Raster.open(path) as original:
        if crop:
            if not crop.startswith("xywh="):
                raise ValueError(f"Invalid screenshot crop: {path.name}")
            x, y, w, h = map(int, crop[5:].split(","))
            if min(x, y) < 0 or min(w, h) < 1 or x + w > original.width or y + h > original.height:
                raise ValueError(f"Screenshot crop is outside the image: {path.name}")
            pixels = original.crop((x, y, x + w, y + h))
        else:
            pixels = original.copy()
        output = BytesIO()
        pixels.save(output, "PNG")
        output.seek(0)
    scale = min(width / pixels.width, 184 / pixels.height, .75)
    picture = Image(output, width=pixels.width * scale, height=pixels.height * scale)
    picture.hAlign = "LEFT"
    caption = Paragraph(escape(node.content), CAPTION)
    return Table([[[picture, caption]]], colWidths=[width], hAlign="LEFT",
                 spaceAfter=8, style=[
                     ("LEFTPADDING", (0, 0), (-1, -1), 0),
                     ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                 ])


class CircularPortrait(Flowable):
    def __init__(self, path, diameter, destination=None):
        super().__init__()
        self.path = str(path)
        self.width = self.height = diameter
        self.destination = destination
        with Raster.open(path) as original:
            scale = diameter / min(original.size)
            self.image_width = original.width * scale
            self.image_height = original.height * scale

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        clip = canvas.beginPath()
        radius = self.width / 2
        clip.circle(radius, radius, radius)
        canvas.clipPath(clip, stroke=0, fill=0)
        canvas.drawImage(self.path, (self.width - self.image_width) / 2,
                         (self.height - self.image_height) / 2, width=self.image_width,
                         height=self.image_height, mask="auto")
        canvas.restoreState()
        if self.destination:
            canvas.linkRect("", self.destination, (0, 0, self.width, self.height),
                            relative=1, thickness=0)


def portrait_row(portrait, details, width, space_after):
    portrait_column = portrait.width + 12
    row = Table([[portrait, details]], colWidths=[portrait_column, width - portrait_column], splitInRow=1,
                hAlign="LEFT", spaceAfter=space_after)
    row.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return row


def persona_heading(nodes, source_dir, width):
    avatar = nodes[0]
    path, _ = local_image(avatar, source_dir)
    details = [Paragraph(inline(nodes[1:]).strip(), PERSONA_TITLE)]
    if role := avatar.attrGet("title"):
        details.append(Paragraph(escape(role), PERSONA_LABEL))
    heading = portrait_row(CircularPortrait(path, 40), details, width, space_after=12)
    heading.keepWithNext = True
    return heading


def render_table(node, width):
    rows = []
    header_count = 0
    for group in node.children:
        for row in group.children:
            values = []
            for cell in row.children:
                value = inline(cell.children[0].children)
                values.append(Paragraph(value, TABLE_HEADER if group.type == "thead" else TABLE_BODY))
            rows.append(values)
            if group.type == "thead":
                header_count += 1
    count = len(rows[0])
    fractions = {2: (.32, .68), 4: (.21, .26, .24, .29)}
    widths = [width * part for part in fractions.get(count, [1 / count] * count)]
    table = Table(rows, colWidths=widths, repeatRows=header_count, splitInRow=1, hAlign="LEFT", spaceAfter=12)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, header_count - 1), colors.HexColor(PAPER)),
        ("LINEBELOW", (0, 0), (-1, -1), .45, colors.HexColor(LINE)),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


def flowables(nodes, source_dir, width, body_style=BODY, *, separate_missions=False):
    for node in nodes:
        if node.type == "heading":
            level = int(node.tag[1:])
            content = node.children[0].children
            if level == 2 and content and content[0].type == "image":
                yield persona_heading(content, source_dir, width)
            else:
                yield Paragraph(inline(content), HEADINGS.get(level, HEADINGS[3]))
        elif node.type == "paragraph":
            content = node.children[0].children
            has_portrait = content[0].type == "image"
            entry = content[1:] if has_portrait else content
            link_index = next((i for i, child in enumerate(entry) if persona_link(child)), None)
            if has_portrait and not entry:
                yield screenshot(content[0], source_dir, width)
                continue
            details = inline(entry).strip()
            if separate_missions and link_index is not None:
                name_and_role = inline(entry[:link_index + 1]).strip()
                mission_nodes = entry[link_index + 1:]
                if mission_nodes and mission_nodes[0].type in {"hardbreak", "softbreak"}:
                    mission_nodes = mission_nodes[1:]
                mission = inline(mission_nodes).strip()
                details = f"{name_and_role}<br/>{mission}" if mission else name_and_role
            paragraph = Paragraph(details, body_style)
            if has_portrait and link_index is not None:
                path, _ = local_image(content[0], source_dir)
                portrait = CircularPortrait(path, 30, persona_link(entry[link_index]))
                yield portrait_row(portrait, paragraph, width, space_after=9)
            else:
                yield paragraph
        elif node.type == "blockquote":
            yield from flowables(node.children, source_dir, width, QUOTE)
        elif node.type in {"bullet_list", "ordered_list"}:
            items = [ListItem(list(flowables(item.children, source_dir, width - 19, LIST_BODY))) for item in node.children]
            ordered = node.type == "ordered_list"
            yield ListFlowable(items, bulletType="1" if ordered else "bullet",
                               start=int(node.attrGet("start") or 1) if ordered else "bulletchar",
                               bulletFontName="Medium", bulletColor=colors.HexColor(TEAL),
                               bulletFontSize=9, leftIndent=19, spaceAfter=6)
        elif node.type == "table":
            yield render_table(node, width)
        elif node.type in {"fence", "code_block"}:
            yield Paragraph(escape(node.content).replace("\n", "<br/>"), body_style)
        elif node.type not in {"hr", "html_block"}:
            raise ValueError(f"Unsupported Markdown block: {node.type}")


def paragraph_text(node):
    return node.children[0].content if node.type == "paragraph" else ""


def require_fields(nodes, labels, section):
    """Check that the required fields are populated and appear in order."""
    position = 0
    for label in labels:
        prefix = f"**{label}**"
        for index in range(position, len(nodes)):
            value = paragraph_text(nodes[index])
            if not value.startswith(prefix):
                continue
            if label == "Imagined question":
                if value != prefix or index + 1 == len(nodes) or nodes[index + 1].type != "blockquote":
                    raise ValueError(f"In '{section}', follow '{label}' with a quoted question.")
            elif not value[len(prefix):].strip():
                raise ValueError(f"In '{section}', fill in '{label}'.")
            position = index + 1
            break
        else:
            raise ValueError(f"In '{section}', add '{label}' in the template order.")


def check_portraits(overview, headings, source_dir):
    entries = []
    for paragraph in overview:
        if paragraph.type != "paragraph":
            continue
        content = paragraph.children[0].children
        for child in content:
            if destination := persona_link(child):
                entries.append((destination, content[0], child))
    anchors = [[value for child in heading.walk() if (value := persona_anchor(child))]
               for heading in headings]
    destinations = [destination for destination, _, _ in entries]
    if (anchors != [[destination] for destination in destinations]
            or len(set(destinations)) != len(destinations)):
        raise ValueError("Link each overview persona to its own walkthrough, in the same order.")
    for (destination, overview_image, name_and_role), heading in zip(entries, headings):
        walkthrough_image = heading.children[0].children[0]
        if overview_image.type != "image" and walkthrough_image.type != "image":
            continue
        if (overview_image.type != "image" or walkthrough_image.type != "image"
                or local_image(overview_image, source_dir) != local_image(walkthrough_image, source_dir)):
            raise ValueError(f"Use the same portrait in the overview and walkthrough for '{destination}'.")
        role = walkthrough_image.attrGet("title")
        if not role or not inline(name_and_role.children).removesuffix("</b>").removesuffix(".").endswith(
            f" · {escape(role)}"
        ):
            raise ValueError(f"Use the same written role in the overview link and walkthrough for '{destination}'.")


def check_journey(nodes, title):
    marker = next((i for i, node in enumerate(nodes) if paragraph_text(node) == "**Journey.**"), None)
    if marker is None or marker + 1 >= len(nodes) or nodes[marker + 1].type != "ordered_list":
        raise ValueError(f"In '{title}', follow 'Journey.' with a numbered list of checked steps.")
    require_fields(nodes[:marker], ("Situation.",), title)
    steps = nodes[marker + 1].children
    if any(not any(paragraph_text(child).strip() for child in step.children) for step in steps):
        raise ValueError(f"In '{title}', describe the action and result for every journey step.")
    if len(steps) < 4:
        require_fields(nodes[marker + 2:], ("Coverage limit.",), title)


def check_walkthrough(nodes, title, archived_review=False, current=False):
    fields = CURRENT_FIELDS if current else ("What they see.", "Task outcome.", "What stands out.", "Imagined question",
              "Possible downside.", "Suggestion.")
    moments = [index for index, node in enumerate(nodes) if node.tag == "h3"]
    if not archived_review:
        check_journey(nodes[:moments[0]] if moments else nodes, title)
        if not moments:
            raise ValueError(f"In '{title}', put each finding under a short H3 heading.")
    if not moments:
        require_fields(nodes, ("Situation.", *fields), title)
        return
    require_fields(nodes[:moments[0]], ("Situation.",), title)
    for start, end in zip(moments, [*moments[1:], len(nodes)]):
        moment = nodes[start].children[0].content
        require_fields(nodes[start + 1:end], fields, f"{title} / {moment}")


def check_legacy_format(nodes, source_dir, archived_review=False):
    titles = [node for node in nodes if node.tag == "h1"]
    sections = [(index, node.children[0].content) for index, node in enumerate(nodes)
                if node.tag == "h2"]
    opening = ["Review at a glance", "Whose perspective we used", "What helped"]
    closing = ["What was checked", "Questions for a real-user check"]
    section_titles = [title for _, title in sections]
    if len(titles) != 1 or nodes[0] is not titles[0]:
        raise ValueError("Start the review with one H1 title.")
    if (len(sections) < 6 or section_titles[:3] != opening or section_titles[-2:] != closing
            or any(title in opening + closing for title in section_titles[3:-2])):
        raise ValueError("Use the standard section order with the walkthroughs between "
                         "'What helped' and 'What was checked'.")
    walkthrough_count = len(sections) - len(opening) - len(closing)
    if not archived_review and walkthrough_count < 5:
        raise ValueError(f"Use at least five linked walkthroughs. Found {walkthrough_count}.")
    glance = nodes[sections[0][0] + 1:sections[1][0]]
    require_fields(glance, ("Task.", "What happened in this run."), opening[0])
    overview = nodes[sections[1][0] + 1:sections[2][0]]
    check_portraits(overview, [nodes[index] for index, _ in sections[3:-2]], source_dir)
    for index, title in sections[3:-1]:
        previous = nodes[index - 1]
        if previous.type != "html_block" or previous.content.strip() != "<!-- pagebreak -->":
            raise ValueError(f"Start '{title}' on a new page using the template's page break.")
    for (start, title), (end, _) in zip(sections[3:-2], sections[4:-1]):
        check_walkthrough(nodes[start + 1:end], title, archived_review=archived_review)
    coverage_start, questions_start = sections[-2][0], sections[-1][0]
    coverage = nodes[coverage_start + 1:questions_start]
    table = next((node for node in coverage if node.type == "table"), None)
    if table is None or len(table.children[0].children[0].children) != 2 or len(table.children) < 2:
        raise ValueError("Include a two-column table with at least one checked step under 'What was checked'.")
    require_fields(coverage, ("Before building.",), closing[0])
    questions = nodes[questions_start + 1:]
    if not any(node.type == "ordered_list" for node in questions):
        raise ValueError("List at least one task or question under 'Questions for a real-user check'.")
    require_fields(questions, ("Review record.",), closing[1])


def sections_from(nodes):
    starts = [index for index, node in enumerate(nodes) if node.tag == "h2"]
    return [(nodes[start], nodes[start + 1:end])
            for start, end in zip(starts, [*starts[1:], len(nodes)])]


def section_name(section):
    return section[0].children[0].content


def check_current_format(nodes, sections, source_dir):
    names = [section_name(section) for section in sections]
    count = len(CURRENT_OPENING)
    if (tuple(names[:count]) != CURRENT_OPENING or tuple(names[-3:]) != CURRENT_CLOSING
            or any(name in CURRENT_OPENING + CURRENT_CLOSING for name in names[count:-3])):
        raise ValueError("Use the section order from the current report template.")
    walkthroughs = sections[count:-3]
    if len(walkthroughs) < 5:
        raise ValueError(f"Use at least five linked walkthroughs. Found {len(walkthroughs)}.")
    for index in [3, *range(count, len(sections) - 2)]:
        previous = sections[index-1][1]
        if not previous or previous[-1].content.strip() != "<!-- pagebreak -->":
            raise ValueError(f"Add the template page break before '{names[index]}'.")

    require_fields(sections[0][1], ("Task.", "What happened in this run."), names[0])
    check_portraits(sections[3][1], [heading for heading, _ in walkthroughs], source_dir)
    expected = [anchor for heading, _ in walkthroughs
                for child in heading.walk() if (anchor := persona_anchor(child))]
    matrix = checked_table(sections[4][1], 4, names[4])
    row_targets = [[value for node in row.children[0].walk() if (value := persona_link(node))]
                   for row in matrix.children[1].children]
    if row_targets != [[target] for target in expected]:
        raise ValueError("Give every person a linked row in the coverage table, in walkthrough order.")

    anchors = []
    for heading, body in walkthroughs:
        check_walkthrough(body, heading.children[0].content, current=True)
        anchors.extend(value for node in body if node.tag == "h3" for child in node.walk()
                       if (value := finding_anchor(child)))
    if len(anchors) != len(set(anchors)):
        raise ValueError("Give each linked finding a unique anchor.")
    priority_headings = [node for node in sections[1][1] if node.tag == "h3"]
    if len(priority_headings) > 3 or not any(node.type == "paragraph" for node in sections[1][1]):
        raise ValueError("Add up to three linked priorities or explain the next check in a paragraph.")
    priority_links = [node.attrGet("href")[1:] for block in sections[1][1]
                      for node in block.walk() if node.type == "link"
                      and re.fullmatch(f"#{FINDING_ID}", node.attrGet("href") or "")]
    if len(set(priority_links)) < len(priority_headings) or any(link not in anchors for link in priority_links):
        raise ValueError("Link each priority to a finding in a walkthrough.")

    if not any(node.type == "paragraph" for node in sections[-3][1]):
        raise ValueError("Explain the main decision before the next prototype.")
    checked_table(sections[-2][1], 2, names[-2])
    if not any(node.type == "ordered_list" for node in sections[-1][1]):
        raise ValueError("List at least one task or question for a real-user check.")
    require_fields(sections[-1][1], ("Review record.",), names[-1])


def checked_table(nodes, columns, section):
    table = next((node for node in nodes if node.type == "table"), None)
    if table is None or len(table.children) < 2 or len(table.children[0].children[0].children) != columns:
        raise ValueError(f"Include a {columns}-column table with at least one row under '{section}'.")
    return table


def moment_groups(body):
    starts = [i for i, node in enumerate(body) if node.tag == "h3"]
    if not starts:
        return [], [body]
    return body[:starts[0]], [body[start:end] for start, end in zip(starts, [*starts[1:], len(body)])]


def is_screenshot(node):
    return (node.type == "paragraph" and len(node.children[0].children) == 1
            and node.children[0].children[0].type == "image")


def title_paragraph(node, width):
    children = node.children[0].children
    value = inline(children)
    title_style = HEADINGS[1]
    if all(child.type == "text" for child in children):
        words = "".join(child.content for child in children).split()
        measure = lambda line: pdfmetrics.stringWidth(line, title_style.fontName, title_style.fontSize)
        if measure(" ".join(words)) > width:
            options = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
            balanced = [pair for pair in options if max(map(measure, pair)) <= width]
            if balanced:
                best = min(balanced, key=lambda pair: abs(measure(pair[0]) - measure(pair[1])))
                value = "<br/>".join(map(escape, best))
    return Paragraph(value, title_style)


def review_layout(nodes, source, directory, archived):
    if not nodes or nodes[0].tag != "h1" or sum(node.tag == "h1" for node in nodes) != 1:
        raise ValueError("Start the report with one H1 title.")
    placeholders = set(re.findall(r"\[[^\[\]\n]+\]", TEMPLATE.read_text(encoding="utf-8")))
    unfinished = placeholders.intersection(re.findall(r"\[[^\[\]\n]+\]", source))
    if unfinished:
        raise ValueError("Replace template prompts before delivery. First remaining prompt: "
                         + min(unfinished, key=source.index))
    sections = sections_from(nodes)
    names = [section_name(section) for section in sections]
    legacy = names[:3] == ["Review at a glance", "Whose perspective we used", "What helped"]
    if legacy:
        check_legacy_format(nodes, directory, archived_review=archived)
        glance, people, helped = sections[:3]
        priorities = matrix = next_step = None
        walkthroughs = sections[3:-2]
    else:
        check_current_format(nodes, sections, directory)
        glance, priorities, helped, people, matrix = sections[:5]
        next_step = sections[-3]
        walkthroughs = sections[5:-3]

    def convert(content, width):
        return list(flowables(content, directory, width))

    def full_section(section, width):
        return convert([section[0], *section[1]], width)

    metadata = [Paragraph(inline(nodes[1].children[0].children), META)] if nodes[1].type == "paragraph" else []
    first_divider = 359
    first_left = first_divider - MARGIN - 22
    first_right = PAGE_WIDTH - MARGIN - first_divider - 26
    title = [title_paragraph(nodes[0], first_left)]
    overview = [node for node in glance[1]
                if not paragraph_text(node).startswith("**What happened in this run.**")]
    outcome = [node for node in glance[1] if node not in overview]
    opening = metadata + title
    if priorities is not None:
        opening.extend(flowables(overview, directory, first_left, OVERVIEW_BODY))
        opening.append(Paragraph("What helped", HEADINGS[3]))
        opening.extend(flowables(helped[1], directory, first_left, OVERVIEW_BODY))
        decisions = full_section(priorities, first_right) + convert(outcome, first_right)
    else:
        opening += convert(glance[1], first_left)
        decisions = full_section(helped, first_right)
    pages = [(opening, decisions, first_divider, "Review at a glance")]

    people_divider = 358
    people_width = people_divider - MARGIN - 22
    matrix_width = PAGE_WIDTH - MARGIN - people_divider - 26
    people_heading = Paragraph("Who took which path", HEADINGS[2])
    people_entries = list(flowables(people[1], directory, people_width, separate_missions=True))
    pages.append(([people_heading, *people_entries],
                  full_section(matrix, matrix_width) if matrix else [],
                  people_divider, "People and journey coverage"))

    divider = 505
    note_width = divider - MARGIN - 22
    evidence_width = PAGE_WIDTH - MARGIN - divider - 26
    for heading, body in walkthroughs:
        journey, moments = moment_groups(body)
        profile = convert([heading], note_width)
        situation = [node for node in journey if paragraph_text(node).startswith("**Situation.**")]
        steps = [node for node in journey if node not in situation]
        for i, moment in enumerate(moments):
            evidence = [node for node in moment if is_screenshot(node)]
            notes = [node for node in moment if node not in evidence]
            left = profile.copy() if i == 0 else [
                Paragraph(escape(re.sub(r"<[^>]*>", "", inline(heading.children[0].children)).strip()),
                          META)]
            if i == 0:
                left.extend(convert(situation, note_width))
            if notes and notes[0].tag == "h3":
                title = inline(notes[0].children[0].children)
                if match := re.match(r"^(F[0-9]+) · (.+)$", title):
                    left.append(Paragraph(match[1], SMALL))
                    title = match[2]
                left.append(Paragraph(title, MOMENT_TITLE))
                notes = notes[1:]
            left.extend(convert(notes, note_width))
            right = []
            if evidence:
                right.extend([Paragraph("Prototype evidence", SMALL), *convert(evidence, evidence_width)])
            if i == 0:
                right.extend(convert(steps, evidence_width))
            pages.append((left, right, divider, "Walkthrough continued"))

    divider = 456
    close_left = divider - MARGIN - 22
    close_right = PAGE_WIDTH - MARGIN - divider - 26
    closing = full_section(next_step, close_left) if next_step else []
    closing.extend(full_section(sections[-2], close_left))
    pages.append((closing, full_section(sections[-1], close_right), divider, "Before the next prototype"))
    return pages


def page_rule(canvas, x, y, x2, y2):
    canvas.setStrokeColor(colors.HexColor(LINE))
    canvas.setLineWidth(.65)
    canvas.line(x, PAGE_HEIGHT - y, x2, PAGE_HEIGHT - y2)


def draw_frame(canvas, divider):
    right = PAGE_WIDTH - MARGIN
    canvas.setFillColor(colors.HexColor(BACKGROUND))
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, fill=1, stroke=0)
    canvas.drawImage(str(LOGO), MARGIN, PAGE_HEIGHT - 56, width=112, height=25,
                     preserveAspectRatio=True, anchor="w", mask="auto")
    canvas.setFillColor(colors.HexColor(MUTED))
    canvas.setFont("Demi", 10)
    canvas.drawRightString(right, PAGE_HEIGHT - 46, REPORT_HEADER)
    page_rule(canvas, MARGIN, 68, right, 68)
    page_rule(canvas, MARGIN, 503, right, 503)
    if divider is not None:
        page_rule(canvas, divider, TOP, divider, PAGE_HEIGHT - BOTTOM)
    canvas.drawString(MARGIN, 15, "Private SMG review")
    canvas.drawRightString(right, 15, f"{canvas.getPageNumber():02d}")


def draw_lane(canvas, blocks, x, width, top):
    y = PAGE_HEIGHT - top
    drew_content = False
    while blocks:
        block = blocks[0]
        space = block.getSpaceBefore()
        available = y - BOTTOM - space
        if available <= 0:
            break
        block_width, height = block.wrapOn(canvas, width, available)
        if block.getKeepWithNext() and len(blocks) > 1 and y < PAGE_HEIGHT - top:
            after = available - height - block.getSpaceAfter()
            following = blocks[1]
            _, following_height = following.wrapOn(canvas, width, max(1, after))
            minimum = (2 * following.style.leading
                       if isinstance(following, Paragraph) else 34)
            if after < min(following_height, minimum) + following.getSpaceBefore():
                break
        if height > available:
            pieces = block.splitOn(canvas, width, available)
            if len(pieces) < 2:
                break
            blocks[:1] = pieces
            continue
        y -= space + height
        block.drawOn(canvas, x, y, _sW=width - block_width)
        y -= block.getSpaceAfter()
        blocks.pop(0)
        drew_content = True
    return drew_content


def draw_columns(canvas, left, right, divider, label):
    left_width = divider - MARGIN - 22
    right_edge = divider + 26
    right_width = PAGE_WIDTH - MARGIN - right_edge
    continued = False
    while left or right:
        draw_frame(canvas, divider if right else None)
        top = TOP
        if continued:
            continuation = Paragraph(escape(f"{label} · Continued"), META)
            continuation.wrapOn(canvas, left_width, 23)
            continuation.drawOn(canvas, MARGIN, PAGE_HEIGHT - TOP - 14)
            top += 23
        drew_left = draw_lane(canvas, left, MARGIN, left_width, top)
        drew_right = draw_lane(canvas, right, right_edge, right_width, top)
        if not (drew_left or drew_right):
            raise ValueError(f"A block in '{label}' is too large. Shorten it or crop its image.")
        canvas.showPage()
        continued = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-format", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--validate-only", action="store_true",
                        help="Check the Markdown and its referenced images without writing a PDF")
    parser.add_argument("--archived-review", action="store_true",
                        help="Re-export a completed review created before v0.17")
    parser.add_argument("source", type=Path, help="The completed review Markdown")
    parser.add_argument("output", type=Path, nargs="?", help="The destination PDF")
    args = parser.parse_args()
    source = args.source.resolve()
    if args.validate_only and args.output:
        parser.error("Omit the PDF destination with --validate-only.")
    if not args.validate_only and (not args.output or args.output.suffix.lower() != ".pdf"
                                   or source == args.output.resolve()):
        parser.error("Choose a separate destination with a .pdf extension.")
    markdown = MarkdownIt("commonmark", {"html": True}).enable("table")
    try:
        content = source.read_text(encoding="utf-8")
        tree = SyntaxTreeNode(markdown.parse(content))
        layout = review_layout(tree.children, content, source.parent, args.archived_review)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.validate_only:
        return
    try:
        with TemporaryDirectory(dir=args.output.parent) as temporary:
            draft = Path(temporary) / args.output.name
            canvas = Canvas(str(draft), pagesize=(PAGE_WIDTH, PAGE_HEIGHT))
            canvas.setTitle(tree.children[0].children[0].content)
            canvas.setSubject(REPORT_HEADER)
            for left, right, divider, label in layout:
                draw_columns(canvas, left, right, divider, label)
            canvas.save()
            draft.replace(args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()


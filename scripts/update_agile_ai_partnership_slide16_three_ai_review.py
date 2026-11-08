#!/usr/bin/env python3
"""Add Claude Code and the three-AI review message to display slide 16.

The working deck stores each page as a full-slide PNG.  Slide 16 also has a
separate clickable public-link overlay.  This script replaces only the
background PNG for display slide 16, preserving the link, slide order, notes,
and every other presentation member.
"""

from __future__ import annotations

import hashlib
import posixpath
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[1]
PRESENTATION = ROOT / "presentation" / "Agile_AI_Partnership.pptx"
PREVIEW = (
    ROOT
    / "presentation"
    / "assets"
    / "Agile_AI_Partnership_16P_ThreeAIReview.png"
)

DISPLAY_SLIDE_NUMBER = 16
EXPECTED_SIZE = (1376, 768)

REGULAR_FONT = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
BOLD_FONT = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")

INK = (20, 21, 24, 255)
NAVY = (45, 41, 95, 255)
GOLD = (201, 145, 60, 255)
CLAUDE = (190, 104, 72, 255)
CYAN = (76, 169, 192, 255)
SLATE = (79, 87, 99, 255)
WHITE = (255, 255, 255, 255)
PANEL = (237, 239, 242, 255)
CLAUDE_PANEL = (248, 238, 233, 255)

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(BOLD_FONT if bold else REGULAR_FONT), size)


def locate_display_slide_background(
    archive: zipfile.ZipFile, display_number: int
) -> tuple[str, str]:
    presentation = ET.fromstring(archive.read("ppt/presentation.xml"))
    presentation_rels = ET.fromstring(
        archive.read("ppt/_rels/presentation.xml.rels")
    )
    presentation_targets = {
        relation.attrib["Id"]: relation.attrib["Target"]
        for relation in presentation_rels.findall(f"{{{NS_REL}}}Relationship")
    }
    slide_ids = list(presentation.find(f"{{{NS_P}}}sldIdLst"))
    if not 1 <= display_number <= len(slide_ids):
        raise SystemExit(
            f"Display slide {display_number} is outside the "
            f"{len(slide_ids)}-slide deck"
        )

    relation_id = slide_ids[display_number - 1].attrib[f"{{{NS_R}}}id"]
    slide_member = posixpath.normpath(
        posixpath.join("ppt", presentation_targets[relation_id])
    )
    slide_rels_member = posixpath.join(
        posixpath.dirname(slide_member),
        "_rels",
        posixpath.basename(slide_member) + ".rels",
    )

    slide = ET.fromstring(archive.read(slide_member))
    first_picture = slide.find(f".//{{{NS_P}}}pic")
    if first_picture is None:
        raise SystemExit(f"{slide_member} has no background picture")
    blip = first_picture.find(f"./{{{NS_P}}}blipFill/{{{NS_A}}}blip")
    if blip is None:
        raise SystemExit(f"{slide_member} has no embedded image reference")
    image_relation_id = blip.attrib[f"{{{NS_R}}}embed"]

    slide_rels = ET.fromstring(archive.read(slide_rels_member))
    matches = [
        relation
        for relation in slide_rels.findall(f"{{{NS_REL}}}Relationship")
        if relation.attrib.get("Id") == image_relation_id
    ]
    if len(matches) != 1:
        raise SystemExit(
            f"Expected one background relationship for {image_relation_id}, "
            f"found {len(matches)}"
        )
    media_member = posixpath.normpath(
        posixpath.join(posixpath.dirname(slide_member), matches[0].attrib["Target"])
    )
    return slide_member, media_member


def make_paper_background(size: tuple[int, int]) -> Image.Image:
    """Create a deterministic match for the deck's warm paper background."""
    width, height = size
    yy, xx = np.mgrid[0:height, 0:width]
    x_ratio = xx / max(1, width - 1)
    y_ratio = yy / max(1, height - 1)

    # Bilinear corner colors sampled from the original page.  The cross term
    # keeps the lower edge aligned with the untouched footer on repeat runs.
    plane = np.empty((height, width, 3), dtype=np.float64)
    for channel, (top_left, top_right, bottom_left, bottom_right) in enumerate(
        (
            (245, 240, 239, 239),
            (239, 236, 235, 235),
            (227, 224, 223, 223),
        )
    ):
        top = top_left + (top_right - top_left) * x_ratio
        bottom = bottom_left + (bottom_right - bottom_left) * x_ratio
        plane[:, :, channel] = top + (bottom - top) * y_ratio

    rng = np.random.default_rng(20260820)
    plane += rng.normal(0.0, 0.72, (height, width))[:, :, None]
    rebuilt = np.clip(plane, 0, 255).astype(np.uint8)
    return Image.fromarray(rebuilt, mode="RGB").filter(ImageFilter.GaussianBlur(0.2))


def clean_content_area(image: Image.Image) -> Image.Image:
    image = image.convert("RGBA")
    patch = make_paper_background((EXPECTED_SIZE[0], 704)).convert("RGBA")
    image.paste(patch, (0, 0))
    return image


def draw_terminal_icon(
    image: Image.Image, box: tuple[int, int, int, int], accent: tuple[int, int, int, int]
) -> None:
    draw = ImageDraw.Draw(image, "RGBA")
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=10, fill=WHITE, outline=NAVY, width=4)
    draw.rounded_rectangle((x0, y0, x1, y0 + 20), radius=8, fill=NAVY)
    draw.rectangle((x0, y0 + 11, x1, y0 + 20), fill=NAVY)
    for index, color in enumerate((CLAUDE, GOLD, WHITE)):
        cx = x0 + 12 + index * 11
        draw.ellipse((cx - 3, y0 + 7, cx + 3, y0 + 13), fill=color)
    draw.text(
        ((x0 + x1) / 2, y0 + 49),
        ">_",
        font=font(28, bold=True),
        fill=accent,
        anchor="mm",
    )


def draw_document_icon(
    image: Image.Image, box: tuple[int, int, int, int], accent: tuple[int, int, int, int]
) -> None:
    draw = ImageDraw.Draw(image, "RGBA")
    x0, y0, x1, y1 = box
    paper = (
        (x0 + 9, y0 + 4),
        (x1 - 24, y0 + 4),
        (x1 - 8, y0 + 20),
        (x1 - 8, y1 - 8),
        (x0 + 9, y1 - 8),
    )
    draw.polygon(paper, fill=WHITE, outline=NAVY)
    draw.line(paper + (paper[0],), fill=NAVY, width=4, joint="curve")
    draw.line((x1 - 24, y0 + 5, x1 - 24, y0 + 21, x1 - 8, y0 + 21), fill=NAVY, width=3)
    for index, width in enumerate((29, 39, 31)):
        y = y0 + 31 + index * 11
        draw.rounded_rectangle((x0 + 20, y, x0 + 20 + width, y + 4), radius=2, fill=accent if index == 0 else NAVY)
    draw.ellipse((x1 - 34, y1 - 36, x1 - 2, y1 - 4), fill=NAVY)
    draw.text((x1 - 18, y1 - 20), "C", font=font(18, bold=True), fill=WHITE, anchor="mm")


def draw_code_icon(
    image: Image.Image, box: tuple[int, int, int, int], accent: tuple[int, int, int, int]
) -> None:
    draw = ImageDraw.Draw(image, "RGBA")
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=9, fill=WHITE, outline=NAVY, width=4)
    draw.rounded_rectangle((x0, y0, x1, y0 + 19), radius=7, fill=NAVY)
    draw.rectangle((x0, y0 + 10, x1, y0 + 19), fill=NAVY)
    for index, color in enumerate((GOLD, WHITE, CLAUDE)):
        cx = x0 + 11 + index * 10
        draw.ellipse((cx - 2, y0 + 7, cx + 2, y0 + 11), fill=color)
    draw.text(((x0 + x1) / 2, y0 + 42), "</>", font=font(22, bold=True), fill=NAVY, anchor="mm")
    draw.rounded_rectangle((x0 + 18, y1 - 20, x0 + 39, y1 - 16), radius=2, fill=accent)
    draw.rounded_rectangle((x0 + 44, y1 - 20, x0 + 59, y1 - 16), radius=2, fill=NAVY)
    draw.rounded_rectangle((x0 + 27, y1 - 11, x0 + 50, y1 - 7), radius=2, fill=accent)


def draw_card(
    image: Image.Image,
    *,
    box: tuple[int, int, int, int],
    number: str,
    title: str,
    vendor: str,
    role: str,
    bullets: tuple[str, str],
    accent: tuple[int, int, int, int],
    panel_fill: tuple[int, int, int, int],
    icon: str,
    highlighted: bool = False,
) -> None:
    draw = ImageDraw.Draw(image, "RGBA")
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(
        (x0 + 4, y0 + 7, x1 + 4, y1 + 7),
        radius=18,
        fill=(218, 216, 211, 255),
    )
    border = accent if highlighted else (218, 217, 213, 255)
    border_width = 3 if highlighted else 2
    draw.rounded_rectangle(
        box,
        radius=18,
        fill=WHITE,
        outline=border,
        width=border_width,
    )
    draw.rounded_rectangle(
        (x0 + 18, y0 + 10, x1 - 18, y0 + 16), radius=3, fill=accent
    )

    icon_box = (x0 + 23, y0 + 26, x0 + 99, y0 + 102)
    if icon == "terminal":
        draw_terminal_icon(image, icon_box, accent)
    elif icon == "document":
        draw_document_icon(image, icon_box, accent)
    elif icon == "code":
        draw_code_icon(image, icon_box, accent)
    else:
        raise ValueError(f"Unknown card icon: {icon}")
    draw = ImageDraw.Draw(image, "RGBA")

    title_x = x0 + 116
    if vendor:
        draw.text(
            (title_x, y0 + 25),
            vendor,
            font=font(14, bold=True),
            fill=accent,
            anchor="lt",
        )
        title_y = y0 + 45
    else:
        title_y = y0 + 43
    title_size = 29 if title == "VS Code Codex" else 31
    draw.text(
        (title_x, title_y),
        title,
        font=font(title_size, bold=True),
        fill=INK,
        anchor="lt",
    )

    badge_box = (x1 - 53, y0 + 8, x1 - 23, y0 + 38)
    draw.ellipse(badge_box, fill=accent)
    draw.text(
        ((badge_box[0] + badge_box[2]) / 2, (badge_box[1] + badge_box[3]) / 2),
        number,
        font=font(12, bold=True),
        fill=WHITE,
        anchor="mm",
    )

    role_box = (x0 + 22, y0 + 119, x1 - 22, y0 + 162)
    role_fill = tuple(round(channel * 0.16 + 255 * 0.84) for channel in accent[:3]) + (255,)
    draw.rounded_rectangle(role_box, radius=20, fill=role_fill, outline=accent, width=2)
    draw.text(
        ((role_box[0] + role_box[2]) / 2, (role_box[1] + role_box[3]) / 2),
        role,
        font=font(18, bold=True),
        fill=INK,
        anchor="mm",
    )

    body_box = (x0 + 22, y0 + 179, x1 - 22, y1 - 24)
    draw.rounded_rectangle(body_box, radius=13, fill=panel_fill)
    draw.text(
        (body_box[0] + 20, body_box[1] + 17),
        "主な役割",
        font=font(13, bold=True),
        fill=SLATE,
        anchor="lt",
    )
    bullet_size = 19 if highlighted else 20
    for index, bullet in enumerate(bullets):
        cy = body_box[1] + 76 + index * 91
        draw.ellipse(
            (body_box[0] + 20, cy - 15, body_box[0] + 50, cy + 15),
            fill=accent,
        )
        draw.text(
            (body_box[0] + 35, cy),
            "✓",
            font=font(17, bold=True),
            fill=WHITE,
            anchor="mm",
        )
        draw.text(
            (body_box[0] + 65, cy),
            bullet,
            font=font(bullet_size, bold=True),
            fill=INK,
            anchor="lm",
        )


def draw_point_band(image: Image.Image) -> None:
    draw = ImageDraw.Draw(image, "RGBA")
    band = (65, 620, 1311, 696)
    draw.rounded_rectangle(
        (band[0] + 3, band[1] + 5, band[2] + 3, band[3] + 5),
        radius=17,
        fill=(218, 216, 211, 255),
    )
    draw.rounded_rectangle(band, radius=17, fill=NAVY)
    draw.rounded_rectangle((86, 641, 173, 675), radius=17, fill=GOLD)
    draw.text((129.5, 658), "POINT", font=font(14, bold=True), fill=WHITE, anchor="mm")
    draw.text(
        (195, 655),
        "3つの頭脳で相互レビュー",
        font=font(25, bold=True),
        fill=WHITE,
        anchor="lm",
    )
    draw.line((509, 640, 509, 677), fill=(117, 112, 154, 255), width=2)
    draw.text(
        (536, 655),
        "見落とし・思い込み・偏りを補い合う",
        font=font(20, bold=True),
        fill=(236, 203, 147, 255),
        anchor="lm",
    )

    node_xs = (1038, 1125, 1212)
    node_colors = (GOLD, CLAUDE, CYAN)
    for index, (node_x, color) in enumerate(zip(node_xs, node_colors), start=1):
        draw.ellipse((node_x - 20, 638, node_x + 20, 678), fill=color)
        draw.text(
            (node_x, 658),
            str(index),
            font=font(16, bold=True),
            fill=WHITE,
            anchor="mm",
        )
    for arrow_x in (1081.5, 1168.5):
        draw.text(
            (arrow_x, 657),
            "↔",
            font=font(21, bold=True),
            fill=WHITE,
            anchor="mm",
        )


def make_slide_image(original: Image.Image) -> Image.Image:
    if original.size != EXPECTED_SIZE:
        raise SystemExit(f"Unexpected slide image size: {original.size}")

    image = clean_content_area(original.convert("RGBA"))
    draw = ImageDraw.Draw(image, "RGBA")

    draw.text(
        (60, 43),
        "3つのAI相棒が、役割を越えてレビューし合う。",
        font=font(48, bold=True),
        fill=INK,
        anchor="lt",
    )
    draw.rounded_rectangle((62, 112, 154, 118), radius=3, fill=GOLD)
    draw.text(
        (171, 104),
        "ビジネスから実装・基盤まで、役割分担と横断レビューでつなぐ",
        font=font(19, bold=True),
        fill=SLATE,
        anchor="lt",
    )

    cards = (
        {
            "box": (65, 160, 439, 599),
            "number": "1",
            "title": "M365 Copilot",
            "vendor": "",
            "role": "ビジネス・要件",
            "bullets": ("会議・要件を整理し可視化", "評価結果を集計・分析"),
            "accent": GOLD,
            "panel_fill": PANEL,
            "icon": "document",
        },
        {
            "box": (501, 160, 875, 599),
            "number": "2",
            "title": "Claude Code",
            "vendor": "Anthropic",
            "role": "ビジネス〜コード・インフラ横断",
            "bullets": (
                "要件〜実装・基盤を横断支援",
                "他AIの成果物をレビュー・補完",
            ),
            "accent": CLAUDE,
            "panel_fill": CLAUDE_PANEL,
            "icon": "terminal",
            "highlighted": True,
        },
        {
            "box": (937, 160, 1311, 599),
            "number": "3",
            "title": "VS Code Codex",
            "vendor": "",
            "role": "コード・インフラ",
            "bullets": (
                "マニフェスト／設定を作成",
                "API実装とテスト観点を確認",
            ),
            "accent": CYAN,
            "panel_fill": PANEL,
            "icon": "code",
        },
    )
    for card in cards:
        draw_card(image, **card)

    draw = ImageDraw.Draw(image, "RGBA")
    for x in (470, 906):
        draw.text(
            (x, 323),
            "↔",
            font=font(30, bold=True),
            fill=GOLD,
            anchor="mm",
        )

    draw_point_band(image)
    footer_paper = Image.new("RGBA", image.size, (239, 235, 223, 255))
    return Image.alpha_composite(footer_paper, image).convert("RGB")


def replace_zip_member(
    source: Path, output: Path, member: str, payload: bytes
) -> None:
    replaced = 0
    with zipfile.ZipFile(source, "r") as src, zipfile.ZipFile(output, "w") as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == member:
                data = payload
                replaced += 1
            dst.writestr(info, data)
    if replaced != 1:
        output.unlink(missing_ok=True)
        raise SystemExit(f"Expected one ZIP member named {member}, found {replaced}")


def validate_output(source: Path, output: Path, changed_member: str) -> None:
    with zipfile.ZipFile(source, "r") as src, zipfile.ZipFile(output, "r") as dst:
        if dst.testzip() is not None:
            raise SystemExit("Updated deck contains an invalid ZIP member")
        if src.namelist() != dst.namelist():
            raise SystemExit("Presentation archive membership changed unexpectedly")
        changed = [
            member
            for member in src.namelist()
            if hashlib.sha256(src.read(member)).digest()
            != hashlib.sha256(dst.read(member)).digest()
        ]
        if changed != [changed_member]:
            raise SystemExit(f"Unexpected changed members: {changed}")
        image = Image.open(dst.open(changed_member))
        image.load()
        if image.size != EXPECTED_SIZE:
            raise SystemExit(f"Updated slide image size changed: {image.size}")
        for member in dst.namelist():
            if member.endswith((".xml", ".rels")):
                ET.fromstring(dst.read(member))


def temporary_path(parent: Path, stem: str) -> Path:
    with tempfile.NamedTemporaryFile(
        prefix=f".{stem}.", suffix=".pptx", dir=parent, delete=False
    ) as temporary:
        return Path(temporary.name)


def build() -> Path:
    if not PRESENTATION.exists():
        raise SystemExit(f"Presentation not found: {PRESENTATION}")
    lock = PRESENTATION.parent / f"~${PRESENTATION.name}"
    if lock.exists():
        raise SystemExit(f"PowerPoint appears to be open; close it first: {lock}")
    if not REGULAR_FONT.exists() or not BOLD_FONT.exists():
        raise SystemExit("Noto Sans CJK fonts are required")

    with zipfile.ZipFile(PRESENTATION, "r") as archive:
        slide_member, background_member = locate_display_slide_background(
            archive, DISPLAY_SLIDE_NUMBER
        )
        current_payload = archive.read(background_member)
        original = Image.open(BytesIO(current_payload))
        original.load()

    updated = make_slide_image(original)
    buffer = BytesIO()
    updated.save(buffer, format="PNG", optimize=True)
    payload = buffer.getvalue()

    if hashlib.sha256(payload).digest() == hashlib.sha256(current_payload).digest():
        PREVIEW.parent.mkdir(parents=True, exist_ok=True)
        updated.save(PREVIEW, format="PNG", optimize=True)
        print(PRESENTATION)
        print(f"preview={PREVIEW}")
        print(
            f"display_slide={DISPLAY_SLIDE_NUMBER} slide_member={slide_member} "
            f"background_member={background_member} already_current=true changed=false"
        )
        return PRESENTATION

    presentation_temp = temporary_path(PRESENTATION.parent, PRESENTATION.stem)
    try:
        replace_zip_member(PRESENTATION, presentation_temp, background_member, payload)
        validate_output(PRESENTATION, presentation_temp, background_member)

        PREVIEW.parent.mkdir(parents=True, exist_ok=True)
        updated.save(PREVIEW, format="PNG", optimize=True)
        presentation_temp.chmod(0o644)
        presentation_temp.replace(PRESENTATION)
    finally:
        presentation_temp.unlink(missing_ok=True)

    print(PRESENTATION)
    print(f"preview={PREVIEW}")
    print(
        f"display_slide={DISPLAY_SLIDE_NUMBER} slide_member={slide_member} "
        f"background_member={background_member} release_publish_required=true"
    )
    return PRESENTATION


if __name__ == "__main__":
    build()

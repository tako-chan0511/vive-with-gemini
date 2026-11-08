#!/usr/bin/env python3
"""Insert a concrete Gemini 3.1 Agent + Lambda prompt example after slide 10.

The working PowerPoint is intentionally ignored by Git.  This script keeps the
existing full-slide-image design, creates a matching review asset, and inserts
one new slide directly after the current display slide 10.  It edits the OOXML
package without requiring python-pptx so the operation remains reproducible
after a VS Code / WSL restart.
"""

from __future__ import annotations

import hashlib
import os
import posixpath
import re
import shutil
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
PRESENTATION = ROOT / "presentation" / "Agile_AI_Partnership.pptx"
PREVIEW = (
    ROOT
    / "presentation"
    / "assets"
    / "Agile_AI_Partnership_11P_Lambda_Prompt_Example.png"
)
BACKUP = Path("/tmp") / "Agile_AI_Partnership.before-lambda-prompt-insert.pptx"
REFRESH_BACKUP = (
    Path("/tmp") / "Agile_AI_Partnership.before-lambda-prompt-refresh.pptx"
)
LOCK_FILE = PRESENTATION.parent / "~$Agile_AI_Partnership.pptx"

INSERT_AFTER_DISPLAY_NUMBER = 10
EXPECTED_INITIAL_SLIDES = 21
EXPECTED_FINAL_SLIDES = 22
SLIDE_MARKER = "LambdaPromptExample_Background"
PUBLIC_URL = (
    "https://tako-chan0511.github.io/vive-with-gemini/"
    "ai-agile-vive-with-gemini-5-2.html"
)

IMAGE_W = 1376
IMAGE_H = 768
IMAGE_SIZE = (IMAGE_W, IMAGE_H)

REGULAR_FONT = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
BOLD_FONT = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")

CREAM_TOP = (249, 247, 241)
CREAM_BOTTOM = (242, 237, 227)
NAVY = (40, 36, 87)
GOLD = (202, 148, 70)
SLATE = (81, 94, 110)
GREEN = (128, 163, 150)
PALE_GOLD = (248, 240, 222)
PALE_NAVY = (241, 239, 248)
PALE_GREEN = (237, 244, 240)
NAV_LINE = (216, 201, 172)
WHITE = (255, 255, 255)

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"
NS_CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
NS_DC = "http://purl.org/dc/elements/1.1/"
NS_DCTERMS = "http://purl.org/dc/terms/"
NS_XSI = "http://www.w3.org/2001/XMLSchema-instance"
NS_EP = (
    "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
)
NS_VT = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"

REL_SLIDE = f"{NS_R}/slide"
REL_IMAGE = f"{NS_R}/image"
REL_HYPERLINK = f"{NS_R}/hyperlink"
SLIDE_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
)


def font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(BOLD_FONT if bold else REGULAR_FONT), size)


def centered_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    text_font: ImageFont.FreeTypeFont,
    fill,
) -> None:
    draw.text(xy, text, font=text_font, fill=fill, anchor="mm")


def base_canvas() -> Image.Image:
    image = Image.new("RGB", IMAGE_SIZE)
    draw = ImageDraw.Draw(image)
    for y in range(IMAGE_H):
        ratio = y / (IMAGE_H - 1)
        color = tuple(
            round(top + (bottom - top) * ratio)
            for top, bottom in zip(CREAM_TOP, CREAM_BOTTOM)
        )
        draw.line((0, y, IMAGE_W, y), fill=color)
    return image


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
    *,
    fill=GOLD,
    width: int = 4,
    head: int = 11,
) -> None:
    x0, y0 = start
    x1, y1 = end
    draw.line((x0, y0, x1 - head, y1), fill=fill, width=width)
    draw.polygon(
        ((x1, y1), (x1 - head, y1 - head // 2), (x1 - head, y1 + head // 2)),
        fill=fill,
    )


def draw_file_row(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    *,
    badge: str,
    path: str,
    label: str,
) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=12, fill=WHITE, outline=(221, 191, 145), width=2)
    draw.rounded_rectangle(
        (x0 + 12, y0 + 8, x0 + 52, y1 - 8), radius=8, fill=GOLD
    )
    centered_text(
        draw,
        (x0 + 32, (y0 + y1) / 2),
        badge,
        font(10, bold=True),
        WHITE,
    )
    draw.text((x0 + 65, y0 + 5), path, font=font(14, bold=True), fill=NAVY)
    draw.text((x0 + 65, y0 + 25), label, font=font(11), fill=SLATE)


def draw_output_row(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    *,
    badge: str,
    filename: str,
    description: str,
) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=12, fill=WHITE, outline=(174, 198, 187), width=2)
    draw.rounded_rectangle(
        (x0 + 12, y0 + 12, x0 + 58, y1 - 12), radius=9, fill=GREEN
    )
    centered_text(
        draw,
        (x0 + 35, (y0 + y1) / 2),
        badge,
        font(11, bold=True),
        WHITE,
    )
    draw.text((x0 + 72, y0 + 8), filename, font=font(15, bold=True), fill=NAVY)
    draw.text((x0 + 72, y0 + 31), description, font=font(12), fill=SLATE)


def make_lambda_example_image(output: Path) -> None:
    image = base_canvas()
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle((64, 35, 326, 70), radius=17, fill=NAVY)
    centered_text(
        draw,
        (195, 52),
        "PROJECT 01  /  CONCRETE CASE",
        font(13, bold=True),
        WHITE,
    )
    draw.line((64, 88, 150, 88), fill=GOLD, width=5)
    draw.text(
        (64, 112),
        "具体例：規約はAgentへ。開発者は「今回のLambda仕様」だけを入力。",
        font=font(32, bold=True),
        fill=(21, 21, 20),
    )
    draw.text(
        (65, 161),
        "規約・各種仕様・実動作テンプレートを事前ロードし、今回の仕様は自然言語で伝える。",
        font=font(17),
        fill=SLATE,
    )
    draw.rounded_rectangle((1025, 148, 1308, 181), radius=16, fill=GOLD)
    centered_text(
        draw,
        (1166, 164),
        "公開用の架空例／実案件情報は非掲載",
        font(12, bold=True),
        WHITE,
    )

    left = (50, 210, 367, 634)
    middle = (400, 210, 922, 634)
    right = (955, 210, 1326, 634)
    draw.rounded_rectangle(left, radius=20, fill=PALE_GOLD, outline=GOLD, width=3)
    draw.rounded_rectangle(middle, radius=20, fill=PALE_NAVY, outline=NAVY, width=3)
    draw.rounded_rectangle(right, radius=20, fill=PALE_GREEN, outline=GREEN, width=3)

    draw.rounded_rectangle((50, 210, 367, 257), radius=20, fill=GOLD)
    draw.rectangle((50, 237, 367, 257), fill=GOLD)
    centered_text(
        draw,
        (208, 233),
        "① Agentへの入力",
        font(18, bold=True),
        WHITE,
    )
    draw.text(
        (72, 270),
        "規約・アーキテクチャ（例示）",
        font=font(13, bold=True),
        fill=NAVY,
    )
    rule_rows = (
        ("設", "rules/design.md", "設計規約"),
        ("実", "rules/coding.md", "コーディング規約"),
        ("試", "rules/test.md", "テスト規約"),
        ("名", "rules/naming.md", "命名規約"),
        ("構", "architecture/system.md", "アーキテクチャ"),
    )
    y = 292
    for badge, path, label in rule_rows:
        draw_file_row(
            draw,
            (72, y, 345, y + 44),
            badge=badge,
            path=path,
            label=label,
        )
        y += 49
    draw.rounded_rectangle((72, 544, 345, 620), radius=13, fill=NAVY)
    draw.rounded_rectangle((84, 555, 126, 609), radius=10, fill=GOLD)
    centered_text(
        draw,
        (105, 582),
        "Σ",
        font(22, bold=True),
        WHITE,
    )
    draw.text(
        (138, 551),
        "各種仕様＋Lambdaテンプレート",
        font=font(13, bold=True),
        fill=WHITE,
    )
    draw.text(
        (138, 574),
        "コーディング規約に準拠した",
        font=font(11),
        fill=(230, 226, 241),
    )
    draw.text(
        (138, 595),
        "実際に動作する実装＋テスト",
        font=font(12, bold=True),
        fill=(245, 199, 128),
    )

    draw.rounded_rectangle((400, 210, 922, 257), radius=20, fill=NAVY)
    draw.rectangle((400, 237, 922, 257), fill=NAVY)
    centered_text(
        draw,
        (661, 233),
        "② 今回のLambda仕様（自然言語）",
        font(16, bold=True),
        WHITE,
    )
    prompt_box = (424, 277, 898, 541)
    draw.rounded_rectangle(
        prompt_box, radius=14, fill=(252, 251, 248), outline=(184, 180, 203), width=2
    )
    draw.line((445, 294, 445, 523), fill=GOLD, width=4)
    prompt_lines = (
        ("@Lambda実装Agent", 18, True, NAVY),
        ("顧客を登録するLambdaを実装してください。", 16, True, NAVY),
        ("・名前とメールアドレスを受け取ってください。", 15, False, NAVY),
        ("・入力内容を確認してください。", 15, False, NAVY),
        ("・問題がなければPostgreSQLへ登録してください。", 14, False, NAVY),
        ("・成功／入力不備／重複／内部エラーを区別してください。", 14, False, NAVY),
        ("・不足や矛盾は、実装前に質問してください。", 14, False, NAVY),
        ("出力: 実装 / pytest / 設計メモ / 自己レビュー", 14, True, GOLD),
    )
    line_y = 291
    for text, size, bold, color in prompt_lines:
        draw.text((463, line_y), text, font=font(size, bold=bold), fill=color)
        line_y += 31
    draw.rounded_rectangle((424, 562, 898, 613), radius=14, fill=NAVY)
    draw.rounded_rectangle((442, 573, 510, 602), radius=13, fill=GOLD)
    centered_text(draw, (476, 587), "AI", font(14, bold=True), WHITE)
    draw.text(
        (528, 574),
        "Gemini 3.1 Agent  →  規約・テンプレート・仕様を照合",
        font=font(14, bold=True),
        fill=WHITE,
    )

    draw.rounded_rectangle((955, 210, 1326, 257), radius=20, fill=GREEN)
    draw.rectangle((955, 237, 1326, 257), fill=GREEN)
    centered_text(
        draw,
        (1140, 233),
        "③ 生成し、人が確認",
        font(18, bold=True),
        WHITE,
    )
    output_rows = (
        ("λ", "lambda_function.py", "規約準拠・実動作する実装"),
        ("✓", "test_lambda.py", "実行可能な正常・異常・境界"),
        ("設", "design-note.md", "判断理由・未確定事項"),
        ("査", "review.md", "規約照合・改善候補"),
    )
    y = 280
    for badge, filename, description in output_rows:
        draw_output_row(
            draw,
            (977, y, 1304, y + 61),
            badge=badge,
            filename=filename,
            description=description,
        )
        y += 69
    draw.rounded_rectangle((977, 572, 1304, 615), radius=13, fill=NAVY)
    centered_text(
        draw,
        (1140, 593),
        "レビュー＋テスト実行後に採用",
        font(14, bold=True),
        WHITE,
    )

    draw_arrow(draw, (371, 424), (395, 424))
    draw_arrow(draw, (926, 424), (950, 424), fill=GREEN)

    draw.rounded_rectangle(
        (64, 654, 1312, 706), radius=15, fill=(252, 250, 246), outline=NAV_LINE, width=2
    )
    draw.rounded_rectangle((82, 665, 250, 695), radius=14, fill=GOLD)
    centered_text(draw, (166, 680), "伝えたいこと", font(13, bold=True), WHITE)
    draw.text(
        (276, 665),
        "規約＋実動作テンプレートを土台に、自然言語の仕様から確かな実装とテストへ。",
        font=font(18, bold=True),
        fill=NAVY,
    )

    draw.text(
        (64, 727),
        "PROJECT 01  /  顧客管理システム刷新",
        font=font(12, bold=True),
        fill=SLATE,
    )
    visible_url = f"公開HP  ↗  {PUBLIC_URL}"
    url_font = font(10)
    url_width = draw.textlength(visible_url, font=url_font)
    url_x = 1348 - url_width
    draw.text((url_x, 721), visible_url, font=url_font, fill=NAVY)
    draw.line((url_x, 738, 1348, 738), fill=NAVY, width=1)

    image.save(output, format="PNG", optimize=True)


def parse_xml(data: bytes) -> ET.Element:
    return ET.fromstring(data)


def serialize_xml(root: ET.Element, *, default_namespace: str | None = None) -> bytes:
    if default_namespace is not None:
        ET.register_namespace("", default_namespace)
    ET.register_namespace("p", NS_P)
    ET.register_namespace("a", NS_A)
    ET.register_namespace("r", NS_R)
    ET.register_namespace("cp", NS_CP)
    ET.register_namespace("dc", NS_DC)
    ET.register_namespace("dcterms", NS_DCTERMS)
    ET.register_namespace("xsi", NS_XSI)
    ET.register_namespace("vt", NS_VT)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def relationship_targets(relationships: ET.Element) -> dict[str, str]:
    return {
        relation.attrib["Id"]: relation.attrib["Target"]
        for relation in relationships.findall(f"{{{NS_REL}}}Relationship")
    }


def display_slide_members(archive: zipfile.ZipFile) -> list[str]:
    presentation = parse_xml(archive.read("ppt/presentation.xml"))
    presentation_rels = parse_xml(
        archive.read("ppt/_rels/presentation.xml.rels")
    )
    targets = relationship_targets(presentation_rels)
    slide_ids = list(presentation.find(f"{{{NS_P}}}sldIdLst"))
    members: list[str] = []
    for slide_id in slide_ids:
        relation_id = slide_id.attrib[f"{{{NS_R}}}id"]
        members.append(
            posixpath.normpath(posixpath.join("ppt", targets[relation_id]))
        )
    return members


def archive_payload_hashes(path: Path) -> dict[str, str]:
    with zipfile.ZipFile(path, "r") as archive:
        return {
            member: hashlib.sha256(archive.read(member)).hexdigest()
            for member in archive.namelist()
        }


def next_numeric_member(names: list[str], pattern: str) -> int:
    expression = re.compile(pattern)
    values = [
        int(match.group(1))
        for name in names
        if (match := expression.fullmatch(name)) is not None
    ]
    if not values:
        raise SystemExit(f"No members match {pattern}")
    return max(values) + 1


def next_relationship_id(relationships: ET.Element) -> str:
    values = []
    for relation in relationships.findall(f"{{{NS_REL}}}Relationship"):
        match = re.fullmatch(r"rId(\d+)", relation.attrib.get("Id", ""))
        if match:
            values.append(int(match.group(1)))
    if not values:
        raise SystemExit("Presentation has no numeric relationship IDs")
    return f"rId{max(values) + 1}"


def marker_slide_members(archive: zipfile.ZipFile) -> list[str]:
    return [
        member
        for member in archive.namelist()
        if re.fullmatch(r"ppt/slides/slide\d+\.xml", member)
        and SLIDE_MARKER.encode("utf-8") in archive.read(member)
    ]


def updated_app_properties(archive: zipfile.ZipFile) -> tuple[bytes, bool]:
    app = parse_xml(archive.read("docProps/app.xml"))
    slides = app.find(f"{{{NS_EP}}}Slides")
    if slides is None:
        raise SystemExit("Extended presentation properties have no slide count")
    expected = str(EXPECTED_FINAL_SLIDES)
    changed = slides.text != expected
    slides.text = expected
    return serialize_xml(app, default_namespace=NS_EP), changed


def build_new_slide_parts(
    archive: zipfile.ZipFile,
    *,
    image_bytes: bytes,
) -> tuple[dict[str, bytes], dict[str, bytes], str, str]:
    names = archive.namelist()
    display_members = display_slide_members(archive)
    if len(display_members) != EXPECTED_INITIAL_SLIDES:
        raise SystemExit(
            f"Expected {EXPECTED_INITIAL_SLIDES} slides, found {len(display_members)}"
        )
    template_member = display_members[INSERT_AFTER_DISPLAY_NUMBER - 1]
    former_next_member = display_members[INSERT_AFTER_DISPLAY_NUMBER]
    template = parse_xml(archive.read(template_member))
    template_names = [
        element.attrib.get("name", "")
        for element in template.findall(f".//{{{NS_P}}}cNvPr")
    ]
    if not any("Rules_to_Deliverables_Background" in name for name in template_names):
        raise SystemExit(
            f"Display slide {INSERT_AFTER_DISPLAY_NUMBER} is not the expected rules slide"
        )

    slide_number = next_numeric_member(names, r"ppt/slides/slide(\d+)\.xml")
    media_number = next_numeric_member(names, r"ppt/media/image(\d+)\.png")
    new_slide_member = f"ppt/slides/slide{slide_number}.xml"
    new_slide_rels_member = (
        f"ppt/slides/_rels/slide{slide_number}.xml.rels"
    )
    new_media_member = f"ppt/media/image{media_number}.png"

    template_rels_member = posixpath.join(
        posixpath.dirname(template_member),
        "_rels",
        posixpath.basename(template_member) + ".rels",
    )
    slide_rels = parse_xml(archive.read(template_rels_member))
    image_relationships = [
        relation
        for relation in slide_rels.findall(f"{{{NS_REL}}}Relationship")
        if relation.attrib.get("Type") == REL_IMAGE
    ]
    hyperlink_relationships = [
        relation
        for relation in slide_rels.findall(f"{{{NS_REL}}}Relationship")
        if relation.attrib.get("Type") == REL_HYPERLINK
    ]
    if len(image_relationships) != 1 or len(hyperlink_relationships) != 1:
        raise SystemExit("Expected one image and one hyperlink on the template slide")
    image_relationships[0].set(
        "Target", f"../media/{posixpath.basename(new_media_member)}"
    )
    hyperlink_relationships[0].set("Target", PUBLIC_URL)

    for element in template.findall(f".//{{{NS_P}}}cNvPr"):
        name = element.attrib.get("name", "")
        if name.endswith("_Background"):
            element.set("name", SLIDE_MARKER)
            element.set(
                "descr",
                "規約を事前登録したGemini 3.1 AgentへLambda仕様を渡す具体例",
            )
        elif name.endswith("_PublicLink"):
            element.set("name", "LambdaPromptExample_PublicLink")
            element.set("descr", PUBLIC_URL)

    presentation = parse_xml(archive.read("ppt/presentation.xml"))
    presentation_rels = parse_xml(
        archive.read("ppt/_rels/presentation.xml.rels")
    )
    new_relationship_id = next_relationship_id(presentation_rels)
    ET.SubElement(
        presentation_rels,
        f"{{{NS_REL}}}Relationship",
        {
            "Id": new_relationship_id,
            "Type": REL_SLIDE,
            "Target": f"slides/{posixpath.basename(new_slide_member)}",
        },
    )
    slide_id_list = presentation.find(f"{{{NS_P}}}sldIdLst")
    if slide_id_list is None:
        raise SystemExit("Presentation has no slide-id list")
    numeric_ids = [int(element.attrib["id"]) for element in slide_id_list]
    new_slide_id = ET.Element(
        f"{{{NS_P}}}sldId",
        {
            "id": str(max(numeric_ids) + 1),
            f"{{{NS_R}}}id": new_relationship_id,
        },
    )
    slide_id_list.insert(INSERT_AFTER_DISPLAY_NUMBER, new_slide_id)

    content_types = parse_xml(archive.read("[Content_Types].xml"))
    new_part_name = f"/{new_slide_member}"
    if any(
        override.attrib.get("PartName") == new_part_name
        for override in content_types.findall(f"{{{NS_CT}}}Override")
    ):
        raise SystemExit(f"Content type already exists for {new_part_name}")
    ET.SubElement(
        content_types,
        f"{{{NS_CT}}}Override",
        {"PartName": new_part_name, "ContentType": SLIDE_CONTENT_TYPE},
    )

    core = parse_xml(archive.read("docProps/core.xml"))
    subject = core.find(f"{{{NS_DC}}}subject")
    description = core.find(f"{{{NS_DC}}}description")
    if subject is not None:
        subject.text = (
            "API・規約・Lambdaプロンプト具体例／役割分担テンプレート追加"
        )
    if description is not None:
        description.text = (
            "User-requested revision: a concrete Gemini 3.1 Agent and Lambda "
            "prompt example was inserted after display slide 10."
        )
    app_properties, _ = updated_app_properties(archive)

    replacements = {
        "ppt/presentation.xml": serialize_xml(presentation),
        "ppt/_rels/presentation.xml.rels": serialize_xml(
            presentation_rels, default_namespace=NS_REL
        ),
        "[Content_Types].xml": serialize_xml(
            content_types, default_namespace=NS_CT
        ),
        "docProps/core.xml": serialize_xml(core),
        "docProps/app.xml": app_properties,
    }
    additions = {
        new_slide_member: serialize_xml(template),
        new_slide_rels_member: serialize_xml(
            slide_rels, default_namespace=NS_REL
        ),
        new_media_member: image_bytes,
    }
    return (
        replacements,
        additions,
        new_slide_member,
        former_next_member,
    )


def replace_and_add_members(
    source: Path,
    output: Path,
    replacements: dict[str, bytes],
    additions: dict[str, bytes],
) -> None:
    with zipfile.ZipFile(source, "r") as src, zipfile.ZipFile(output, "w") as dst:
        names = src.namelist()
        for info in src.infolist():
            dst.writestr(info, replacements.get(info.filename, src.read(info.filename)))
        for member, payload in additions.items():
            if member in names:
                raise SystemExit(f"Refusing to replace existing member: {member}")
            dst.writestr(member, payload, compress_type=zipfile.ZIP_DEFLATED)


def validate_output(
    path: Path,
    *,
    baseline_hashes: dict[str, str],
    replacements: dict[str, bytes],
    additions: dict[str, bytes],
    new_slide_member: str,
    former_next_member: str,
    expected_image: bytes,
) -> None:
    with zipfile.ZipFile(path, "r") as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise SystemExit(f"CRC failure in {path}: {bad_member}")
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise SystemExit("PPTX contains duplicate ZIP members")
        for member in archive.namelist():
            if member.endswith((".xml", ".rels")):
                parse_xml(archive.read(member))

        display_members = display_slide_members(archive)
        if len(display_members) != EXPECTED_FINAL_SLIDES:
            raise SystemExit(
                f"Expected {EXPECTED_FINAL_SLIDES} slides, found {len(display_members)}"
            )
        if display_members[INSERT_AFTER_DISPLAY_NUMBER] != new_slide_member:
            raise SystemExit("New Lambda example is not display slide 11")
        if display_members[INSERT_AFTER_DISPLAY_NUMBER + 1] != former_next_member:
            raise SystemExit("The former display slide 11 was not preserved after insertion")
        if marker_slide_members(archive) != [new_slide_member]:
            raise SystemExit("Could not uniquely identify the inserted Lambda example")

        slide_rels_member = posixpath.join(
            posixpath.dirname(new_slide_member),
            "_rels",
            posixpath.basename(new_slide_member) + ".rels",
        )
        slide_rels = parse_xml(archive.read(slide_rels_member))
        image_relationships = [
            relation
            for relation in slide_rels.findall(f"{{{NS_REL}}}Relationship")
            if relation.attrib.get("Type") == REL_IMAGE
        ]
        hyperlink_relationships = [
            relation
            for relation in slide_rels.findall(f"{{{NS_REL}}}Relationship")
            if relation.attrib.get("Type") == REL_HYPERLINK
        ]
        if len(image_relationships) != 1 or len(hyperlink_relationships) != 1:
            raise SystemExit("Inserted slide relationships are incomplete")
        image_member = posixpath.normpath(
            posixpath.join(
                posixpath.dirname(new_slide_member),
                image_relationships[0].attrib["Target"],
            )
        )
        if archive.read(image_member) != expected_image:
            raise SystemExit("Inserted slide image differs from the generated preview")
        if hyperlink_relationships[0].attrib.get("Target") != PUBLIC_URL:
            raise SystemExit("Inserted slide public hyperlink is incorrect")
        rendered = Image.open(BytesIO(archive.read(image_member)))
        rendered.load()
        if rendered.size != IMAGE_SIZE or rendered.mode != "RGB":
            raise SystemExit(
                f"Unexpected inserted image: {rendered.size}/{rendered.mode}"
            )

    current_hashes = archive_payload_hashes(path)
    removed = sorted(set(baseline_hashes) - set(current_hashes))
    added = sorted(set(current_hashes) - set(baseline_hashes))
    changed = sorted(
        member
        for member, digest in baseline_hashes.items()
        if current_hashes.get(member) != digest
    )
    if removed:
        raise SystemExit(f"Unexpected removed PPTX members: {removed}")
    if added != sorted(additions):
        raise SystemExit(f"Unexpected added PPTX members: {added}")
    if changed != sorted(replacements):
        raise SystemExit(f"Unexpected changed PPTX members: {changed}")


def temporary_path(parent: Path, suffix: str) -> Path:
    descriptor, name = tempfile.mkstemp(
        prefix=".Agile_AI_Partnership.lambda-example.", suffix=suffix, dir=parent
    )
    os.close(descriptor)
    return Path(name)


def build() -> Path:
    if not PRESENTATION.exists():
        raise SystemExit(f"Presentation not found: {PRESENTATION}")
    lock_candidates = [LOCK_FILE, *PRESENTATION.parent.glob(".~lock.*Agile_AI_Partnership*")]
    existing_locks = sorted({path for path in lock_candidates if path.exists()})
    if existing_locks:
        raise SystemExit(
            "PowerPoint/LibreOffice lock file exists; close the deck first: "
            + ", ".join(str(path) for path in existing_locks)
        )
    if not REGULAR_FONT.exists() or not BOLD_FONT.exists():
        raise SystemExit("Noto Sans CJK fonts are required")

    asset_dir = Path(tempfile.mkdtemp(prefix="agile-ai-lambda-example-", dir="/tmp"))
    generated_image = asset_dir / "lambda-prompt-example.png"
    preview_temp = temporary_path(PREVIEW.parent, ".png")
    presentation_temp = temporary_path(PRESENTATION.parent, ".pptx")
    try:
        make_lambda_example_image(generated_image)
        image_bytes = generated_image.read_bytes()
        shutil.copy2(generated_image, preview_temp)

        with zipfile.ZipFile(PRESENTATION, "r") as archive:
            existing_markers = marker_slide_members(archive)
            display_members = display_slide_members(archive)
            current_slide_count = len(display_members)
            if existing_markers:
                if (
                    len(existing_markers) != 1
                    or current_slide_count != EXPECTED_FINAL_SLIDES
                    or display_members[INSERT_AFTER_DISPLAY_NUMBER]
                    != existing_markers[0]
                ):
                    raise SystemExit(
                        "Lambda example marker exists in an unexpected deck state"
                    )
                new_slide_member = existing_markers[0]
                former_next_member = display_members[
                    INSERT_AFTER_DISPLAY_NUMBER + 1
                ]
                slide_rels_member = posixpath.join(
                    posixpath.dirname(new_slide_member),
                    "_rels",
                    posixpath.basename(new_slide_member) + ".rels",
                )
                slide_rels = parse_xml(archive.read(slide_rels_member))
                image_relationships = [
                    relation
                    for relation in slide_rels.findall(
                        f"{{{NS_REL}}}Relationship"
                    )
                    if relation.attrib.get("Type") == REL_IMAGE
                ]
                if len(image_relationships) != 1:
                    raise SystemExit(
                        "Inserted Lambda example has an unexpected image relationship"
                    )
                image_member = posixpath.normpath(
                    posixpath.join(
                        posixpath.dirname(new_slide_member),
                        image_relationships[0].attrib["Target"],
                    )
                )
                app_properties, app_properties_changed = updated_app_properties(
                    archive
                )
                image_changed = archive.read(image_member) != image_bytes
                if not image_changed and not app_properties_changed:
                    preview_temp.replace(PREVIEW)
                    presentation_temp.unlink(missing_ok=True)
                    print(PRESENTATION)
                    print(
                        "lambda_example=already_current changed=false "
                        "display_slide=11 slides=22"
                    )
                    return PRESENTATION
                replacements = {}
                if image_changed:
                    replacements[image_member] = image_bytes
                if app_properties_changed:
                    replacements["docProps/app.xml"] = app_properties
                additions = {}
                backup_path = REFRESH_BACKUP
                operation = "refreshed"
            else:
                replacements, additions, new_slide_member, former_next_member = (
                    build_new_slide_parts(archive, image_bytes=image_bytes)
                )
                backup_path = BACKUP
                operation = "inserted"

        baseline_hashes = archive_payload_hashes(PRESENTATION)
        replace_and_add_members(
            PRESENTATION, presentation_temp, replacements, additions
        )
        validate_output(
            presentation_temp,
            baseline_hashes=baseline_hashes,
            replacements=replacements,
            additions=additions,
            new_slide_member=new_slide_member,
            former_next_member=former_next_member,
            expected_image=image_bytes,
        )

        shutil.copy2(PRESENTATION, backup_path)
        presentation_temp.replace(PRESENTATION)
        preview_temp.replace(PREVIEW)
    finally:
        shutil.rmtree(asset_dir, ignore_errors=True)
        presentation_temp.unlink(missing_ok=True)
        preview_temp.unlink(missing_ok=True)

    print(PRESENTATION)
    print(f"preview={PREVIEW}")
    print(f"backup={backup_path}")
    print(
        f"lambda_example={operation} changed=true display_slide=11 "
        "slides=22 public_link=1 release_publish_required=true"
    )
    return PRESENTATION


if __name__ == "__main__":
    build()

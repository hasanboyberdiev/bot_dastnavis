from pathlib import Path
import random
import re

from django.conf import settings
from PIL import Image, ImageDraw, ImageFont


def resolve_font_path(font_path: str | Path | None) -> str | None:
    if font_path and Path(font_path).is_file():
        return str(font_path)
    for candidate in settings.FALLBACK_FONTS:
        if Path(candidate).is_file():
            return candidate
    return None


def _load_font(font_path: str | Path | None, size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    resolved = resolve_font_path(font_path)
    if resolved:
        try:
            return ImageFont.truetype(resolved, size=size_px)
        except OSError:
            pass
    return ImageFont.load_default()


def _create_paper(width: int, height: int, style: str, line_height: int, margin_top: int, margin_left: int) -> Image.Image:
    # Subtle warm ivory notebook paper
    img = Image.new("RGB", (width, height), (252, 250, 245))
    draw = ImageDraw.Draw(img)

    if style == "grid":
        step = max(28, int(line_height * 0.85))
        grid_color = (212, 224, 240)
        for x in range(0, width, step):
            draw.line([(x, 0), (x, height)], fill=grid_color, width=1)
        for y in range(0, height, step):
            draw.line([(0, y), (width, y)], fill=grid_color, width=1)
        # Red notebook margin line
        draw.line([(margin_left - 24, 0), (margin_left - 24, height)], fill=(235, 130, 130), width=2)
    elif style == "lined":
        line_color = (196, 214, 236)
        y = margin_top + line_height
        while y < height - 50:
            draw.line([(0, y), (width, y)], fill=line_color, width=2)
            y += line_height
        # Red vertical margin line
        draw.line([(margin_left - 24, 0), (margin_left - 24, height)], fill=(235, 130, 130), width=2)

    return img


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    paragraphs = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for para in paragraphs:
        if not para.strip():
            lines.append("")
            continue
        words = para.split(" ")
        current = ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            bbox = draw.textbbox((0, 0), candidate, font=font)
            if (bbox[2] - bbox[0]) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                # Break extra-long single words if needed
                while word:
                    bbox_w = draw.textbbox((0, 0), word, font=font)
                    if (bbox_w[2] - bbox_w[0]) <= max_width or len(word) <= 1:
                        current = word
                        break
                    cut = max(1, int(len(word) * 0.7))
                    while cut > 1 and (draw.textbbox((0, 0), word[:cut], font=font)[2]) > max_width:
                        cut -= 1
                    lines.append(word[:cut])
                    word = word[cut:]
        if current:
            lines.append(current)
    return lines


def safe_font_stem(stem: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9_-]", "_", stem).strip("_")
    return clean[:32] or "font"


def render_handwritten_pages(
    text: str,
    out_dir: str | Path,
    prefix: str,
    font_path: str | Path | None = None,
    paper_style: str = "lined",
    ink_color: str = "blue",
    font_size: str = "medium",
    output_format: str = "image",
) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    size_px = settings.FONT_SIZES.get(font_size, settings.FONT_SIZES["medium"])["px"]
    rgb = settings.INK_COLORS.get(ink_color, settings.INK_COLORS["blue"])["rgb"]
    font = _load_font(font_path, size_px)

    width, height = 1240, 1754  # A4 aspect at ~150 DPI
    margin_left = 110
    margin_right = 70
    margin_top = 95
    margin_bottom = 90
    line_height = int(size_px * 1.62)
    max_width = width - margin_left - margin_right

    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    all_lines = _wrap_text(probe, text, font, max_width)
    lines_per_page = max(1, (height - margin_top - margin_bottom) // line_height)

    max_pages = max(1, settings.MAX_PAGES)
    pages_lines = [all_lines[i:i + lines_per_page] for i in range(0, len(all_lines), lines_per_page)]
    truncated = len(pages_lines) > max_pages
    if truncated:
        pages_lines = pages_lines[:max_pages]

    rng = random.Random(hash(text[:120]) & 0xFFFF)
    page_images: list[Image.Image] = []

    for page_lines in pages_lines:
        img = _create_paper(width, height, paper_style, line_height, margin_top, margin_left)
        draw = ImageDraw.Draw(img)
        y = margin_top
        for line in page_lines:
            if line:
                # Subtle organic handwriting baseline & x jitter
                jx = rng.randint(-3, 4)
                jy = rng.randint(-2, 2)
                # Slight natural ink darkness variation
                dr = rng.randint(-6, 6)
                line_rgb = tuple(max(0, min(255, c + dr)) for c in rgb)
                draw.text((margin_left + jx, y + jy), line, font=font, fill=line_rgb)
            y += line_height
        page_images.append(img)

    if not page_images:
        page_images.append(_create_paper(width, height, paper_style, line_height, margin_top, margin_left))

    if output_format == "pdf":
        pdf_path = out / f"{prefix}.pdf"
        page_images[0].save(
            pdf_path,
            "PDF",
            resolution=150.0,
            save_all=True,
            append_images=page_images[1:],
        )
        return {"files": [str(pdf_path)], "truncated": truncated}

    files: list[str] = []
    for idx, img in enumerate(page_images, start=1):
        fp = out / f"{prefix}_p{idx}.jpg"
        img.save(fp, "JPEG", quality=90, optimize=True)
        files.append(str(fp))

    return {"files": files, "truncated": truncated}

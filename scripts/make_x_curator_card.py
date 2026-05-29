from __future__ import annotations

import argparse
import json
import math
import re
import sys
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


W, H = 1600, 900
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_REG = "C:/Windows/Fonts/msyh.ttc"
FONT_LIGHT = "C:/Windows/Fonts/msyhl.ttc"

BAD_X_PATHS = {
    "i",
    "home",
    "search",
    "intent",
    "share",
    "hashtag",
    "notifications",
    "messages",
    "settings",
    "explore",
}

CATEGORY_PRESETS = [
    ("内容", "Content System", "适合学内容飞轮、个人品牌、分发和增长闭环。", "内容飞轮、分发和个人品牌增长"),
    ("系统", "Content System", "适合学内容飞轮、个人品牌、分发和增长闭环。", "内容飞轮、分发和个人品牌增长"),
    ("一人公司", "Solo Business", "适合学产品化知识、轻团队运营和长期复利。", "一人公司、产品化知识和轻团队运营"),
    ("solo", "Solo Business", "适合学产品化知识、轻团队运营和长期复利。", "一人公司、产品化知识和轻团队运营"),
    ("写作", "Writing", "适合学长文结构、个人 IP 叙事和高密度表达。", "写作结构、叙事和高密度表达"),
    ("ai新闻", "AI News", "适合追踪 AI 热点、产品更新和英文资讯选题。", "AI 热点、产品更新和英文资讯选题"),
    ("ai 新闻", "AI News", "适合追踪 AI 热点、产品更新和英文资讯选题。", "AI 热点、产品更新和英文资讯选题"),
    ("ai实操", "AI Workflow", "适合拆解 AI 工具实战、提示词和工作流案例。", "AI 工具实战、提示词和工作流案例"),
    ("ai 实操", "AI Workflow", "适合拆解 AI 工具实战、提示词和工作流案例。", "AI 工具实战、提示词和工作流案例"),
    ("ai", "AI", "适合观察 AI 工具、产品动态和可复用案例。", "AI 工具、产品动态和可复用案例"),
    ("独立开发", "Indie Dev", "适合看小产品、快速验证、公开构建和收入叙事。", "小产品、快速验证和公开构建"),
    ("indie", "Indie Dev", "适合看小产品、快速验证、公开构建和收入叙事。", "小产品、快速验证和公开构建"),
    ("dtc", "DTC Growth", "适合学品牌增长、转化、广告素材和电商打法。", "品牌增长、转化和电商打法"),
    ("电商", "DTC Growth", "适合学品牌增长、转化、广告素材和电商打法。", "品牌增长、转化和电商打法"),
    ("混子", "Builder Notes", "适合观察英文圈工具、效率、AI 和轻松表达方式。", "英文圈工具、效率和轻松表达"),
]

ACCENTS = [
    (185, 255, 59),
    (164, 108, 255),
    (68, 180, 255),
    (238, 85, 159),
    (55, 221, 218),
    (255, 200, 70),
    (83, 228, 132),
    (255, 142, 55),
    (236, 95, 95),
    (70, 220, 170),
    (120, 160, 255),
    (255, 110, 210),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate an X creator recommendation card and post copy.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--input-file", type=Path)
    group.add_argument("--input-text")
    parser.add_argument("--output-dir", type=Path, default=Path.cwd() / "assets" / "generated" / "x_curator_cards")
    parser.add_argument("--slug", default="")
    parser.add_argument("--title", default="")
    parser.add_argument("--subtitle", default="")
    parser.add_argument("--benefit", default="")
    return parser.parse_args()


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def draw_fit_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font_path: str,
    start_size: int,
    max_width: int,
    fill: tuple[int, int, int],
    min_size: int = 14,
) -> ImageFont.FreeTypeFont:
    size = start_size
    while size > min_size:
        fnt = font(font_path, size)
        if text_size(draw, text, fnt)[0] <= max_width:
            draw.text(xy, text, font=fnt, fill=fill)
            return fnt
        size -= 1
    fnt = font(font_path, min_size)
    clipped = text
    while clipped and text_size(draw, clipped + "...", fnt)[0] > max_width:
        clipped = clipped[:-1]
    draw.text(xy, clipped + ("..." if clipped != text else ""), font=fnt, fill=fill)
    return fnt


def clean_segment(segment: str) -> str:
    segment = re.sub(r"https?://\S+", " ", segment)
    segment = re.sub(r"@[A-Za-z0-9_]{1,15}", " ", segment)
    segment = re.sub(r"^\s*\d{1,2}\s*[\.\)、):：-]*\s*", "", segment)
    segment = re.sub(r"^[\s\-—:：|/]+|[\s\-—:：|/]+$", "", segment)
    segment = re.sub(r"\s+", " ", segment).strip()
    return segment


def extract_handle_matches(text: str) -> list[tuple[str, int, int]]:
    matches: list[tuple[str, int, int]] = []
    for match in re.finditer(r"https?://(?:www\.)?(?:x|twitter)\.com/([A-Za-z0-9_]{1,15})(?:[/?#][^\s]*)?", text, re.I):
        handle = match.group(1)
        if handle.lower() not in BAD_X_PATHS:
            matches.append((handle, match.start(), match.end()))
    for match in re.finditer(r"@([A-Za-z0-9_]{1,15})", text):
        matches.append((match.group(1), match.start(), match.end()))

    matches.sort(key=lambda item: item[1])
    seen: set[str] = set()
    deduped: list[tuple[str, int, int]] = []
    for handle, start, end in matches:
        key = handle.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append((handle, start, end))
    return deduped


def category_from_context(text: str, start: int, end: int, prev_end: int, next_start: int | None) -> str:
    before = text[max(prev_end, start - 180) : start]
    after = text[end : (next_start if next_start is not None else min(len(text), end + 180))]

    before_lines = [clean_segment(line) for line in before.splitlines() if clean_segment(line)]
    if before_lines:
        candidate = before_lines[-1]
        if len(candidate) <= 24:
            return candidate

    same_after = clean_segment(after.splitlines()[0] if after.splitlines() else after)
    if same_after:
        same_after = re.split(r"[，,。.;；]", same_after)[0].strip()
        same_after = re.sub(r"^(是|:|：|-|—|\|)+", "", same_after).strip()
        if 1 <= len(same_after) <= 24:
            return same_after

    candidate = clean_segment(before)
    if candidate:
        return candidate[-18:]
    return "推荐账号"


def preset_for_category(category: str) -> tuple[str, str, str]:
    low = re.sub(r"\s+", " ", category).lower()
    for needle, tag, desc, reason in CATEGORY_PRESETS:
        if needle in low:
            return tag, desc, reason
    cleaned = category.strip() or "推荐账号"
    tag = cleaned[:18]
    return tag, f"适合持续观察 {cleaned} 方向的英文内容和选题。", f"{cleaned} 方向的英文内容和选题"


def normalize_category(category: str) -> str:
    low = re.sub(r"\s+", " ", category).strip().lower()
    compact = low.replace(" ", "")
    if "内容" in low or "系统" in low:
        return "内容系统"
    if "一人公司" in low or "solo" in low:
        return "一人公司"
    if "写作" in low or "writing" in low:
        return "写作"
    if "ai新闻" in compact or "ainews" in compact:
        return "AI 新闻"
    if "ai实操" in compact or "workflow" in low:
        return "AI 实操"
    if "独立开发" in low or "indie" in low:
        return "独立开发"
    if "混子" in low:
        return "混子"
    if "dtc" in low or "电商" in low:
        return "DTC 电商"
    return category.strip() or "推荐账号"


def parse_accounts(text: str) -> list[dict[str, object]]:
    matches = extract_handle_matches(text)
    accounts: list[dict[str, object]] = []
    prev_end = 0
    for idx, (handle, start, end) in enumerate(matches):
        next_start = matches[idx + 1][1] if idx + 1 < len(matches) else None
        category = normalize_category(category_from_context(text, start, end, prev_end, next_start))
        tag, desc, reason = preset_for_category(category)
        accounts.append(
            {
                "num": f"{idx + 1:02d}",
                "handle": f"@{handle}",
                "raw_handle": handle,
                "topic": category,
                "tag": tag,
                "desc": desc,
                "reason": reason,
                "accent": ACCENTS[idx % len(ACCENTS)],
                "avatar_status": "pending",
            }
        )
        prev_end = end
    return accounts


def download_avatar(handle: str, out_path: Path) -> str:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and out_path.stat().st_size > 1000:
        return "cached"
    urls = [
        f"https://unavatar.io/x/{handle}?fallback=false",
        f"https://unavatar.io/twitter/{handle}?fallback=false",
    ]
    last_error: Exception | None = None
    for url in urls:
        for attempt in range(3):
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Codex x-curator-card"})
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = resp.read()
                if len(data) < 1000:
                    raise ValueError("avatar response too small")
                out_path.write_bytes(data)
                return "downloaded"
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
                last_error = exc
                time.sleep(0.8 + attempt * 0.7)
    return f"failed: {last_error}"


def make_placeholder(handle: str, size: int, accent: tuple[int, int, int]) -> Image.Image:
    canvas = Image.new("RGB", (size, size), (12, 18, 22))
    d = ImageDraw.Draw(canvas)
    d.ellipse((0, 0, size - 1, size - 1), fill=(24, 35, 42), outline=accent, width=4)
    initials = handle[:2].upper()
    fnt = font(FONT_BOLD, max(24, size // 4))
    tw, th = text_size(d, initials, fnt)
    d.text(((size - tw) // 2, (size - th) // 2 - 4), initials, font=fnt, fill=(245, 248, 248))
    return canvas


def round_avatar(path: Path, handle: str, size: int, accent: tuple[int, int, int]) -> Image.Image:
    if path.exists() and path.stat().st_size > 1000:
        src = Image.open(path).convert("RGB")
    else:
        src = make_placeholder(handle, size, accent)
    src = src.resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((0, 0, size - 1, size - 1), fill=255)

    out = Image.new("RGBA", (size + 16, size + 16), (0, 0, 0, 0))
    shadow = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((5, 5, size + 11, size + 11), fill=(*accent, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    out.alpha_composite(shadow)
    rd = ImageDraw.Draw(out)
    rd.ellipse((5, 5, size + 11, size + 11), fill=(242, 247, 247, 230))
    rd.ellipse((8, 8, size + 8, size + 8), fill=(*accent, 170))
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    layer.paste(src, (0, 0), mask)
    out.alpha_composite(layer, (8, 8))
    return out


def add_radial_glow(base: Image.Image, center: tuple[int, int], radius: int, color: tuple[int, int, int], strength: float) -> None:
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    pix = overlay.load()
    cx, cy = center
    for y in range(max(0, cy - radius), min(H, cy + radius)):
        for x in range(max(0, cx - radius), min(W, cx + radius)):
            dist = math.sqrt((x - cx) ** 2 + (y - cy) ** 2)
            if dist <= radius:
                alpha = int(255 * strength * (1 - dist / radius) ** 1.8)
                if alpha:
                    pix[x, y] = (*color, alpha)
    base.alpha_composite(overlay)


def background() -> Image.Image:
    img = Image.new("RGBA", (W, H), (5, 13, 16, 255))
    pix = img.load()
    for y in range(H):
        t = y / (H - 1)
        for x in range(W):
            side = x / (W - 1)
            pix[x, y] = (
                int(4 + 6 * t + 4 * side),
                int(18 + 10 * (1 - t) + 5 * side),
                int(19 + 18 * side + 8 * (1 - t)),
                255,
            )
    add_radial_glow(img, (190, 70), 440, (95, 255, 92), 0.16)
    add_radial_glow(img, (1420, 90), 520, (35, 155, 255), 0.16)
    add_radial_glow(img, (1130, 760), 500, (255, 104, 73), 0.10)
    dots = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(dots)
    for yy in range(44, H, 18):
        for xx in range(42, W, 18):
            fill = (195, 255, 108, 42) if (xx + yy) % 72 == 0 else (176, 235, 255, 16)
            d.ellipse((xx, yy, xx + 2, yy + 2), fill=fill)
    img.alpha_composite(dots)
    return img


def draw_title(draw: ImageDraw.ImageDraw, count: int, title: str, subtitle: str) -> None:
    if not title:
        title = f"流量增长，先关注这 {count} 个英文账号"
    if not subtitle:
        subtitle = "内容系统、写作、AI、独立开发和电商，各占一个增长山头"
    parts = re.split(rf"({count})", title, maxsplit=1)
    runs = []
    for part in parts:
        if not part:
            continue
        runs.append((part, font(FONT_BOLD, 64 if part == str(count) else 52), (197, 255, 55) if part == str(count) else (247, 250, 249)))
    total = sum(text_size(draw, text, fnt)[0] for text, fnt, _ in runs)
    x = (W - total) // 2
    for text, fnt, fill in runs:
        draw.text((x, 36), text, font=fnt, fill=fill)
        x += text_size(draw, text, fnt)[0]
    sub_font = font(FONT_BOLD, 24)
    sw, _ = text_size(draw, subtitle, sub_font)
    draw.text(((W - sw) // 2, 105), subtitle, font=sub_font, fill=(210, 222, 226))


def draw_card(img: Image.Image, draw: ImageDraw.ImageDraw, account: dict[str, object], x: int, y: int, w: int, h: int, avatar_dir: Path) -> None:
    accent = tuple(account["accent"])  # type: ignore[arg-type]
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle((x - 3, y - 3, x + w + 3, y + h + 3), 10, fill=(*accent, 50))
    glow = glow.filter(ImageFilter.GaussianBlur(7))
    img.alpha_composite(glow)

    card = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((x, y, x + w, y + h), 9, fill=(7, 19, 22, 220), outline=(*accent, 170), width=1)
    cd.rounded_rectangle((x + 1, y + 1, x + w - 1, y + h - 1), 8, outline=(255, 255, 255, 18), width=1)
    cd.rectangle((x + 1, y + 1, x + 6, y + h - 1), fill=(*accent, 120))
    img.alpha_composite(card)

    scale = max(0.78, min(1.0, h / 132))
    num_font = font(FONT_BOLD, int(26 * scale))
    tag_font = font(FONT_BOLD, int(16 * scale))
    handle_size = int(32 * scale)
    avatar_size = int(78 * scale)

    draw.text((x + 18, y + int(20 * scale)), str(account["num"]), font=num_font, fill=(205, 255, 58))
    avatar = round_avatar(avatar_dir / f"{account['raw_handle']}.png", str(account["raw_handle"]), avatar_size, accent)
    img.alpha_composite(avatar, (x + 64, y + max(18, (h - avatar_size) // 2 - 8)))

    tx = x + 162
    max_text_width = w - 330
    draw_fit_text(draw, (tx, y + int(18 * scale)), str(account["handle"]), FONT_BOLD, handle_size, max_text_width, (247, 249, 249))
    topic_text = f"{account['topic']} / {account['tag']}"
    draw_fit_text(draw, (tx, y + int(58 * scale)), topic_text, FONT_BOLD, int(21 * scale), max_text_width + 40, (242, 247, 247), 13)
    draw_fit_text(draw, (tx, y + int(89 * scale)), str(account["desc"]), FONT_REG, int(18 * scale), w - 220, (198, 214, 219), 12)

    tag = str(account["tag"])
    tw, _ = text_size(draw, tag, tag_font)
    pill_w = min(tw + 24, 170)
    pill_h = int(26 * scale)
    px = x + w - pill_w - 28
    py = y + int(35 * scale)
    draw.rounded_rectangle((px, py, px + pill_w, py + pill_h), 6, fill=(*accent, 50), outline=(*accent, 115), width=1)
    draw_fit_text(draw, (px + 12, py + 3), tag, FONT_BOLD, int(16 * scale), pill_w - 20, (226, 255, 218), 11)


def render_card(accounts: list[dict[str, object]], avatar_dir: Path, out_path: Path, title: str, subtitle: str) -> None:
    img = background()
    draw = ImageDraw.Draw(img)
    draw_title(draw, len(accounts), title, subtitle)

    cols = 1 if len(accounts) <= 4 else 2
    rows = math.ceil(len(accounts) / cols)
    left_margin = 52
    col_gap = 16
    card_w = (W - left_margin * 2 - col_gap * (cols - 1)) // cols
    start_y = 156
    bottom_reserved = 126
    available_h = H - start_y - bottom_reserved
    gap_y = 16 if rows <= 4 else 12
    card_h = min(132, int((available_h - gap_y * (rows - 1)) / rows))
    card_h = max(88, card_h)

    for idx, account in enumerate(accounts):
        col = idx % cols
        row = idx // cols
        x = left_margin + col * (card_w + col_gap)
        y = start_y + row * (card_h + gap_y)
        draw_card(img, draw, account, x, y, card_w, card_h, avatar_dir)

    note_x, note_y, note_w, note_h = 52, 798, 1496, 58
    draw.rounded_rectangle((note_x, note_y, note_x + note_w, note_y + note_h), 10, fill=(4, 17, 17, 210), outline=(188, 255, 65, 135), width=1)
    note_font = font(FONT_BOLD, 21)
    source_font = font(FONT_LIGHT, 13)
    draw.ellipse((note_x + 22, note_y + 15, note_x + 50, note_y + 43), outline=(188, 255, 65, 210), width=2)
    draw.text((note_x + 34, note_y + 15), "i", font=note_font, fill=(188, 255, 65))
    note = "建议：每天拆 1 条爆款帖，记录钩子、结构、CTA 和转化路径。"
    draw_fit_text(draw, (note_x + 70, note_y + 16), note, FONT_BOLD, 21, 900, (244, 249, 238), 14)
    source = "Avatars: public X profiles via unavatar.io/x/{handle}"
    sw, _ = text_size(draw, source, source_font)
    draw.text((note_x + note_w - sw - 20, note_y + 39), source, font=source_font, fill=(133, 153, 158))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, quality=96)


def make_post_copy(accounts: list[dict[str, object]], benefit: str) -> str:
    if not benefit:
        focus = "、".join(dict.fromkeys(str(a["topic"]) for a in accounts[:6]))
        benefit = f"想提高英文 X 的内容输入和增长判断，先关注这 {len(accounts)} 个账号：他们覆盖 {focus} 等关键赛道。"
    lines = [benefit, ""]
    for idx, account in enumerate(accounts, 1):
        lines.append(f"{idx}. {account['handle']}｜{account['topic']}：{account['reason']}")
    return "\n".join(lines).strip() + "\n"


def safe_slug(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9_-]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value or time.strftime("x_curator_%Y%m%d_%H%M%S")


def main() -> int:
    args = parse_args()
    text = args.input_text if args.input_text is not None else args.input_file.read_text(encoding="utf-8")
    accounts = parse_accounts(text)
    if not accounts:
        print("No X handles found. Provide @handles or x.com profile URLs.", file=sys.stderr)
        return 2

    slug = safe_slug(args.slug or f"x_curator_{len(accounts)}_{time.strftime('%Y%m%d_%H%M%S')}")
    out_dir = args.output_dir / slug
    avatar_dir = out_dir / "avatars"
    out_dir.mkdir(parents=True, exist_ok=True)

    for account in accounts:
        handle = str(account["raw_handle"])
        status = download_avatar(handle, avatar_dir / f"{handle}.png")
        account["avatar_status"] = status

    image_path = out_dir / f"{slug}_card.png"
    copy_path = out_dir / f"{slug}_post_copy.txt"
    json_path = out_dir / f"{slug}_accounts.json"

    render_card(accounts, avatar_dir, image_path, args.title, args.subtitle)
    copy_text = make_post_copy(accounts, args.benefit)
    copy_path.write_text(copy_text, encoding="utf-8")

    json_ready = []
    for account in accounts:
        item = dict(account)
        item["accent"] = list(item["accent"])  # type: ignore[index]
        json_ready.append(item)
    json_path.write_text(json.dumps(json_ready, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({"image": str(image_path), "post_copy": str(copy_path), "accounts": str(json_path)}, ensure_ascii=False, indent=2))
    failed = [a for a in accounts if str(a["avatar_status"]).startswith("failed")]
    if failed:
        print("Avatar warnings:", file=sys.stderr)
        for account in failed:
            print(f"- {account['handle']}: {account['avatar_status']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Pixel-art logo and README banner for paperget.

Every pixel sits on an integer grid and exports identically to a merged-path SVG
and a nearest-neighbour PNG on a clean pure #FFFFFF canvas.

    python design/build_banner.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]

INK = "#142723"
MUTED = "#64748b"
LINE = "#cbd5e1"
SHADOW = "#eef2f6"
FAINT = "#94a3b8"
WHITE = "#ffffff"

LIME = "#84cc16"
LIME_SOFT = "#ecfccb"
SKY = "#0284c7"
SKY_SOFT = "#e0f2fe"
CORAL = "#f97316"
CORAL_SOFT = "#ffedd5"
EMERALD = "#10b981"
EMERALD_SOFT = "#d1fae5"

# 20x20 pixel icon: capture brackets around a 3-tier funnel dropping a verified PDF tile.
MARK = [
    "....................",
    ".kkkkk........kkkkk.",
    ".kkkkk........kkkkk.",
    ".kk..............kk.",
    ".kk..llllllllll..kk.",
    ".kk...llllllll...kk.",
    ".......ssssss.......",
    "........ssss........",
    "........oooo........",
    ".........oo.........",
    "....................",
    "......gggggggg......",
    "......gggggwgg......",
    "......ggwggwgg......",
    ".kk...gggwwggg...kk.",
    ".kk...gggggggg...kk.",
    ".kk..............kk.",
    ".kkkkk........kkkkk.",
    ".kkkkk........kkkkk.",
    "....................",
]
MARK_KEY = {
    "k": INK,
    "l": LIME,
    "s": SKY,
    "o": CORAL,
    "g": EMERALD,
    "w": WHITE,
}

# Lowercase wordmark: rows 0-3 ascender, 4-13 x-height, 14-17 descender.
WORDMARK = {
    "p": [
        ".........", ".........", ".........", ".........",
        "########.", "#########", "##.....##", "##.....##", "##.....##",
        "##.....##", "##.....##", "##.....##", "#########", "########.",
        "##.......", "##.......", "##.......", "##.......",
    ],
    "a": [
        ".........", ".........", ".........", ".........",
        ".#######.", "#########", ".......##", ".......##", ".########",
        "#########", "##.....##", "##.....##", "#########", ".########",
        ".........", ".........", ".........", ".........",
    ],
    "e": [
        ".........", ".........", ".........", ".........",
        ".#######.", "#########", "##.....##", "##.....##", "#########",
        "#########", "##.......", "##.......", "#########", ".########",
        ".........", ".........", ".........", ".........",
    ],
    "r": [
        ".......", ".......", ".......", ".......",
        "##.####", "#######", "###....", "##.....", "##.....",
        "##.....", "##.....", "##.....", "##.....", "##.....",
        ".......", ".......", ".......", ".......",
    ],
    "g": [
        ".........", ".........", ".........", ".........",
        ".########", "#########", "##.....##", "##.....##", "##.....##",
        "##.....##", "##.....##", "##.....##", "#########", ".########",
        ".......##", ".......##", "########.", "#######..",
    ],
    "t": [
        "......", ".##...", ".##...", ".##...",
        "######", "######", ".##...", ".##...", ".##...",
        ".##...", ".##...", ".##...", ".#####", "..####",
        "......", "......", "......", "......",
    ],
}

CAPS = {
    "A": [".##.", "#..#", "####", "#..#", "#..#"],
    "B": ["###.", "#..#", "###.", "#..#", "###."],
    "C": [".###", "#...", "#...", "#...", ".###"],
    "D": ["###.", "#..#", "#..#", "#..#", "###."],
    "E": ["####", "#...", "###.", "#...", "####"],
    "F": ["####", "#...", "###.", "#...", "#..."],
    "G": [".###", "#...", "#.##", "#..#", ".###"],
    "H": ["#..#", "#..#", "####", "#..#", "#..#"],
    "I": ["###", ".#.", ".#.", ".#.", "###"],
    "L": ["#...", "#...", "#...", "#...", "####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#"],
    "N": ["#..#", "##.#", "#.##", "#..#", "#..#"],
    "O": [".##.", "#..#", "#..#", "#..#", ".##."],
    "P": ["###.", "#..#", "###.", "#...", "#..."],
    "R": ["###.", "#..#", "###.", "#.#.", "#..#"],
    "S": [".###", "#...", ".##.", "...#", "###."],
    "T": ["###", ".#.", ".#.", ".#.", ".#."],
    "U": ["#..#", "#..#", "#..#", "#..#", ".##."],
    "V": ["#...#", "#...#", ".#.#.", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#.#.#", "##.##", "#...#"],
    "X": ["#..#", "#..#", ".##.", "#..#", "#..#"],
    "Y": ["#.#", "#.#", ".#.", ".#.", ".#."],
    "0": [".#.", "#.#", "#.#", "#.#", ".#."],
    "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["##.", "..#", ".#.", "#..", "###"],
    "3": ["##.", "..#", ".#.", "..#", "##."],
    "4": ["#.#", "#.#", "###", "..#", "..#"],
    "5": ["###", "#..", "##.", "..#", "##."],
    "6": [".##", "#..", "###", "#.#", "###"],
    "7": ["###", "..#", "..#", ".#.", ".#."],
    "8": ["###", "#.#", "###", "#.#", "###"],
    "9": ["###", "#.#", "###", "..#", "##."],
    ".": [".", ".", ".", ".", "#"],
    "-": ["...", "...", "###", "...", "..."],
    "+": ["...", ".#.", "###", ".#.", "..."],
    "/": ["..#", "..#", ".#.", "#..", "#.."],
    " ": ["..", "..", "..", "..", ".."],
}


class Canvas:
    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.px: dict[tuple[int, int], str] = {}

    def put(self, x: int, y: int, col: str | None) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            if col is None:
                self.px.pop((x, y), None)
            else:
                self.px[(x, y)] = col

    def rect(self, x: int, y: int, w: int, h: int, col: str) -> None:
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.put(i, j, col)

    def sprite(self, x: int, y: int, rows: list[str], key: dict[str, str]) -> None:
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in key:
                    self.put(x + i, y + j, key[ch])

    def glyphs(self, x: int, y: int, s: str, font: dict[str, list[str]], col: str, gap: int) -> int:
        for ch in s:
            self.sprite(x, y, font[ch], {"#": col})
            x += len(font[ch][0]) + gap
        return x

    def round_corners(self, steps: tuple[int, ...] = (3, 1, 1)) -> None:
        for j, n in enumerate(steps):
            for i in range(n):
                for a, b in ((i, j), (j, i)):
                    for x, y in (
                        (a, b),
                        (self.w - 1 - a, b),
                        (a, self.h - 1 - b),
                        (self.w - 1 - a, self.h - 1 - b),
                    ):
                        self.put(x, y, None)

    def _rects(self, colour_at):
        open_runs, out = {}, []
        for y in range(self.h + 1):
            row, x = {}, 0
            while y < self.h and x < self.w:
                col = colour_at(x, y)
                n = 1
                while x + n < self.w and colour_at(x + n, y) == col:
                    n += 1
                if col is not None:
                    row[(x, n, col)] = True
                x += n
            for run in [r for r in open_runs if r not in row]:
                out.append((run[2], run[0], open_runs.pop(run), run[1], y))
            for run in row:
                open_runs.setdefault(run, y)
        return out

    def svg(self, scale: int, title: str) -> str:
        base = self._rects(lambda x, y: WHITE if (x, y) in self.px else None)
        top = self._rects(lambda x, y: None if self.px.get((x, y), WHITE) == WHITE else self.px[(x, y)])
        paths: dict[str, list[str]] = {}
        for col, x, y0, w, y1 in base + top:
            paths.setdefault(col, []).append(f"M{x} {y0}h{w}v{y1 - y0}h-{w}z")
        body = "".join(f'<path fill="{c}" d="{"".join(d)}"/>' for c, d in paths.items())
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w * scale}" '
            f'height="{self.h * scale}" viewBox="0 0 {self.w} {self.h}" '
            f'shape-rendering="crispEdges" role="img" aria-label="{title}">'
            f"<title>{title}</title>{body}</svg>\n"
        )

    def png(self, scale: int) -> Image.Image:
        img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        for (x, y), col in self.px.items():
            img.putpixel((x, y), tuple(int(col[i : i + 2], 16) for i in (1, 3, 5)) + (255,))
        return img.resize((self.w * scale, self.h * scale), Image.NEAREST)


def card(c: Canvas, x: int, y: int, w: int, h: int) -> None:
    c.rect(x + 2, y + 2, w, h, SHADOW)
    c.rect(x, y, w, h, LINE)
    c.rect(x + 1, y + 1, w - 2, h - 2, WHITE)


def arrow_right(c: Canvas, x: int, y: int, length: int = 8) -> None:
    c.rect(x, y, length, 1, INK)
    for k in range(3):
        c.rect(x + length - k, y - k, 1, 2 * k + 1, INK)


def logo() -> Canvas:
    c = Canvas(32, 32)
    c.rect(0, 0, 32, 32, WHITE)
    c.sprite(6, 6, MARK, MARK_KEY)
    c.round_corners((3, 1, 1))
    return c


def banner() -> Canvas:
    c = Canvas(320, 96)
    c.rect(0, 0, c.w, c.h, WHITE)

    # Left lockup: mark + "paperget" + subtitle
    c.sprite(14, 29, MARK, MARK_KEY)
    c.glyphs(39, 30, "paperget", WORDMARK, INK, gap=2)
    c.glyphs(15, 61, "DOIS IN. VERIFIED PDFS OUT.", CAPS, MUTED, gap=1)

    # Panel 1: DOI batch stack
    dx, dy, dw, dh = 142, 15, 42, 65
    card(c, dx, dy, dw, dh)
    c.rect(dx + 1, dy + 1, dw - 2, 10, SHADOW)
    c.glyphs(dx + 6, dy + 4, "DOIS", CAPS, INK, 1)
    for row_i in range(5):
        ry = dy + 16 + row_i * 9
        col = SKY if row_i % 2 == 0 else FAINT
        c.rect(dx + 5, ry, 10, 2, INK)
        c.rect(dx + 17, ry, 18, 2, col)
        c.rect(dx + 5, ry + 4, 28, 1, SHADOW)

    arrow_right(c, dx + dw + 3, dy + dh // 2, length=6)

    # Panel 2: 3-stage pixel funnel
    fx, fy, fw, fh = 195, 15, 58, 65
    card(c, fx, fy, fw, fh)
    c.glyphs(fx + 10, fy + 5, "3-STAGE", CAPS, MUTED, 1)

    # Stage 0: LOCAL
    c.rect(fx + 5, fy + 16, 48, 11, LIME_SOFT)
    c.rect(fx + 5, fy + 16, 3, 11, LIME)
    c.glyphs(fx + 11, fy + 19, "0 LOCAL", CAPS, INK, 1)

    # Stage 1: OA+MIR
    c.rect(fx + 8, fy + 31, 42, 11, SKY_SOFT)
    c.rect(fx + 8, fy + 31, 3, 11, SKY)
    c.glyphs(fx + 13, fy + 34, "1 OA+MIR", CAPS, INK, 1)

    # Stage 2: INST NIC
    c.rect(fx + 12, fy + 46, 34, 11, CORAL_SOFT)
    c.rect(fx + 12, fy + 46, 3, 11, CORAL)
    c.glyphs(fx + 17, fy + 49, "2 INST", CAPS, INK, 1)

    arrow_right(c, fx + fw + 3, fy + dh // 2, length=6)

    # Panel 3: Verified PDF + SHA256 check
    px, py, pw, ph = 264, 15, 42, 65
    card(c, px, py, pw, ph)
    c.rect(px + 1, py + 1, pw - 2, 10, EMERALD_SOFT)
    c.glyphs(px + 6, py + 4, "PDF", CAPS, INK, 1)

    # Checkmark badge inside PDF card
    bx, by = px + 29, py + 3
    c.rect(bx, by, 7, 6, EMERALD)
    c.put(bx + 1, by + 3, WHITE)
    c.put(bx + 2, by + 4, WHITE)
    c.put(bx + 3, by + 3, WHITE)
    c.put(bx + 4, by + 2, WHITE)
    c.put(bx + 5, by + 1, WHITE)

    for line_i in range(4):
        c.rect(px + 5, py + 17 + line_i * 7, 30 if line_i != 2 else 22, 2, LINE)

    c.rect(px + 4, py + 48, pw - 8, 11, SHADOW)
    c.glyphs(px + 6, py + 51, "SHA256", CAPS, EMERALD, 1)

    c.round_corners((3, 1, 1))
    return c


def main() -> None:
    ap = argparse.ArgumentParser(description="Build pixel-art SVG & PNG brand assets for paperget.")
    ap.add_argument("--out", type=Path, default=ROOT / "assets" / "brand")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, canvas, scale, title in (
        ("logo", logo(), 16, "paperget pixel logo"),
        ("banner", banner(), 4, "paperget: DOIs in. Verified PDFs out."),
    ):
        (args.out / f"{name}.svg").write_text(canvas.svg(scale, title), encoding="utf-8")
        canvas.png(scale).save(args.out / f"{name}.png", optimize=True)
        print(f"wrote {name}.svg and {name}.png ({canvas.w * scale}x{canvas.h * scale})")


if __name__ == "__main__":
    main()

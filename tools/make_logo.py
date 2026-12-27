# -*- coding: utf-8 -*-
"""Génère le logo Services Manager (SVG vectoriel -> PNG/ICO) avec Chromium (Playwright).

Concept « la carte » : des blocs de tailles différentes, comme les services sur la carte de la mémoire de l'accueil. Le
plus grand est ambre et porte le symbole marche/arrêt : c'est celui sur lequel vous pouvez agir.
Aplats seulement (ni dégradé ni halo). Variante simplifiée sous 48 px (trois blocs) pour rester lisible en 16 px.
Sorties : assets/logo/*.svg, assets/services_manager_logo.png (512), assets/services_manager_logo_1024.png,
assets/services_manager.ico (16 à 256 px), ui/logo.png, assets/logo/planche.png.
"""
import io
import math
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
LOGO_DIR = ASSETS / "logo"

TILE, EDGE = "#12303a", "#2f5b64"  # bleu pétrole, filet
AMBER, INK = "#f4b740", "#261800"
BLOCKS = ("#5f9aa0", "#3f7780", "#4c868e", "#2c5b65")


def block(x, y, w, h, fill, radius):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}"/>'


def power(cx, cy, r, width):
    """Symbole marche/arrêt : un cercle ouvert en haut et une tige."""
    gap = math.radians(36)
    dx, dy = r * math.sin(gap), r * math.cos(gap)
    return (f'<path d="M{cx + dx:.1f} {cy - dy:.1f}A{r} {r} 0 1 1 {cx - dx:.1f} {cy - dy:.1f}M{cx} {cy - r * 1.28:.1f}V{cy - r * .1:.1f}" '
            f'fill="none" stroke="{INK}" stroke-width="{width}" stroke-linecap="round"/>')


def logo_svg(small=False) -> str:
    tile = f'<rect x="56" y="56" width="912" height="912" rx="196" fill="{TILE}" stroke="{EDGE}" stroke-width="8"/>'
    if small:
        body = (block(184, 184, 440, 440, AMBER, 64) + block(676, 184, 164, 440, BLOCKS[0], 56)
                + block(184, 676, 656, 164, BLOCKS[1], 56) + power(404, 420, 116, 68))
    else:
        body = (block(196, 196, 400, 400, AMBER, 56) + block(632, 196, 196, 236, BLOCKS[0], 44)
                + block(632, 468, 196, 128, BLOCKS[3], 40) + block(196, 632, 236, 196, BLOCKS[1], 44)
                + block(468, 632, 360, 196, BLOCKS[2], 44) + power(396, 412, 102, 44))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">{tile}{body}</svg>'


def render(page, svg: str, size: int) -> Image.Image:
    page.set_viewport_size({"width": size, "height": size})
    sized = svg.replace('width="1024" height="1024"', f'width="{size}" height="{size}"')
    page.set_content(f'<html><body style="margin:0;background:transparent">{sized}</body></html>')
    return Image.open(
        io.BytesIO(page.screenshot(omit_background=True, clip={"x": 0, "y": 0, "width": size, "height": size}))
    ).convert("RGBA")


def main():
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    full, small = logo_svg(), logo_svg(small=True)
    (LOGO_DIR / "services-manager-logo.svg").write_text(full, encoding="utf-8")
    (LOGO_DIR / "services-manager-logo-small.svg").write_text(small, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        big = render(page, full, 1024)
        tiny = {s: render(page, small, s * 4).resize((s, s), Image.LANCZOS) for s in (16, 20, 24, 32, 40)}
        browser.close()
    big.save(ASSETS / "services_manager_logo_1024.png")
    big.resize((512, 512), Image.LANCZOS).save(ASSETS / "services_manager_logo.png")
    big.resize((512, 512), Image.LANCZOS).save(ROOT / "ui" / "logo.png")
    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    frames = [tiny[s] if s in tiny else big.resize((s, s), Image.LANCZOS) for s in sizes]
    frames[-1].save(ASSETS / "services_manager.ico", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    sheet = Image.new("RGBA", (1100, 520), (227, 235, 234, 255))
    sheet.paste(Image.new("RGBA", (1100, 260), (14, 37, 41, 255)), (0, 260))
    x = 20
    for s in (256, 128, 64, 48, 32, 24, 16):
        icon = frames[sizes.index(s)]
        for row in (0, 260):
            sheet.alpha_composite(icon, (x, row + (260 - s) // 2))
        x += s + 30
    sheet.save(LOGO_DIR / "planche.png")
    print("Logo généré :", ASSETS / "services_manager_logo.png")


if __name__ == "__main__":
    main()

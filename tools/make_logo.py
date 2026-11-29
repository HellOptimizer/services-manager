# -*- coding: utf-8 -*-
"""Génère le logo Services Manager (SVG vectoriel -> PNG/ICO) avec Chromium (Playwright).

Concept : un engrenage (un service Windows, une pièce du moteur) dont le centre porte le symbole marche/arrêt
(démarrer, arrêter, désactiver). Même famille que RegTweaker : tuile graphite, tracé or, sans texte, lisible en 16 px.
Sorties : assets/logo/*.svg, assets/services_manager_logo.png (512), assets/services_manager_logo_1024.png,
assets/services_manager.ico (16 → 256 px, variante simplifiée pour les petites tailles), assets/logo/planche.png.
"""
import io
import math
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
LOGO_DIR = ASSETS / "logo"

DEFS = """
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#232c42"/><stop offset=".55" stop-color="#121725"/><stop offset="1" stop-color="#07090f"/>
  </linearGradient>
  <radialGradient id="halo" cx=".5" cy=".45" r=".55">
    <stop offset="0" stop-color="#f3c96b" stop-opacity=".30"/><stop offset="1" stop-color="#f3c96b" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="gold" x1="0" y1="0" x2=".35" y2="1">
    <stop offset="0" stop-color="#fff0c2"/><stop offset=".38" stop-color="#f2c45f"/><stop offset="1" stop-color="#b9781f"/>
  </linearGradient>
  <linearGradient id="goldFill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#f2c45f" stop-opacity=".16"/><stop offset="1" stop-color="#f2c45f" stop-opacity=".02"/>
  </linearGradient>
  <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#ffffff" stop-opacity=".10"/><stop offset=".5" stop-color="#ffffff" stop-opacity="0"/>
  </linearGradient>
  <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
    <feGaussianBlur stdDeviation="18" result="b"/>
    <feColorMatrix in="b" type="matrix" values="0 0 0 0 .95  0 0 0 0 .72  0 0 0 0 .3  0 0 0 .55 0"/>
    <feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>"""


def gear_path(cx, cy, r_out, r_in, teeth, tooth_frac=0.42, tip_frac=0.30):
    """Contour d'engrenage : dents trapézoïdales régulières."""
    pts = []
    step = 2 * math.pi / teeth
    for i in range(teeth):
        a = i * step - math.pi / 2
        base_half, tip_half = step * tooth_frac / 2, step * tip_frac / 2
        for angle, radius in (
            (a - base_half, r_in),
            (a - tip_half, r_out),
            (a + tip_half, r_out),
            (a + base_half, r_in),
        ):
            pts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z"


def power(cx, cy, r, gap_deg, stem_top, stem_bottom, width):
    g = math.radians(gap_deg)
    x1, y1 = cx + r * math.sin(g), cy - r * math.cos(g)
    x2, y2 = cx - r * math.sin(g), cy - r * math.cos(g)
    return (
        f'<path d="M{x1:.1f} {y1:.1f} A{r} {r} 0 1 1 {x2:.1f} {y2:.1f}" fill="none" stroke="url(#gold)" '
        f'stroke-width="{width}" stroke-linecap="round"/>'
        # tige en rectangle arrondi : un dégradé ne s'applique pas à une ligne verticale (boîte de largeur nulle)
        f'<rect x="{cx - width / 2}" y="{stem_top - width / 2}" width="{width}" height="{stem_bottom - stem_top + width}" '
        f'rx="{width / 2}" fill="url(#gold)"/>'
    )


def logo_svg(small=False) -> str:
    if small:  # 16–32 px : moins de dents, traits plus épais
        gear = gear_path(512, 520, 372, 300, 8, 0.46, 0.32)
        stroke, sym = 64, power(512, 528, 112, 34, 362, 512, 64)
    else:
        gear = gear_path(512, 520, 360, 300, 10, 0.44, 0.30)
        stroke, sym = 40, power(512, 530, 118, 32, 366, 512, 40)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">
{DEFS}
<rect x="40" y="40" width="944" height="944" rx="232" fill="url(#bg)"/>
<rect x="40" y="40" width="944" height="944" rx="232" fill="url(#halo)"/>
<rect x="40" y="40" width="944" height="944" rx="232" fill="url(#gloss)"/>
<rect x="41.5" y="41.5" width="941" height="941" rx="230.5" fill="none" stroke="#ffffff" stroke-opacity=".09" stroke-width="3"/>
<g filter="url(#glow)">
  <path d="{gear}" fill="url(#goldFill)" stroke="url(#gold)" stroke-width="{stroke}" stroke-linejoin="round"/>
</g>
{sym}
</svg>"""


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
        tiny = {s: render(page, small, s * 4).resize((s, s), Image.LANCZOS) for s in (16, 20, 24, 32)}
        browser.close()
    big.save(ASSETS / "services_manager_logo_1024.png")
    big.resize((512, 512), Image.LANCZOS).save(ASSETS / "services_manager_logo.png")
    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    frames = [tiny[s] if s in tiny else big.resize((s, s), Image.LANCZOS) for s in sizes]
    frames[-1].save(ASSETS / "services_manager.ico", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    sheet = Image.new("RGBA", (1100, 420), (236, 233, 226, 255))
    sheet.paste(Image.new("RGBA", (1100, 210), (13, 16, 22, 255)), (0, 210))
    x = 20
    for s in (256, 128, 64, 48, 32, 24, 16):
        icon = frames[sizes.index(s)]
        for row in (0, 210):
            sheet.alpha_composite(icon, (x, row + (210 - s) // 2))
        x += s + 30
    sheet.save(LOGO_DIR / "planche.png")
    print("Logo généré :", ASSETS / "services_manager_logo.png")


if __name__ == "__main__":
    main()

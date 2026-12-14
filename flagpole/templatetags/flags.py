"""Flags drawn as inline SVG in their International Code of Signals colours.

Every flag is decoration only (aria-hidden): the signal's name and meaning are always
shown as text next to it, so nothing depends on seeing colour.
"""

from itertools import count

from django import template
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

register = template.Library()

RED = "#d7262e"
WHITE = "#ffffff"
BLUE = "#1d4f9c"
YELLOW = "#f7c600"
BLACK = "#111111"
OUTLINE = "#334155"

SQUARE = (90, 60, "0,0 90,0 90,60 0,60")
PENNANT = (150, 60, "0,0 150,22 150,38 0,60")
SWALLOWTAIL = (90, 60, "0,0 90,0 62,30 90,60 0,60")

_ids = count()


def _rect(x, y, w, h, fill):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>'


def _vstripes(width, colours):
    step = width / len(colours)
    return "".join(_rect(i * step, 0, step + 0.5, 60, c) for i, c in enumerate(colours))


def _cross(bg, fg, cx):
    return _rect(0, 0, 150, 60, bg) + _rect(cx - 7, 0, 14, 60, fg) + _rect(0, 23, 150, 14, fg)


NUMERALS = {
    1: _rect(0, 0, 150, 60, WHITE) + f'<circle cx="38" cy="30" r="14" fill="{RED}"/>',
    2: _rect(0, 0, 150, 60, BLUE) + f'<circle cx="38" cy="30" r="14" fill="{WHITE}"/>',
    3: _vstripes(150, [RED, WHITE, BLUE]),
    4: _cross(RED, WHITE, 38),
    5: _vstripes(150, [YELLOW, BLUE]),
    6: _rect(0, 0, 150, 30, BLACK) + _rect(0, 30, 150, 30, WHITE),
    7: _rect(0, 0, 150, 30, YELLOW) + _rect(0, 30, 150, 30, RED),
    8: _cross(WHITE, RED, 38),
    9: _rect(0, 0, 75, 30, WHITE) + _rect(75, 0, 75, 30, BLACK)
    + _rect(0, 30, 75, 30, RED) + _rect(75, 30, 75, 30, YELLOW),
}


def _y_stripes():
    stripes = "".join(_rect(x, -60, 9, 200, RED) for x in range(-60, 150, 18))
    return _rect(0, 0, 90, 60, YELLOW) + f'<g transform="rotate(-45 45 30)">{stripes}</g>'


def _checks():
    cells = []
    for row in range(4):
        for col in range(4):
            fill = BLUE if (row + col) % 2 == 0 else WHITE
            cells.append(_rect(col * 22.5, row * 15, 23, 15.5, fill))
    return "".join(cells)


FLAGS = {
    "AP": (PENNANT, _vstripes(150, [RED, WHITE, RED, WHITE, RED])),
    "A": (SWALLOWTAIL, _rect(0, 0, 45, 60, WHITE) + _rect(45, 0, 45, 60, BLUE)),
    "N": (SQUARE, _checks()),
    "L": (SQUARE, _rect(0, 0, 45, 30, YELLOW) + _rect(45, 0, 45, 30, BLACK)
          + _rect(0, 30, 45, 30, BLACK) + _rect(45, 30, 45, 30, YELLOW)),
    "Y": (SQUARE, _y_stripes()),
}


def _svg(shape, body, css):
    width, height, points = shape
    clip = f"flagclip{next(_ids)}"
    return mark_safe(
        f'<svg class="{css}" viewBox="-2 -2 {width + 4} {height + 4}" aria-hidden="true" '
        f'focusable="false" style="aspect-ratio:{width + 4}/{height + 4}">'
        f'<defs><clipPath id="{clip}"><polygon points="{points}"/></clipPath></defs>'
        f'<g clip-path="url(#{clip})">{body}</g>'
        f'<polygon points="{points}" fill="none" stroke="{OUTLINE}" stroke-width="1.5" '
        f'stroke-linejoin="round"/></svg>'
    )


def flag_svg(code, number=None, css=""):
    if code == "NUM":
        if number not in NUMERALS:  # Not chosen yet: a blank pennant marked "n".
            body = _rect(0, 0, 150, 60, "#e2e8f0") + (
                f'<text x="40" y="41" font-size="30" font-weight="700" fill="{OUTLINE}" '
                'font-family="system-ui,sans-serif">n</text>')
            return _svg(PENNANT, body, css)
        return _svg(PENNANT, NUMERALS[number], css)
    shape, body = FLAGS[code]
    return _svg(shape, body, css)


def _board(text, colour, css):
    return format_html(
        '<div class="{} flex items-center justify-center rounded-xl border-4 border-dashed '
        'font-black tracking-wide text-white {}" aria-hidden="true">{}</div>',
        css, colour, text,
    )


@register.simple_tag
def signal_flags(signal, number=None, size="md"):
    """The flags of a signal, top to bottom, or a board for an event message."""
    # Sized by height, so a pennant comes out longer than a square flag, as on a real pole.
    height = {"sm": "h-5", "md": "h-12", "lg": "h-20 sm:h-24", "xl": "h-[min(16vh,9rem)]"}[size]
    if signal.kind == "message":
        text = {"NEXT_FLIGHT": f"Flight {number if number else 'n'}", "RESUMES": "Racing soon"}.get(signal.code, signal.name)
        box = {"sm": "h-5 w-8 text-[0.4rem] border-2", "md": "h-12 w-20 text-sm",
               "lg": "h-20 w-32 sm:h-24 sm:w-40 text-2xl",
               "xl": "h-[min(16vh,9rem)] w-[min(40vw,16rem)] text-[min(4vw,2.5rem)]"}[size]
        colour = "bg-orange-600 border-orange-200" if signal.code == "RESUMES" else "bg-slate-800 border-slate-400"
        return _board(text, colour, f"{box} px-1 text-center leading-tight")
    parts = [flag_svg(code, number, css=f"{height} w-auto block") for code in signal.flag_list]
    return format_html(
        '<div class="flex flex-col items-start gap-1.5">{}</div>',
        format_html_join("", "{}", ((p,) for p in parts)),
    )

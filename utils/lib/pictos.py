"""Pictograms for the Larkin-hand diagrams: small drawings that stand for a thing the text names.

Each one is drawn in a 48-unit box centred on the origin and placed with pict(name, cx, cy, size),
so a pictogram reads the same at 28 units on a card as at 90 in a panel. They share larkin.py's
inks; a pictogram is a label in picture form and carries no claim of its own, so where one stands
for something the text does not describe (the shape of a cup, the look of a bull) it stays generic.

The comic library's props (comic.prop_*) are full scenery drawn base-on-y; reuse those for a scene,
these for a card or a node.
"""

import math

from lib.larkin import INK, MUTED, PAPER, CARD, RED, RED_TINT, GOLD, GOLD_EDGE, GOLD_TINT, BLUE, BLUE_TINT

WOOD = "#8a6440"
STONE = "#cdbb94"
STONE_EDGE = "#8d7650"
WATER = "#7d9bb0"
NIGHT = "#2c3550"
LEAF = "#5e7d3a"
WHEAT = "#d9b45a"
FIRE = "#d8742a"
FLESH = "#b88a62"

LW = 'stroke-linecap="round" stroke-linejoin="round"'


def _ink(w=2.2, fill="none", stroke=INK):
    return f'fill="{fill}" stroke="{stroke}" stroke-width="{w}" {LW}'


def figure(x, y, h=20, fill=MUTED, robe=None):
    """A small unindividuated person, feet on y, h tall: head and a robe, no face."""
    r = h * 0.14
    robe = robe or fill
    return (f'<circle cx="{x:.1f}" cy="{y - h + r:.1f}" r="{r:.1f}" fill="{fill}"/>'
            f'<path d="M{x - h * 0.2:.1f} {y:.1f} L{x - h * 0.13:.1f} {y - h * 0.62:.1f} '
            f'Q{x:.1f} {y - h * 0.76:.1f} {x + h * 0.13:.1f} {y - h * 0.62:.1f} L{x + h * 0.2:.1f} {y:.1f} Z" '
            f'fill="{robe}"/>')


def _flame(x, y, s=1.0, fill=FIRE):
    return (f'<path d="M{x} {y} q{-6 * s} {-6 * s} {-2 * s} {-14 * s} q{1 * s} {5 * s} {4 * s} {6 * s} '
            f'q{-1 * s} {-6 * s} {3 * s} {-11 * s} q{0 * s} {8 * s} {4 * s} {12 * s} q{3 * s} {4 * s} {-1 * s} {7 * s} Z" '
            f'fill="{fill}" stroke="{RED}" stroke-width="0.8"/>')


ART = {
    # a house at night, its door standing open: the thief's hour
    "house_night": lambda: (
        f'<rect x="-24" y="-24" width="48" height="48" rx="6" fill="{NIGHT}"/>'
        f'<circle cx="13" cy="-13" r="5.5" fill="{GOLD_TINT}"/><circle cx="15.5" cy="-15" r="5" fill="{NIGHT}"/>'
        '<circle cx="-14" cy="-16" r="0.9" fill="#fff"/><circle cx="-4" cy="-19" r="0.8" fill="#fff"/>'
        '<circle cx="3" cy="-12" r="0.7" fill="#fff"/>'
        f'<path d="M-16 20 V-1 L0 -12 L16 -1 V20 Z" fill="{STONE}" stroke="{INK}" stroke-width="1.4"/>'
        f'<rect x="-5" y="6" width="10" height="14" fill="{GOLD}"/>'
        f'<path d="M-5 6 L-10 8 V22 L-5 20 Z" fill="{WOOD}" stroke="{INK}" stroke-width="1"/>'
        f'<rect x="7" y="2" width="5" height="5" fill="#1d2338"/>'),
    # a letter: a sheet folded with its lines, for an epistle
    "letter": lambda: (
        f'<path d="M-16 -20 H10 L18 -12 V22 H-16 Z" {_ink(1.8, CARD)}/>'
        f'<path d="M10 -20 V-12 H18" {_ink(1.4)}/>'
        f'<path d="M-10 -10 H10 M-10 -3 H12 M-10 4 H12 M-10 11 H6" stroke="{MUTED}" stroke-width="1.6"/>'),
    "scroll": lambda: (
        f'<rect x="-16" y="-18" width="32" height="36" {_ink(1.8, CARD)}/>'
        f'<rect x="-21" y="-22" width="6" height="44" rx="3" fill="{WOOD}" stroke="{INK}" stroke-width="1.2"/>'
        f'<rect x="15" y="-22" width="6" height="44" rx="3" fill="{WOOD}" stroke="{INK}" stroke-width="1.2"/>'
        f'<path d="M-10 -10 H10 M-10 -3 H10 M-10 4 H10 M-10 11 H4" stroke="{MUTED}" stroke-width="1.5"/>'),
    # a sealed deed, for an inheritance (Jeremiah 32:10-11 seals a deed of purchase)
    "deed": lambda: (
        f'<rect x="-18" y="-14" width="36" height="28" rx="2" {_ink(1.8, CARD)}/>'
        f'<path d="M-12 -6 H12 M-12 0 H12 M-12 6 H2" stroke="{MUTED}" stroke-width="1.5"/>'
        f'<circle cx="12" cy="12" r="7" fill="{RED}"/><circle cx="12" cy="12" r="4" fill="none" stroke="{RED_TINT}" stroke-width="1"/>'
        f'<path d="M8 18 L6 24 M15 18 L17 24" stroke="{RED}" stroke-width="2"/>'),
    "open_book": lambda: (
        f'<path d="M0 -12 C-8 -18 -16 -18 -22 -15 V16 C-16 13 -8 13 0 18 C8 13 16 13 22 16 V-15 '
        f'C16 -18 8 -18 0 -12 Z" {_ink(1.8, CARD)}/><path d="M0 -12 V18" {_ink(1.4)}/>'
        f'<path d="M-17 -7 H-5 M-17 -1 H-5 M-17 5 H-7 M5 -7 H17 M5 -1 H17 M5 5 H15" stroke="{MUTED}" stroke-width="1.2"/>'),
    # a stack of closed books, for the commentaries
    "books": lambda: (
        f'<rect x="-20" y="8" width="40" height="11" rx="1.5" fill="{BLUE}" stroke="{INK}" stroke-width="1.2"/>'
        f'<rect x="-16" y="-3" width="34" height="11" rx="1.5" fill="{RED}" stroke="{INK}" stroke-width="1.2"/>'
        f'<rect x="-18" y="-14" width="36" height="11" rx="1.5" fill="{LEAF}" stroke="{INK}" stroke-width="1.2"/>'
        f'<path d="M-14 13.5 H14 M-11 2.5 H13 M-13 -8.5 H13" stroke="{PAPER}" stroke-width="1"/>'),
    "question": lambda: (
        f'<circle r="20" fill="{GOLD_TINT}" stroke="{GOLD_EDGE}" stroke-width="2"/>'
        f'<text y="11" font-size="32" text-anchor="middle" font-weight="bold" fill="{INK}">?</text>'),
    "hourglass": lambda: (
        f'<path d="M-14 -20 H14 M-14 20 H14" stroke="{WOOD}" stroke-width="4" {LW}/>'
        f'<path d="M-11 -18 Q-11 -4 0 0 Q-11 4 -11 18 H11 Q11 4 0 0 Q11 -4 11 -18 Z" {_ink(1.6, CARD)}/>'
        f'<path d="M-7 -12 H7 Q5 -4 0 -1 Q-5 -4 -7 -12 Z" fill="{WHEAT}"/>'
        f'<path d="M0 0 V12" stroke="{WHEAT}" stroke-width="1.2"/>'
        f'<path d="M-9 17 Q0 8 9 17 Z" fill="{WHEAT}"/>'),
    # a bowl tipped and pouring, for the bowl judgments
    "bowl": lambda: (
        f'<g transform="rotate(32 -4 -6)"><path d="M-22 -10 H14 Q12 6 -4 8 Q-20 6 -22 -10 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>'
        f'<ellipse cx="-4" cy="-10" rx="18" ry="3.5" fill="{GOLD_TINT}" stroke="{GOLD_EDGE}" stroke-width="1.2"/></g>'
        f'<path d="M10 -2 Q16 8 13 24" stroke="{RED}" stroke-width="4" fill="none" {LW}/>'),
    "lampstand7": lambda: (
        f'<path d="M0 -20 V18 M-16 18 H16" {_ink(2.6, stroke=GOLD_EDGE)}/>'
        + "".join(f'<path d="M0 6 Q{dx} 6 {dx} -14" {_ink(2.2, stroke=GOLD_EDGE)}/>' for dx in (-18, -12, -6, 6, 12, 18))
        + "".join(_flame(dx, -15, 0.45, GOLD) for dx in (-18, -12, -6, 0, 6, 12, 18))),
    "temple": lambda: (
        f'<path d="M-22 -8 L0 -22 L22 -8 Z" fill="{STONE}" stroke="{INK}" stroke-width="1.5"/>'
        f'<rect x="-22" y="-8" width="44" height="4" fill="{STONE}" stroke="{INK}" stroke-width="1.2"/>'
        + "".join(f'<rect x="{x}" y="-4" width="5" height="20" fill="{CARD}" stroke="{INK}" stroke-width="1"/>' for x in (-19, -9, 4, 14))
        + f'<rect x="-24" y="16" width="48" height="5" fill="{STONE}" stroke="{INK}" stroke-width="1.2"/>'),
    "temple_ruin": lambda: (
        f'<rect x="-22" y="14" width="44" height="6" fill="{STONE}" stroke="{INK}" stroke-width="1.2"/>'
        f'<rect x="-19" y="-6" width="5" height="20" fill="{CARD}" stroke="{INK}" stroke-width="1"/>'
        f'<rect x="-9" y="4" width="5" height="10" fill="{CARD}" stroke="{INK}" stroke-width="1"/>'
        f'<path d="M-9 4 L-6 1 L-4 4" fill="none" stroke="{INK}" stroke-width="1"/>'
        f'<rect x="6" y="5" width="12" height="7" fill="{STONE}" stroke="{INK}" stroke-width="1" transform="rotate(14 12 8)"/>'
        f'<rect x="-2" y="8" width="8" height="6" fill="{STONE}" stroke="{INK}" stroke-width="1" transform="rotate(-10 2 11)"/>'
        f'<path d="M-14 -14 q4 -6 2 -10 M-4 -12 q5 -5 1 -11" stroke="{MUTED}" stroke-width="2" fill="none" opacity="0.6"/>'),
    "cross": lambda: (
        f'<path d="M0 -22 V22 M-13 -9 H13" stroke="{WOOD}" stroke-width="6"/>'
        f'<path d="M-18 22 H18" stroke="{INK}" stroke-width="2"/>'),
    "tomb_open": lambda: (
        f'<path d="M-22 18 V-2 Q-18 -18 0 -19 Q18 -18 22 -2 V18 Z" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.4"/>'
        f'<path d="M-8 18 V2 Q0 -6 8 2 V18 Z" fill="#2a2016"/>'
        f'<circle cx="15" cy="10" r="8" fill="#a39274" stroke="#6e5f44" stroke-width="1.2"/>'),
    "crown": lambda: (
        f'<path d="M-20 12 L-22 -10 L-11 0 L0 -16 L11 0 L22 -10 L20 12 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.8" {LW}/>'
        f'<rect x="-20" y="12" width="40" height="6" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>'
        f'<circle cx="0" cy="15" r="2" fill="{RED}"/><circle cx="-11" cy="15" r="1.6" fill="{BLUE}"/><circle cx="11" cy="15" r="1.6" fill="{BLUE}"/>'),
    # the great white throne: light on a white seat, no figure (Revelation 20:11)
    "white_throne": lambda: (
        f'<circle cy="-4" r="22" fill="{GOLD_TINT}" opacity="0.8"/>'
        f'<path d="M-12 14 V-14 Q0 -22 12 -14 V14 Z" fill="#fbfaf6" stroke="#a9a090" stroke-width="1.4"/>'
        f'<rect x="-18" y="8" width="36" height="7" fill="#f2efe8" stroke="#a9a090" stroke-width="1.2"/>'
        f'<rect x="-22" y="15" width="44" height="6" fill="#f2efe8" stroke="#a9a090" stroke-width="1.2"/>'),
    # a raised tribunal, βῆμα (2 Corinthians 5:10)
    "bema": lambda: (
        f'<rect x="-22" y="2" width="44" height="18" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.4"/>'
        f'<rect x="-24" y="-2" width="48" height="5" fill="#e6d8b6" stroke="{STONE_EDGE}" stroke-width="1.2"/>'
        f'<rect x="-9" y="8" width="18" height="6" fill="#bfa982" stroke="{STONE_EDGE}" stroke-width="1"/>'
        f'<rect x="-6" y="14" width="12" height="6" fill="#bfa982" stroke="{STONE_EDGE}" stroke-width="1"/>'
        f'<path d="M-10 -2 V-14 Q0 -20 10 -14 V-2" fill="{CARD}" stroke="{STONE_EDGE}" stroke-width="1.4"/>'),
    "rings": lambda: (
        f'<circle cx="-7" cy="3" r="12" fill="none" stroke="{GOLD_EDGE}" stroke-width="4.5"/>'
        f'<circle cx="-7" cy="3" r="12" fill="none" stroke="{GOLD}" stroke-width="2.5"/>'
        f'<circle cx="8" cy="-3" r="12" fill="none" stroke="{GOLD_EDGE}" stroke-width="4.5"/>'
        f'<circle cx="8" cy="-3" r="12" fill="none" stroke="{GOLD}" stroke-width="2.5"/>'),
    # a doorway with light beyond it: "let us strive to enter that rest" (Hebrews 4:11)
    "door_light": lambda: (
        f'<rect x="-22" y="-22" width="44" height="44" rx="3" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.2"/>'
        f'<path d="M-11 22 V-6 Q0 -18 11 -6 V22 Z" fill="{GOLD_TINT}" stroke="{INK}" stroke-width="1.4"/>'
        f'<path d="M-11 22 L-20 24 M11 22 L20 24" stroke="{GOLD}" stroke-width="2"/>'
        f'<circle cx="0" cy="4" r="7" fill="{GOLD}" opacity="0.6"/>'),
    "family": lambda: (
        f'<path d="M-22 -2 L0 -20 L22 -2" fill="none" stroke="{INK}" stroke-width="2.2" {LW}/>'
        + figure(-11, 20, 22, INK) + figure(11, 20, 22, INK) + figure(0, 20, 14, MUTED)),
    # light without a figure, for "they will see his face" (Revelation 22:4): no face is drawn
    "radiance": lambda: (
        "".join(f'<path d="M0 0 L{22 * math.cos(a):.1f} {22 * math.sin(a):.1f}" stroke="{GOLD}" stroke-width="{2.4 if k % 2 else 1.2}"/>'
                for k, a in enumerate(i * math.pi / 8 for i in range(16)))
        + f'<circle r="11" fill="{GOLD_TINT}" stroke="{GOLD_EDGE}" stroke-width="1.6"/><circle r="6" fill="#fffbe6"/>'),
    "sun_dark": lambda: (
        f'<circle r="15" fill="{GOLD}" opacity="0.45"/><circle r="13" fill="#2a2016"/>'
        + "".join(f'<path d="M{17 * math.cos(a):.1f} {17 * math.sin(a):.1f} L{22 * math.cos(a):.1f} {22 * math.sin(a):.1f}" stroke="{GOLD_EDGE}" stroke-width="1.4" opacity="0.6"/>'
                  for a in (i * math.pi / 6 for i in range(12)))),
    "moon_dark": lambda: (
        f'<circle r="16" fill="#4a3d36"/><circle cx="-5" cy="-4" r="3" fill="#5c4d44"/><circle cx="6" cy="5" r="2.2" fill="#5c4d44"/>'),
    "falling_stars": lambda: "".join(
        f'<path d="M{x} {y} l{-9} {-12}" stroke="{GOLD}" stroke-width="1.4" opacity="0.7"/>'
        f'<path d="M{x} {y - 4} l1.2 2.8 3 .3 -2.3 2 .7 3 -2.6 -1.6 -2.6 1.6 .7 -3 -2.3 -2 3 -.3 Z" fill="{GOLD}"/>'
        for x, y in ((-10, -4), (8, -12), (14, 14), (-4, 18))),
    "lightning": lambda: (
        f'<path d="M6 -24 L-10 2 H0 L-8 24 L14 -6 H4 L12 -24 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.4" {LW}/>'),
    "cloud": lambda: (
        f'<g fill="#ffffff" stroke="{GOLD_EDGE}" stroke-width="1.5"><circle cx="-12" cy="4" r="9"/><circle cx="0" cy="-3" r="12"/>'
        f'<circle cx="13" cy="4" r="9"/></g><rect x="-13" y="2" width="27" height="10" fill="#ffffff"/>'
        f'<path d="M-21 12 H22" stroke="{GOLD_EDGE}" stroke-width="1.5"/>'
        f'<path d="M-6 -22 L-3 -14 M6 -22 L3 -14 M0 -24 V-15" stroke="{GOLD}" stroke-width="1.6"/>'),
    "trumpet": lambda: (
        f'<path d="M-22 6 Q-6 6 6 -4 Q12 -10 18 -20 L24 -12 Q14 -6 8 4 Q-4 14 -22 12 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.6" {LW}/>'
        f'<path d="M14 -24 Q30 -18 26 -6" fill="none" stroke="{GOLD_EDGE}" stroke-width="1.2" opacity="0.7"/>'),
    "four_winds": lambda: (
        f'<circle r="8" fill="{BLUE_TINT}" stroke="{BLUE}" stroke-width="1.4"/>'
        + "".join(f'<path d="M{10 * math.cos(a):.1f} {10 * math.sin(a):.1f} L{20 * math.cos(a):.1f} {20 * math.sin(a):.1f}" stroke="{BLUE}" stroke-width="2.2" {LW}/>'
                  f'<path d="M{20 * math.cos(a) + 5 * math.cos(a + 2.5):.1f} {20 * math.sin(a) + 5 * math.sin(a + 2.5):.1f} L{20 * math.cos(a):.1f} {20 * math.sin(a):.1f} L{20 * math.cos(a) + 5 * math.cos(a - 2.5):.1f} {20 * math.sin(a) + 5 * math.sin(a - 2.5):.1f}" fill="none" stroke="{BLUE}" stroke-width="2" {LW}/>'
                  for a in (math.pi * k / 2 for k in range(4)))),
    "flames": lambda: _flame(-8, 20, 1.6) + _flame(6, 20, 2.0, "#e8a03a") + _flame(-1, 22, 1.0, GOLD),
    "lake_fire": lambda: (
        f'<path d="M-24 6 Q-12 0 0 6 T24 6 V22 H-24 Z" fill="{RED}"/>'
        + _flame(-12, 6, 1.1) + _flame(4, 6, 1.4, "#e8a03a") + _flame(16, 8, 0.9)),
    "new_creation": lambda: (
        f'<circle cx="0" cy="4" r="17" fill="{BLUE_TINT}" stroke="{BLUE}" stroke-width="1.6"/>'
        f'<path d="M-12 -4 q6 -4 10 1 q5 4 2 8 q-6 3 -9 0 Z M4 10 q6 -3 9 2 q-2 5 -7 4 Z" fill="{LEAF}" opacity="0.85"/>'
        f'<path d="M-22 -18 A26 26 0 0 1 22 -18" fill="none" stroke="{GOLD}" stroke-width="2"/>'
        f'<circle cx="0" cy="-22" r="2.4" fill="{GOLD}"/>'),
    "globe": lambda: (
        f'<circle r="18" fill="{BLUE_TINT}" stroke="{BLUE}" stroke-width="1.6"/>'
        f'<path d="M-18 0 H18 M0 -18 C-10 -8 -10 8 0 18 M0 -18 C10 -8 10 8 0 18" fill="none" stroke="{BLUE}" stroke-width="1"/>'),
    "eye": lambda: (
        f'<path d="M-22 0 Q0 -18 22 0 Q0 18 -22 0 Z" fill="{CARD}" stroke="{INK}" stroke-width="2"/>'
        f'<circle r="7" fill="{BLUE}"/><circle r="3" fill="#1d2338"/><circle cx="-2" cy="-2" r="1.3" fill="#fff"/>'),
    "eye_open_lamp": lambda: (
        f'<path d="M-18 14 C-18 22 14 22 18 14 L24 10 L14 10 C10 8 -14 8 -18 14 Z" fill="{STONE}" stroke="{INK}" stroke-width="1.4"/>'
        + _flame(20, 9, 0.8, GOLD)
        + f'<path d="M-16 -8 Q0 -20 16 -8 Q0 4 -16 -8 Z" fill="{CARD}" stroke="{INK}" stroke-width="1.6"/>'
        f'<circle cy="-8" r="4.5" fill="{BLUE}"/><circle cy="-8" r="2" fill="#1d2338"/>'),
    "rooster": lambda: (
        f'<g transform="scale(0.9) translate(-4 26)">'
        '<path d="M-2 -2 L-4 -12 M4 -2 L4 -12" stroke="#c9a040" stroke-width="2"/>'
        '<path d="M-14 -24 Q-22 -34 -16 -46 Q-10 -36 -10 -30 Q-2 -14 12 -18 Q18 -22 16 -34 L20 -40 Q24 -42 24 -36 L26 -34 L22 -32 Q24 -22 18 -14 Q4 -6 -8 -12 Q-14 -16 -14 -24 Z" fill="#6b2c2c" stroke="#2a2016" stroke-width="1"/>'
        '<path d="M19 -41 q1 -6 4 -4 q2 -4 3 1" fill="#c0392b"/>'
        '<path d="M-16 -46 Q-26 -40 -22 -28 M-14 -42 Q-20 -30 -14 -24" fill="none" stroke="#2f4f3f" stroke-width="3"/></g>'),
    "olive_tree": lambda: (
        f'<path d="M-2 22 Q-4 10 0 2 Q-6 -2 -8 -8 M0 2 Q6 -2 8 -10" fill="none" stroke="{WOOD}" stroke-width="4" {LW}/>'
        f'<g fill="{LEAF}" opacity="0.9"><ellipse cx="-10" cy="-10" rx="10" ry="7"/><ellipse cx="8" cy="-14" rx="11" ry="8"/>'
        f'<ellipse cx="-1" cy="-20" rx="10" ry="6"/></g>'
        f'<g fill="#3f5a2a"><circle cx="-12" cy="-8" r="1.4"/><circle cx="6" cy="-12" r="1.4"/><circle cx="12" cy="-16" r="1.4"/></g>'),
    "supper_table": lambda: (
        f'<path d="M-24 6 H24" stroke="{WOOD}" stroke-width="4"/><path d="M-18 6 V20 M18 6 V20" stroke="{WOOD}" stroke-width="3"/>'
        f'<path d="M-15 -12 H-3 Q-3 -4 -8 -3 V2 H-5 V4 H-13 V2 H-10 V-3 Q-15 -4 -15 -12 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1"/>'
        f'<ellipse cx="11" cy="2" rx="9" ry="3" fill="#e9cf98" stroke="{WOOD}" stroke-width="1"/>'),
    # a Roman magistrate's folding seat, the sella curulis, for "handed over to Pilate" (Mark 15:1)
    "curule": lambda: (
        f'<path d="M-16 20 Q0 2 16 -6 M16 20 Q0 2 -16 -6" fill="none" stroke="{GOLD_EDGE}" stroke-width="3.4" {LW}/>'
        f'<rect x="-20" y="-12" width="40" height="7" rx="2" fill="{RED}" stroke="{INK}" stroke-width="1.2"/>'
        f'<path d="M-20 20 H-12 M12 20 H20" stroke="{INK}" stroke-width="2.4" {LW}/>'
        f'<path d="M-22 -16 H22" stroke="{GOLD_EDGE}" stroke-width="1.6" opacity="0"/>'),
    "goblet": lambda: (
        f'<path d="M-14 -20 H14 Q14 0 2 4 V14 H10 V20 H-10 V14 H-2 V4 Q-14 0 -14 -20 Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.6" {LW}/>'
        f'<path d="M-12 -16 H12 Q11 -6 0 -4 Q-11 -6 -12 -16 Z" fill="{RED}" opacity="0.85"/>'),
    "matzah": lambda: (
        f'<rect x="-20" y="-14" width="40" height="28" rx="4" fill="#e9cf98" stroke="{WOOD}" stroke-width="1.6"/>'
        + "".join(f'<circle cx="{x}" cy="{y}" r="1.2" fill="{WOOD}"/>' for x in (-12, -4, 4, 12) for y in (-7, 0, 7))
        + f'<path d="M-14 -14 V14 M14 -14 V14" stroke="{WOOD}" stroke-width="0.8" opacity="0.5"/>'),
    "seal_vow": lambda: (
        f'<circle r="18" fill="{RED}"/><circle r="13" fill="none" stroke="{RED_TINT}" stroke-width="1.2"/>'
        f'<path d="M-7 0 L-2 6 L8 -6" stroke="{PAPER}" stroke-width="3" fill="none" {LW}/>'),
    "bull": lambda: (
        f'<path d="M-20 -2 Q-20 -10 -10 -10 H10 Q16 -10 18 -14 L22 -12 Q20 -6 22 0 Q20 4 14 4 L14 16 H10 L9 6 H-8 L-9 16 H-13 L-14 4 Q-20 4 -20 -2 Z" fill="#7a5a3a" stroke="{INK}" stroke-width="1.2" {LW}/>'
        f'<path d="M18 -14 Q16 -20 12 -20 M21 -13 Q24 -19 22 -22" stroke="{CARD}" stroke-width="1.6" fill="none"/>'),
    "goat": lambda: (
        f'<path d="M-18 0 Q-18 -8 -10 -8 H8 Q12 -8 14 -12 L18 -11 Q18 -4 20 0 Q16 2 12 2 L12 16 H9 L8 4 H-7 L-8 16 H-11 L-12 2 Q-18 2 -18 0 Z" fill="#d9cfc0" stroke="{INK}" stroke-width="1.2" {LW}/>'
        f'<path d="M15 -12 Q12 -22 6 -22" stroke="{INK}" stroke-width="1.6" fill="none"/><path d="M18 0 L19 6" stroke="{INK}" stroke-width="1.2"/>'),
    "mercy_seat": lambda: (
        f'<rect x="-20" y="-2" width="40" height="18" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.4"/>'
        f'<rect x="-22" y="-6" width="44" height="5" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.2"/>'
        f'<path d="M-18 -6 Q-16 -18 -4 -20 M18 -6 Q16 -18 4 -20" fill="none" stroke="{GOLD_EDGE}" stroke-width="2.4"/>'
        f'<circle cx="-4" cy="-3" r="2" fill="{RED}"/><circle cx="3" cy="-4" r="1.6" fill="{RED}"/><circle cx="8" cy="-3" r="1.3" fill="{RED}"/>'),
    "wilderness": lambda: (
        f'<path d="M-24 16 Q-12 8 0 14 T24 12 V22 H-24 Z" fill="#e6d3a8"/>'
        f'<path d="M-24 4 L-12 -8 L-4 2 L6 -12 L24 6" fill="none" stroke="{STONE_EDGE}" stroke-width="1.6"/>'),
    "high_priest": lambda: (
        figure(0, 22, 44, INK, BLUE)
        + f'<rect x="-6" y="-2" width="12" height="12" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="0.8"/>'
        + "".join(f'<circle cx="{x}" cy="{y}" r="1.2" fill="{RED}"/>' for x in (-3, 0, 3) for y in (1, 4, 7))),
    "gate": lambda: (
        f'<rect x="-22" y="-16" width="44" height="38" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.4"/>'
        f'<path d="M-10 22 V0 Q0 -12 10 0 V22 Z" fill="#2a2016"/>'
        + "".join(f'<rect x="{x}" y="-22" width="7" height="6" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1"/>' for x in (-22, -11, 0, 11))),
    "sheaf": lambda: (
        "".join(f'<path d="M0 20 L{dx} -10" stroke="{WHEAT}" stroke-width="2"/>' for dx in (-10, -5, 0, 5, 10))
        + "".join(f'<ellipse cx="{dx}" cy="-14" rx="2.6" ry="7" fill="{WHEAT}" stroke="#a6823a" stroke-width="0.8" transform="rotate({dx * 1.6} {dx} -14)"/>' for dx in (-10, -5, 0, 5, 10))
        + f'<path d="M-6 8 H6" stroke="{WOOD}" stroke-width="3"/>'),
    "two_loaves": lambda: (
        f'<ellipse cx="-9" cy="4" rx="12" ry="8" fill="#d9a65a" stroke="{WOOD}" stroke-width="1.4"/>'
        f'<ellipse cx="9" cy="-2" rx="12" ry="8" fill="#d9a65a" stroke="{WOOD}" stroke-width="1.4"/>'
        f'<path d="M-15 2 Q-9 -2 -3 2 M3 -4 Q9 -8 15 -4" stroke="{WOOD}" stroke-width="1" fill="none"/>'),
    "dove": lambda: (
        f'<path d="M-20 4 Q-8 2 0 -2 Q-6 -14 -2 -22 Q8 -12 8 -2 Q14 -4 20 -8 Q18 0 12 4 Q2 10 -10 8 Z" fill="#ffffff" stroke="{INK}" stroke-width="1.4" {LW}/>'
        f'<circle cx="14" cy="-5" r="1" fill="{INK}"/>'
        + _flame(-2, 20, 0.7, GOLD) + _flame(8, 22, 0.6, GOLD)),
    "ark_boat": lambda: (
        f'<path d="M-22 4 H22 V-6 H-22 Z" fill="{WOOD}" stroke="#4a3420" stroke-width="1.2"/>'
        f'<path d="M-24 -6 L-20 -11 H20 L24 -6 Z" fill="#6e4e30" stroke="#4a3420" stroke-width="1"/>'
        f'<rect x="6" y="-4" width="5" height="7" fill="#3a2a1a"/>'
        f'<path d="M-24 10 Q-18 6 -12 10 T0 10 T12 10 T24 10" fill="none" stroke="{WATER}" stroke-width="2"/>'),
    "tower": lambda: (
        "".join(f'<rect x="{-20 + 5 * k}" y="{14 - 10 * k}" width="{40 - 10 * k}" height="10" fill="#c9a97a" stroke="#7a5a36" stroke-width="1"/>' for k in range(4))
        + f'<path d="M-4 -26 V-30 M4 -26 V-29" stroke="#5a3d22" stroke-width="1.4"/>'
        + f'<path d="M-24 24 H24" stroke="{INK}" stroke-width="1.4"/>'),
    "tree_garden": lambda: (
        f'<path d="M0 22 V2" stroke="{WOOD}" stroke-width="4"/>'
        f'<circle cy="-8" r="15" fill="{LEAF}"/><circle cx="-6" cy="-10" r="2.4" fill="{RED}"/><circle cx="6" cy="-4" r="2.4" fill="{RED}"/>'
        f'<circle cx="3" cy="-15" r="2.4" fill="{RED}"/>'),
    "tent_stars": lambda: (
        f'<rect x="-24" y="-24" width="48" height="48" rx="6" fill="{NIGHT}"/>'
        + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff"/>' for x, y, r in
                  ((-15, -15, 1), (-6, -18, 0.8), (4, -14, 1.1), (14, -19, 0.8), (17, -8, 0.9), (-18, -5, 0.7), (9, -6, 0.6), (-3, -8, 0.7)))
        + f'<path d="M-18 20 L0 -2 L18 20 Z" fill="#b89a6a" stroke="{STONE_EDGE}" stroke-width="1.2"/><path d="M0 -2 V20 M-4 20 L0 8 L4 20" stroke="#5a3d22" stroke-width="1.2" fill="none"/>'),
    "sea_parted": lambda: (
        f'<path d="M-24 -18 Q-18 -22 -12 -18 V20 H-24 Z" fill="{WATER}"/><path d="M24 -18 Q18 -22 12 -18 V20 H24 Z" fill="{WATER}"/>'
        f'<path d="M-12 20 V-18 M12 20 V-18" stroke="#5c7a8e" stroke-width="1.4"/>'
        f'<path d="M-12 20 H12" stroke="#d9cba4" stroke-width="5"/>'
        + figure(-3, 18, 11, INK) + figure(4, 16, 9, MUTED)),
    "broken_wall": lambda: (
        f'<path d="M-24 20 V-4 H-14 V-10 H-4 V2 L2 -4 L6 6 L10 2 V20 Z" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.4"/>'
        f'<path d="M-24 4 H-4 M-24 12 H10 M-14 -4 V4 M-8 4 V12 M0 12 V20" stroke="{STONE_EDGE}" stroke-width="0.9"/>'
        f'<rect x="12" y="12" width="9" height="7" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1" transform="rotate(18 16 15)"/>'
        f'<path d="M14 -6 q4 -8 0 -14 q8 4 6 14" fill="{FIRE}" opacity="0.7"/>'),
    "people": lambda: (figure(-14, 20, 22, MUTED) + figure(0, 18, 26, INK) + figure(14, 20, 22, MUTED)
                       + figure(-7, 22, 16, "#8a7a5e") + figure(7, 22, 16, "#8a7a5e")),
    "chasm": lambda: (
        f'<path d="M-24 -10 H-6 L-2 2 L-6 10 L-2 22 H-24 Z" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.2"/>'
        f'<path d="M24 -10 H6 L2 0 L6 12 L2 22 H24 Z" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.2"/>'
        f'<path d="M-4 -10 H4 L4 22 H-4 Z" fill="#1d1a16"/>'),
    "soul_with_christ": lambda: (
        f'<circle cy="-6" r="18" fill="{GOLD_TINT}" opacity="0.9"/>'
        + figure(0, 18, 30, "none", "none").replace('fill="none"', f'fill="#fffdf7" stroke="{GOLD_EDGE}" stroke-width="1.2" stroke-dasharray="2.5 2"')),
    "raised_body": lambda: (
        f'<circle cy="-8" r="18" fill="{GOLD}" opacity="0.35"/>'
        + figure(0, 18, 34, INK, "#fffdf7").replace(f'fill="#fffdf7"', f'fill="#fffdf7" stroke="{INK}" stroke-width="1.2"')
        + "".join(f'<path d="M{18 * math.cos(a):.1f} {-8 + 18 * math.sin(a):.1f} L{24 * math.cos(a):.1f} {-8 + 24 * math.sin(a):.1f}" stroke="{GOLD_EDGE}" stroke-width="1.4"/>'
                  for a in (-math.pi / 2 + k * math.pi / 5 - math.pi / 2.5 for k in range(5)))),
    "spring": lambda: (
        f'<path d="M-24 0 H-18 ' + " ".join(f'L{-15 + 6 * k} {-12 if k % 2 == 0 else 12}' for k in range(6)) + ' L18 0 H24" '
        f'fill="none" stroke="{INK}" stroke-width="2.4" {LW}/>'),
    "eclipse": lambda: (
        "".join(f'<path d="M{14 * math.cos(a):.1f} {14 * math.sin(a):.1f} L{22 * math.cos(a):.1f} {22 * math.sin(a):.1f}" stroke="{GOLD}" stroke-width="2" {LW}/>'
                for a in (i * math.pi / 8 for i in range(16)))
        + f'<circle r="14" fill="{GOLD}" opacity="0.75"/><circle r="12" fill="#1d1a16"/>'),
    "database": lambda: (
        f'<ellipse cx="0" cy="-14" rx="18" ry="6" fill="{CARD}" stroke="{INK}" stroke-width="1.8"/>'
        f'<path d="M-18 -14 V14 C-18 20 18 20 18 14 V-14" fill="{CARD}" stroke="{INK}" stroke-width="1.8"/>'
        f'<path d="M-18 0 C-18 6 18 6 18 0" fill="none" stroke="{INK}" stroke-width="1.4"/>'
        f'<ellipse cx="0" cy="-14" rx="18" ry="6" fill="none" stroke="{INK}" stroke-width="1.8"/>'),
    "gear": lambda: (
        "".join(f'<rect x="-3.5" y="-21" width="7" height="8" rx="1" fill="{MUTED}" transform="rotate({k * 45})"/>' for k in range(8))
        + f'<circle r="15" fill="{MUTED}"/><circle r="6" fill="{PAPER}"/>'),
    "page": lambda: (
        f'<path d="M-15 -20 H8 L16 -12 V20 H-15 Z" {_ink(1.8, CARD)}/><path d="M8 -20 V-12 H16" {_ink(1.4)}/>'
        f'<path d="M-9 -8 H10 M-9 -1 H10 M-9 6 H10 M-9 13 H4" stroke="{MUTED}" stroke-width="1.4"/>'),
    "quill": lambda: (
        f'<path d="M20 -22 C6 -18 -6 -4 -12 16 L-14 22" {_ink(2)}/>'
        f'<path d="M20 -22 C18 -6 6 6 -10 10" {_ink(1.8, GOLD_TINT)}/><path d="M-4 0 L8 -12" {_ink(1.2)}/>'),
    "browser": lambda: (
        f'<rect x="-22" y="-18" width="44" height="36" rx="3" {_ink(1.8, CARD)}/>'
        f'<path d="M-22 -10 H22" {_ink(1.4)}/><circle cx="-17" cy="-14" r="1.4" fill="{RED}"/><circle cx="-12" cy="-14" r="1.4" fill="{GOLD}"/>'
        f'<path d="M-15 -2 H15 M-15 5 H9 M-15 12 H12" stroke="{MUTED}" stroke-width="1.4"/>'),
    "cloud_server": lambda: (
        f'<g fill="{BLUE_TINT}" stroke="{BLUE}" stroke-width="1.6"><circle cx="-10" cy="2" r="9"/><circle cx="2" cy="-6" r="12"/>'
        f'<circle cx="14" cy="3" r="8"/></g><rect x="-11" y="0" width="26" height="11" fill="{BLUE_TINT}"/>'
        f'<path d="M-19 11 H22" stroke="{BLUE}" stroke-width="1.6"/>'),
    "magnifier": lambda: (
        f'<circle cx="-4" cy="-4" r="13" fill="{BLUE_TINT}" stroke="{INK}" stroke-width="2.4"/>'
        f'<path d="M6 6 L20 20" stroke="{WOOD}" stroke-width="5" {LW}/>'),
    "anchor": lambda: (
        f'<circle cy="-16" r="4.5" fill="none" stroke="{INK}" stroke-width="2.4"/>'
        f'<path d="M0 -11 V20 M-10 -4 H10 M-18 6 Q-14 20 0 20 Q14 20 18 6" fill="none" stroke="{INK}" stroke-width="2.6" {LW}/>'
        f'<path d="M-21 9 L-18 4 L-14 9 M21 9 L18 4 L14 9" fill="none" stroke="{INK}" stroke-width="2" {LW}/>'),
    "garment": lambda: (
        f'<path d="M-22 -16 H22 V16 H-22 Z" fill="{BLUE_TINT}" stroke="{BLUE}" stroke-width="1.6"/>'
        f'<path d="M-22 -10 H22 M-22 10 H22" stroke="{BLUE}" stroke-width="1"/>'
        + "".join(f'<path d="M{x} {y} q-2 6 0 9 M{x} {y} q2 6 0 9 M{x} {y} v10" stroke="{BLUE}" stroke-width="1.2" fill="none"/>'
                  for x, y in ((-21, 16), (21, 16)))),
    "hebrew_letter": lambda: (
        f'<rect x="-20" y="-20" width="40" height="40" rx="4" fill="{GOLD_TINT}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>'
        f'<text y="11" font-size="30" text-anchor="middle" fill="{INK}">א</text>'),
    "chain_link": lambda: (
        f'<rect x="-22" y="-7" width="24" height="14" rx="7" fill="none" stroke="{INK}" stroke-width="3" transform="rotate(-30 -10 0)"/>'
        f'<rect x="-2" y="-7" width="24" height="14" rx="7" fill="none" stroke="{INK}" stroke-width="3" transform="rotate(-30 10 0)"/>'),
    "map_context": lambda: (
        f'<path d="M-22 -16 L-8 -20 L8 -14 L22 -18 V16 L8 20 L-8 14 L-22 18 Z" fill="#efe4d0" stroke="{INK}" stroke-width="1.6" {LW}/>'
        f'<path d="M-8 -20 V14 M8 -14 V20" stroke="{INK}" stroke-width="1" opacity="0.6"/>'
        f'<path d="M-16 4 Q-10 -6 -2 0 T14 -4" fill="none" stroke="{WATER}" stroke-width="2"/>'
        f'<circle cx="4" cy="6" r="2.6" fill="{RED}"/>'),
    "check_review": lambda: (
        f'<circle r="20" fill="{CARD}" stroke="{INK}" stroke-width="2"/>'
        f'<path d="M-9 0 L-2 8 L11 -8" stroke="{RED}" stroke-width="4" fill="none" {LW}/>'),
}


def pict(name, cx, cy, size=40, extra=""):
    k = size / 48
    return f'<g transform="translate({cx:.1f} {cy:.1f}) scale({k:.3f})"{extra}>{ART[name]()}</g>'

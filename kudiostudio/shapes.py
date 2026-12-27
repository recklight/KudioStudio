# -*- coding: utf-8 -*-
"""The line icons, as SVG text.

The server hands them to the page as ``/icons.json``, and the page draws
them inline. Drawn on a 24-unit grid with a 2-unit round stroke;
``currentColor`` marks the solid parts.
"""
from __future__ import annotations

from typing import Dict
from xml.etree import ElementTree

#: SVG body per icon. ``fill="currentColor"`` marks the solid shapes; every
#: other element is stroked.
SHAPES: Dict[str, str] = {
    # transport
    "play": '<path d="M7 4.8v14.4a1 1 0 0 0 1.5.86l11.6-7.2a1 1 0 0 0 0-1.72'
            'L8.5 3.94A1 1 0 0 0 7 4.8z" fill="currentColor" stroke="none"/>',
    "stop": '<rect x="5.5" y="5.5" width="13" height="13" rx="2" '
            'fill="currentColor" stroke="none"/>',
    # the top bar
    "open": '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.2h7.5A2.5 2.5 0 0 1 21 9.7'
            'v7.8a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/>',
    "save": '<path d="M5 3.5h10.5L20.5 8.5V19a1.5 1.5 0 0 1-1.5 1.5H5'
            'A1.5 1.5 0 0 1 3.5 19V5A1.5 1.5 0 0 1 5 3.5z"/>'
            '<path d="M7.5 3.5v4.5h7V3.5M7.5 20.5v-6.5h9v6.5"/>',
    "undo": '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
    "revert": '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1"/><path d="M3.5 4v5h5"/>',
    "zoom-in": '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.4-4.4'
               'M11 8.2v5.6M8.2 11h5.6"/>',
    "zoom-full": '<path d="M8 3.5H5.5a2 2 0 0 0-2 2V8M16 3.5h2.5a2 2 0 0 1 2 2V8'
                 'M3.5 16v2.5a2 2 0 0 0 2 2H8M20.5 16v2.5a2 2 0 0 1-2 2H16"/>'
                 '<path d="M7 12h10"/>',
    # the tool rail, one per panel; inspect is the analysis settings, the
    # selection and the levels
    "inspect": '<path d="M3 12.5h3.4l2.3-6.5 4.4 12.5 3-9 1.8 3H21"/>',
    "effects": '<path d="M6 4v5M6 13v7M12 4v9M12 17v3M18 4v2M18 10v10"/>'
               '<circle cx="6" cy="11" r="2"/><circle cx="12" cy="15" r="2"/>'
               '<circle cx="18" cy="8" r="2"/>',
    "enhance": '<path d="M11 3.5 12.9 9 18.5 11l-5.6 2L11 18.5 9.1 13 3.5 11'
               'l5.6-2z"/><path d="M18.5 15.5v5M16 18h5"/>',
    "compare": '<path d="M4 8h15M15.5 4.5 19 8l-3.5 3.5"/>'
               '<path d="M20 16H5M8.5 12.5 5 16l3.5 3.5"/>',
    "record": '<circle cx="12" cy="12" r="8"/>'
              '<circle cx="12" cy="12" r="3.6" fill="currentColor" stroke="none"/>',
    "synthesize": '<path d="M12 3.5 20.5 8 12 12.5 3.5 8z"/>'
                  '<path d="m3.5 12 8.5 4.5 8.5-4.5M3.5 16l8.5 4.5 8.5-4.5"/>',
    "manifest": '<path d="M9 6h11M9 12h11M9 18h11"/>'
                '<circle cx="4.8" cy="6" r="1" fill="currentColor" stroke="none"/>'
                '<circle cx="4.8" cy="12" r="1" fill="currentColor" stroke="none"/>'
                '<circle cx="4.8" cy="18" r="1" fill="currentColor" stroke="none"/>',
    "pitch": '<path d="M9 17.5V5.5l11-2v12"/>'
             '<circle cx="6.5" cy="17.5" r="2.5"/><circle cx="17.5" cy="15.5" r="2.5"/>',
    "metrics": '<path d="M4 20h16M7 16.5v-4M12 16.5V6M17 16.5v-7"/>',
    "batch": '<rect x="8" y="8" width="12.5" height="12.5" rx="2"/>'
             '<path d="M16 8V5.5a2 2 0 0 0-2-2H5.5a2 2 0 0 0-2 2V14a2 2 0 0 0 2 2H8"/>',
    # a list, and a lens over it
    "survey": '<path d="M4 6h10M4 11h6M4 16h5"/><circle cx="15.5" cy="14.5" r="4"/>'
              '<path d="m18.5 17.5 2.5 2.5"/>',
    "claude": '<path d="M4.5 5h15A1.5 1.5 0 0 1 21 6.5v9a1.5 1.5 0 0 1-1.5 1.5H10'
              'l-4.5 3.5V17h-1A1.5 1.5 0 0 1 3 15.5v-9A1.5 1.5 0 0 1 4.5 5z"/>'
              '<path d="M7.5 9.5h9M7.5 12.5h6"/>',
    # the close mark on the panel view over the plots
    "close": '<path d="M7 7l10 10M17 7 7 17"/>',
    # the verdicts of the checks, no two of one outline, so they are told apart
    # at 14 px and in grey as well. What stands in a solid one takes --mark-ink,
    # and the triangle's edge --mark-edge, from .mark in app.css
    "v-unusable": '<rect x="2.5" y="2.5" width="19" height="19" rx="3.5" '
                  'fill="currentColor" stroke="none"/>'
                  '<path d="M8.2 8.2l7.6 7.6M15.8 8.2l-7.6 7.6" '
                  'stroke="var(--mark-ink, #fff)" stroke-width="2.6"/>',
    "v-look": '<path d="M12 3 22.2 20.6H1.8z" fill="currentColor" '
              'stroke="var(--mark-edge, currentColor)" stroke-width="1.6"/>'
              '<path d="M12 9.6v5" stroke="var(--mark-ink, #1a2127)" stroke-width="2.6"/>'
              '<circle cx="12" cy="17.7" r="1.4" fill="var(--mark-ink, #1a2127)" '
              'stroke="none"/>',
    "v-unsure": '<circle cx="12" cy="12" r="9.2"/>'
                '<path d="M9.3 9.6a2.8 2.8 0 1 1 4.1 2.5c-.9.5-1.4 1-1.4 2"/>'
                '<circle cx="12" cy="17.3" r="1.2" fill="currentColor" stroke="none"/>',
    "v-unseen": '<circle cx="12" cy="12" r="9.2" stroke-dasharray="3.3 3.3"/>',
    "v-pass": '<path d="M4.5 12.8 9.8 18 19.5 6.8" stroke-width="2.8"/>',
    "v-note": '<circle cx="12" cy="12" r="3.2" fill="currentColor" stroke="none"/>',
    # the list of what the checks found: a line that was played, and one with no
    # sound to play. Headphones, for a tick is what a pass has
    "heard": '<path d="M4 14.5V12a8 8 0 0 1 16 0v2.5"/>'
             '<rect x="3" y="13.5" width="4.5" height="7" rx="1.6"/>'
             '<rect x="16.5" y="13.5" width="4.5" height="7" rx="1.6"/>',
    "mute": '<path d="M4 9.5h3.2L12 5.5v13l-4.8-4H4z"/><path d="m16 9.5 5 5M21 9.5l-5 5"/>',
    # a folder of recordings to check
    "folder": '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.2h7.5A2.5 2.5 0 0 1 21 9.7'
              'v7.8a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/>'
              '<path d="M7 14h1.6l1.2-2.6 2 5 1.4-3.4.9 1H17" stroke-width="1.5"/>',
    # the bar over an open file
    "crop": '<path d="M4 4v16M20 4v16"/><path d="M8 12h8M8 9v6M16 9v6"/>',
    "delete": '<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l.8 12a1.5 1.5 0 0 0 1.5 1.4h6.4'
              'a1.5 1.5 0 0 0 1.5-1.4l.8-12"/>',
    "back": '<path d="M10 6 4 12l6 6M4 12h16"/>',
    "chev-right": '<path d="m9 6 6 6-6 6"/>',
    "chev-down": '<path d="m6 9 6 6 6-6"/>',
}


#: the icons drawn here, which a plugin may not redraw
BUILT_IN = frozenset(SHAPES)


def register(name: str, body: str) -> None:
    """Add a plugin panel's icon under *name*.

    The body has to parse as SVG, which is what the page needs before it
    draws it on the rail. A built-in name is refused, so a plugin cannot
    change how a built-in tool looks.
    """
    if name in BUILT_IN:
        raise ValueError(f"icon {name!r} is a built-in one")
    try:
        ElementTree.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{body}</svg>')
    except ElementTree.ParseError:
        raise ValueError(f"icon {name!r} is not valid SVG") from None
    SHAPES[name] = body


__all__ = ["SHAPES", "BUILT_IN", "register"]

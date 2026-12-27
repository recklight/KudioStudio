# -*- coding: utf-8 -*-
"""Colours shared by the views and the panels.

The server writes each one into ``/theme.css`` as a CSS custom property
(`kudiostudio.web.server.theme_css`): the stylesheets use them from there,
and the plots read them off the root element as they draw.

There are two looks, and Settings has the choice. The window opens in the dark
one, DARK at the end: blue-black grounds with the plots darkest of all, cyan
for what can be pressed and what is chosen, and amber for the stretch that is
selected, so that where the edit is never has to be looked for. The names
below are the light one's, which is paper: grounds a shade apart, dark text,
and one teal for all three.

In both, the colours that say something are kept for the verdicts and the
plots, and none of them says it alone: a verdict has a shape of its own and a
sentence that warns has a mark in front.
"""

# ------------------------------------------------------------------- grounds

#: behind everything: the page, the top bar, the status bar
BASE_COLOR = "#e9eced"
#: panels, the side columns, dialogs
SURFACE_COLOR = "#f7f8f8"
#: what is filled in or pressed: inputs, buttons, menus
RAISED_COLOR = "#ffffff"
#: what is read: lists and tables. On paper it is RAISED again; in the dark it
#: is darker than the panel around it, as the plots are
LIST_COLOR = RAISED_COLOR
#: under the mouse
HOVER_COLOR = "#edf1f2"
#: while the button is down
PRESSED_COLOR = "#dfe5e7"
#: hairlines between areas
BORDER_COLOR = "#d3d9dc"
#: edges of the things you can click or type into. 3:1 on every ground, so a
#: box is seen to be one
EDGE_COLOR = "#7b8790"
#: those edges under the mouse. On paper they go as dark as the text, whichever
#: of TEXT_SETS that comes from
EDGE_HOVER = "var(--text)"

# ---------------------------------------------------------------------- text

#: ordinary text
TEXT_COLOR = "#1a2127"
#: explanatory one-liners under a control group
HINT_COLOR = "#56626c"
#: text of a control that cannot be used right now
DISABLED_COLOR = "#98a2a9"
#: a kudio call, as it would be typed
CALL_COLOR = "#56626c"

# ------------------------------------------------- what is pressed or chosen

#: the Play button, a checked box, the line beside the chosen row, the frame
#: around the part of the clip that is on screen
PRIMARY_COLOR = "#0b5d6b"
PRIMARY_HOVER = "#084a56"
PRIMARY_PRESSED = "#063a44"
#: the ground of a chosen row, behind text that stays TEXT_COLOR
PRIMARY_SOFT = "#dcebee"
#: text that can be clicked like a link
PRIMARY_TEXT = "#0b5d6b"
#: text and marks drawn on a filled button
INK_COLOR = "#ffffff"
#: the ring around what the keyboard is on
FOCUS_COLOR = "#0b5d6b"
#: the one of a few that is on, and a button that stays down: the ground, the
#: words on it, the edge, and the same edge where there is no border to colour
CHOSEN_COLOR = "var(--text)"
CHOSEN_INK = RAISED_COLOR
CHOSEN_EDGE = CHOSEN_COLOR
CHOSEN_RING = "none"
#: the time beside the Play button
CLOCK_COLOR = "var(--text)"
#: the light around the main buttons and a switch that is on, around the logo,
#: and in two corners of the window. Paper gives off none
GLOW = "none"
MARK_GLOW = "none"
GROUND = "none"
#: under what lies over the window: dialogs and menus
SHADOW = "0 12px 36px rgba(26, 33, 39, 0.18), 0 1px 2px rgba(26, 33, 39, 0.12)"

# ------------------------------------------------------- what a sentence says

#: something is wrong with the audio itself -- clipping, silence, a bad rate --
#: or it could not be read or written
WARN_COLOR = "#b8241c"
#: something to know before going on: what is still missing, what will not play
CAUTION_COLOR = "#8a5300"
#: a measurement that came back clean
OK_COLOR = "#1d7a45"
#: an older name for CAUTION_COLOR, kept for the plugins that use it
ACCENT_COLOR = CAUTION_COLOR

# ------------------------------------------- the verdict on a recording's mark

V_UNUSABLE_COLOR = "#b8241c"
#: the triangle, what stands in it, and its edge: yellow is only 2.2:1 on
#: white, so the edge is what gives it an outline
V_LOOK_COLOR = "#e9a100"
V_LOOK_INK = "#1a2127"
V_LOOK_EDGE = "#9a6a00"
V_UNSURE_COLOR = "#56626c"
V_UNSEEN_COLOR = "#4a6785"
V_PASS_COLOR = "#1d7a45"
V_NOTE_COLOR = "#7b8790"

# ----------------------------------------------------------------- the plots

#: the plots' background
CANVAS_COLOR = "#ffffff"
#: the lines behind the trace, lighter than a hairline
GRID_COLOR = "#e4e8ea"
#: axis ticks and labels
AXIS_COLOR = "#5d6972"
#: waveform trace
WAVE_COLOR = "#35566a"
#: what the trace fades to along its middle, and the strip with the whole clip.
#: Ink on paper does not fade
WAVE_MID = WAVE_COLOR
#: the selected stretch, or the one a check found something in
SELECT_COLOR = "#0b5d6b"
SELECT_FILL = "rgba(11, 93, 107, 0.16)"
PLAYHEAD_COLOR = "#1a2127"
#: markers -- deliberately not the selection colour, since both can be on
#: screen at once and "which of these is the thing I am editing" has to be
#: answerable at a glance
MARKER_COLOR = "#7448b8"
#: the short-term loudness curve drawn over the waveform. Warm against the
#: waveform's blue, because both are on screen at once.
LOUDNESS_COLOR = "#a86400"
#: the time-frequency image. Inferno runs black-purple-orange-yellow and is
#: perceptually uniform, so a level reads the same anywhere in the image.
SPECTRUM_MAP = "inferno"
#: over the image teal is lost in the purple and a dark playhead in the black,
#: so the selection and the playhead are white there and the markers lighter.
#: Amber shows on it as well as anywhere, and in the dark only the fill is thinner
SELECT_ON_IMAGE = "#ffffff"
SELECT_FILL_ON_IMAGE = "rgba(255, 255, 255, 0.16)"
MARKER_ON_IMAGE = "#b79cf0"
#: the f0 contour drawn over the spectrogram. A curve has to be outside the
#: colour map's ramp to read as an overlay rather than as part of the image,
#: and inferno never reaches cyan.
PITCH_COLOR = "#3ff0ff"
#: one for each folder in the spectra and the timeline, in this order. From
#: the sixth on they are picked to stand clear of the ones before them for red-
#: and green-blind eyes too; the legend and the readout still name the folder
SERIES_COLORS = ("#0b5d6b", "#a86400", "#7448b8", "#1d7a45", "#b8241c",
                 "#101088", "#f83888", "#3888b0", "#103810", "#d810f8")


def mix(a: str, b: str, t: float) -> str:
    """The colour *t* of the way from *a* to *b*, both ``#rrggbb``.

    For the in-between shades -- a highlight's top edge, a dimmed accent --
    so that changing a colour above changes them with it.
    """
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb))


# ------------------------------------------------------------- the dark look

#: what is another colour in the dark look; a name left out is the same in both
DARK = {
    "BASE_COLOR": "#0b0f15",
    "SURFACE_COLOR": "#10161e",
    "RAISED_COLOR": "#16202b",
    "LIST_COLOR": "#0d1219",
    "HOVER_COLOR": "#1d2a38",
    "PRESSED_COLOR": "#253445",
    "BORDER_COLOR": "#1b2633",
    "EDGE_COLOR": "#5a6e83",
    "EDGE_HOVER": "#1da4c7",
    "TEXT_COLOR": "#d6e2ee",
    "HINT_COLOR": "#899baf",
    "DISABLED_COLOR": "#4a5a6e",
    "CALL_COLOR": "#6fd3f5",
    "PRIMARY_COLOR": "#1fc6f0",
    "PRIMARY_HOVER": "#5ad8f6",
    "PRIMARY_PRESSED": "#0f9fc6",
    "PRIMARY_SOFT": "#12303e",
    "PRIMARY_TEXT": "#84e0f7",
    "INK_COLOR": "#04121a",
    "FOCUS_COLOR": "#84e0f7",
    "CHOSEN_COLOR": "#12303e",
    "CHOSEN_INK": "#84e0f7",
    "CHOSEN_EDGE": "#1fc6f0",
    "CHOSEN_RING": "inset 0 0 0 1px #1fc6f0",
    "CLOCK_COLOR": "#84e0f7",
    "GLOW": "0 0 0 1px rgba(31, 198, 240, 0.35), 0 0 18px rgba(31, 198, 240, 0.25)",
    "MARK_GLOW": "drop-shadow(0 0 6px rgba(31, 198, 240, 0.45))",
    "GROUND": "radial-gradient(1200px 600px at -10% -20%, rgba(31, 198, 240, 0.07), "
              "transparent 60%), radial-gradient(900px 500px at 110% 120%, "
              "rgba(169, 147, 245, 0.05), transparent 60%)",
    "SHADOW": "0 14px 36px rgba(0, 0, 0, 0.5), 0 0 0 1px rgba(31, 198, 240, 0.08)",
    "WARN_COLOR": "#ff5f73",
    "CAUTION_COLOR": "#ffb02e",
    "OK_COLOR": "#3ddc97",
    "ACCENT_COLOR": "#ffb02e",
    "V_UNUSABLE_COLOR": "#ff5f73",
    "V_LOOK_COLOR": "#ffb02e",
    "V_LOOK_INK": "#0b0f15",
    "V_LOOK_EDGE": "#ffb02e",
    "V_UNSURE_COLOR": "#899baf",
    "V_UNSEEN_COLOR": "#7aa7ff",
    "V_PASS_COLOR": "#3ddc97",
    "V_NOTE_COLOR": "#5a6e83",
    "CANVAS_COLOR": "#06090d",
    "GRID_COLOR": "#141c26",
    "AXIS_COLOR": "#7488a0",
    "WAVE_COLOR": "#38b6ff",
    "WAVE_MID": "rgba(56, 182, 255, 0.55)",
    "SELECT_COLOR": "#ffb02e",
    "SELECT_FILL": "rgba(255, 176, 46, 0.18)",
    "SELECT_ON_IMAGE": "#ffb02e",
    "SELECT_FILL_ON_IMAGE": "rgba(255, 176, 46, 0.1)",
    "PLAYHEAD_COLOR": "#ffffff",
    "MARKER_COLOR": "#a993f5",
    "LOUDNESS_COLOR": "#f0d264",
    "SERIES_COLORS": ("#1fc6f0", "#f0d264", "#b078f8", "#38dca0", "#ff5f73",
                      "#1060d8", "#886010", "#b0f8d8", "#886088", "#f88810"),
}

#: the text colours Settings offers, over each look's own grounds: TEXT is
#: what is read, HINT what explains it, AXIS the plots' figures. "standard" is
#: the three above. Against SURFACE, light, the text and hints stand at 15.3:1
#: and 5.9:1 in standard, 18.1 and 8.5 bright, 15.0 and 6.2 warm, 19.7 and
#: 12.1 high; the axis against CANVAS at 5.6, 8.0, 6.6 and 12.8. Dark, the
#: text is at 13.8, 17.0, 14.7 and 18.2, the hints at 6.4, 9.8, 7.7 and 12.9,
#: the axis at 5.5, 9.4, 7.0 and 12.6. On paper "bright" is darker ink.
#: Warnings, passes and the plots' own colours keep theirs, since they carry
#: a meaning
TEXT_SETS = {
    "light": {
        "standard": {},
        "bright": {"text": "#0b0f12", "hint": "#3f4a53", "axis": "#47525b"},
        "warm": {"text": "#2a2018", "hint": "#6a5a48", "axis": "#6a5a48"},
        "high": {"text": "#000000", "hint": "#2b333a", "axis": "#2b333a"},
    },
    "dark": {
        "standard": {},
        "bright": {"text": "#f4f8fc", "hint": "#b0c0d2", "axis": "#a3b4c6"},
        "warm": {"text": "#f1e6d2", "hint": "#b8a78c", "axis": "#a8977c"},
        "high": {"text": "#ffffff", "hint": "#d0dbe6", "axis": "#c2cfdc"},
    },
}


def in_look(name: str, look: str):
    """What *name*, one of the names above, is in the "light" or "dark" look."""
    return DARK.get(name, globals()[name]) if look == "dark" else globals()[name]

__all__ = ["ACCENT_COLOR", "AXIS_COLOR", "BASE_COLOR", "BORDER_COLOR", "CALL_COLOR",
           "CANVAS_COLOR", "CAUTION_COLOR", "CHOSEN_COLOR", "CHOSEN_EDGE", "CHOSEN_INK",
           "CHOSEN_RING", "CLOCK_COLOR", "DARK", "DISABLED_COLOR", "EDGE_COLOR", "EDGE_HOVER",
           "FOCUS_COLOR", "GLOW", "GRID_COLOR", "GROUND", "HINT_COLOR", "HOVER_COLOR", "INK_COLOR",
           "LIST_COLOR", "LOUDNESS_COLOR", "MARKER_COLOR", "MARKER_ON_IMAGE", "MARK_GLOW",
           "OK_COLOR", "PITCH_COLOR", "PLAYHEAD_COLOR", "PRESSED_COLOR", "PRIMARY_COLOR",
           "PRIMARY_HOVER", "PRIMARY_PRESSED", "PRIMARY_SOFT", "PRIMARY_TEXT", "RAISED_COLOR",
           "SELECT_COLOR", "SELECT_FILL", "SELECT_FILL_ON_IMAGE", "SELECT_ON_IMAGE",
           "SERIES_COLORS", "SHADOW", "SPECTRUM_MAP", "SURFACE_COLOR", "TEXT_COLOR",
           "TEXT_SETS", "V_LOOK_COLOR", "V_LOOK_EDGE", "V_LOOK_INK", "V_NOTE_COLOR",
           "V_PASS_COLOR", "V_UNSEEN_COLOR", "V_UNSURE_COLOR", "V_UNUSABLE_COLOR",
           "WARN_COLOR", "WAVE_COLOR", "WAVE_MID", "in_look", "mix"]

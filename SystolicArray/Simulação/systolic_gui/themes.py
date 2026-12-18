"""Temas de cor e utilidades visuais (mistura de cores, escolha de fontes)."""
import tkinter.font as tkfont


def _rgb(c):
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def mix(a, b, t):
    """Mistura a cor a (t=0) com a cor b (t=1)."""
    t = max(0.0, min(1.0, t))
    (ar, ag, ab), (br, bg, bb) = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % (round(ar + (br - ar) * t), round(ag + (bg - ag) * t), round(ab + (bb - ab) * t))


def luminance(c):
    r, g, b = _rgb(c)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


# sys = array sistólico / dados X · psum = somas parciais · cpu = CPU · accent = botões/W
THEMES = {
    "Neon": dict(
        bg="#070b1a", panel="#0d1430", panel2="#151e45", line="#27336b", text="#e8edff", muted="#8390c0",
        sys="#22d3ee", psum="#f472b6", cpu="#fbbf24", ok="#34d399", bad="#fb7185", accent="#8b5cf6",
        entry="#0a1029", pe="#111a3d", ink="#070b1a", ink_light="#ffffff", btn_fg="#ffffff"),
    "Synthwave": dict(
        bg="#150a26", panel="#1f1038", panel2="#2b1650", line="#4a2a85", text="#fdeaff", muted="#b394d6",
        sys="#00f5d4", psum="#ff4fa3", cpu="#ffd23f", ok="#7cff6b", bad="#ff5d73", accent="#c026d3",
        entry="#190c2e", pe="#2a1450", ink="#150a26", ink_light="#ffffff", btn_fg="#ffffff"),
    "Aurora": dict(
        bg="#041a1c", panel="#082a2d", panel2="#0d3a3e", line="#176066", text="#e6fffb", muted="#80b8b3",
        sys="#2dd4bf", psum="#a3e635", cpu="#fb923c", ok="#4ade80", bad="#f87171", accent="#0ea5e9",
        entry="#061f22", pe="#0b3236", ink="#041a1c", ink_light="#ffffff", btn_fg="#ffffff"),
    "Solar (claro)": dict(
        bg="#eef1f7", panel="#ffffff", panel2="#e8edf7", line="#c3cde3", text="#1b2340", muted="#667298",
        sys="#0891b2", psum="#db2777", cpu="#d97706", ok="#059669", bad="#e11d48", accent="#4f46e5",
        entry="#ffffff", pe="#f4f7fd", ink="#0b1020", ink_light="#ffffff", btn_fg="#ffffff"),
}


def pick_fonts(root):
    """Escolhe a primeira família instalada de cada lista (sans, mono)."""
    have = set(tkfont.families(root))
    sans = ["Inter", "Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu", "Noto Sans", "DejaVu Sans", "Arial"]
    mono = ["JetBrains Mono", "Cascadia Mono", "Consolas", "SF Mono", "Menlo", "Ubuntu Mono", "DejaVu Sans Mono",
            "Courier New"]
    pick = lambda cands, fb: next((f for f in cands if f in have), fb)
    return pick(sans, "TkDefaultFont"), pick(mono, "TkFixedFont")

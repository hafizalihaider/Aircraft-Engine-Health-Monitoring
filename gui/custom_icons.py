
"""Embedded futuristic solid SVG icon set for the aircraft engine GUI."""

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer


_PATHS = {
    "volume": """
        <path d="M5 19v12h9l12 10V9L14 19z"/>
        <path d="M32 17a12 12 0 0 1 0 16l-3-3a8 8 0 0 0 0-10z"/>
        <path d="M36 11a21 21 0 0 1 0 28l-3-3a17 17 0 0 0 0-22z"/>
    """,

    "volume-muted": """
        <path d="M5 19v12h9l12 10V9L14 19z"/>
        <path d="m32 19 3-3 5 5 5-5 3 3-5 5 5 5-3 3-5-5-5 5-3-3 5-5z"/>
    """,
    # =========================================================
    # GENERAL DASHBOARD ICONS
    # =========================================================

    "analyze": """
        <path d="M25 3a22 22 0 1 0 0 44 22 22 0 0 0 0-44zm0 4a18 18 0 1 1 0 36 18 18 0 0 1 0-36z"/>
        <path d="M9 27h7l4-9a2 2 0 0 1 3.8.3l3.2 13 3.2-8.1A2 2 0 0 1 32 22h9v4h-7.7l-4.4 11a2 2 0 0 1-3.8-.3l-3.2-13-2.3 5.2A2 2 0 0 1 17.8 30H9z"/>
    """,

    "reset": """
        <path d="M25 5a20 20 0 0 1 17.6 10.5l-4.1 2.2A15.3 15.3 0 0 0 11 14H18v4.5H5V5.5h4.5v5.2A20 20 0 0 1 25 5z"/>
        <path d="M25 45A20 20 0 0 1 7.4 34.5l4.1-2.2A15.3 15.3 0 0 0 39 36h-7v-4.5h13v13h-4.5v-5.2A20 20 0 0 1 25 45z"/>
    """,

    "history": """
        <path d="M13 4h17l9 9v31a3 3 0 0 1-3 3H13a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4zm15 4v8h8z"/>
        <path d="M16 23h18v3H16zm0 7h18v3H16zm0 7h13v3H16z" fill="#071D31"/>
    """,

    "temperature": """
        <path d="M19 27V12a8 8 0 0 1 16 0v15a13 13 0 1 1-16 0zm8-19a4 4 0 0 0-4 4v17.2l-1 .8a9 9 0 1 0 10 0l-1-.8V12a4 4 0 0 0-4-4z"/>
        <path d="M25 16h6v18h-6z"/>
        <circle cx="28" cy="37" r="5"/>
    """,

    "pressure": """
        <path d="M25 4a21 21 0 1 0 21 21A21 21 0 0 0 25 4zm0 4a17 17 0 1 1-17 17A17 17 0 0 1 25 8z"/>
        <path d="M11 29a14 14 0 0 1 28 0h-4a10 10 0 0 0-20 0z"/>
        <path d="M24 25 34 13l3 3-9 13a4 4 0 0 1-4-4z"/>
        <circle cx="25" cy="27" r="4"/>
    """,

    "speed": """
        <path d="M25 4a21 21 0 1 0 21 21A21 21 0 0 0 25 4zm0 4a17 17 0 1 1-17 17A17 17 0 0 1 25 8z"/>
        <path d="M10 28a15 15 0 0 1 30 0h-5a10 10 0 0 0-20 0z"/>
        <path d="m24 26 10-13 4 3-9 14a4 4 0 0 1-5-4z"/>
        <circle cx="25" cy="27" r="4"/>
    """,

    "conditions": """
        <path d="m25 3 6 5 8-1 2 8 6 6-4 7 1 8-8 2-5 7-8-3-8 2-3-8-7-4 3-8-2-8 8-3zm0 5-4 3-6-1-1 6-5 4 3 6-1 6 6 2 3 6 6-2 6 2 4-5 6-2-1-6 3-6-5-4-1-6-6 1z"/>
        <path d="M25 16a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm0 4a5 5 0 1 1 0 10 5 5 0 0 1 0-10z"/>
    """,

    "intelligence": """
        <path d="m25 3 6.5 12.5L45 18l-9.5 10 2 14L25 36l-12.5 6 2-14L5 18l13.5-2.5z"/>
        <path d="M12 26h7l4-7 5 14 4-7h6v4h-8.5l-1.5-4.2-3.2 8.7a2 2 0 0 1-3.8-.1L18 30h-6z" fill="#071D31"/>
    """,

    # =========================================================
    # PREDICTION HISTORY EXPORT ICONS
    # =========================================================

    "csv": """
        <path d="M13 4h17l9 9v29a4 4 0 0 1-4 4H13a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4zm15 4v8h8z"/>
        <path d="M15 23h20v3H15zm0 7h20v3H15zm0 7h20v3H15z" fill="#071D31"/>
        <path d="M19 21v21m8-21v21" stroke="#071D31" stroke-width="2.5" fill="none"/>
    """,

    "pdf": """
        <path d="M13 4h17l9 9v29a4 4 0 0 1-4 4H13a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4zm15 4v8h8z"/>
        <path d="M15 25h20v3H15zm0 6h20v3H15zm0 6h14v3H15z" fill="#071D31"/>
        <path d="M17 19c4-5 6 5 10 0s6 5 9 0" stroke="#071D31" stroke-width="2.5" fill="none"/>
    """,

    "excel": """
        <path d="M13 4h17l9 9v29a4 4 0 0 1-4 4H13a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4zm15 4v8h8z"/>
        <path d="M15 25h20v3H15zm0 6h20v3H15zm0 6h20v3H15z" fill="#071D31"/>
        <path d="M17 17h17v7H17z" fill="#071D31"/>
        <path d="m19 18 8 8m0-8-8 8" stroke="#071D31" stroke-width="2.5" fill="none"/>
    """,

    "json": """
        <path d="M19 7h-3a6 6 0 0 0-6 6v4a5 5 0 0 1-5 5v4a5 5 0 0 1 5 5v4a6 6 0 0 0 6 6h3v-4h-3a2 2 0 0 1-2-2v-5a8 8 0 0 0-3-6 8 8 0 0 0 3-6v-5a2 2 0 0 1 2-2h3z"/>
        <path d="M31 7h3a6 6 0 0 1 6 6v4a5 5 0 0 0 5 5v4a5 5 0 0 0-5 5v4a6 6 0 0 1-6 6h-3v-4h3a2 2 0 0 0 2-2v-5a8 8 0 0 1 3-6 8 8 0 0 1-3-6v-5a2 2 0 0 0-2-2h-3z"/>
        <circle cx="25" cy="17" r="2.5" fill="#071D31"/>
        <circle cx="25" cy="25" r="2.5" fill="#071D31"/>
        <circle cx="25" cy="33" r="2.5" fill="#071D31"/>
    """,

    # =========================================================
    # GENERAL ACTION ICONS
    # =========================================================

    "refresh": """
        <path d="M25 5a20 20 0 0 1 17.6 10.5l-4.1 2.2A15.3 15.3 0 0 0 11 14H18v4.5H5V5.5h4.5v5.2A20 20 0 0 1 25 5z"/>
        <path d="M25 45A20 20 0 0 1 7.4 34.5l4.1-2.2A15.3 15.3 0 0 0 39 36h-7v-4.5h13v13h-4.5v-5.2A20 20 0 0 1 25 45z"/>
    """,

    "back": """
        <path d="M22 8 5 25l17 17v-10c13-1 19 4 23 12-1-17-8-25-23-26z"/>
        <path d="M24 22h3v8h-3z" fill="#071D31"/>
    """,

    # =========================================================
    # DATE AND TIME FILTER ICONS
    # =========================================================

    "calendar": """
        <path d="M13 6h4v5h-4zM33 6h4v5h-4z"/>
        <path d="M10 10h30a3 3 0 0 1 3 3v27a4 4 0 0 1-4 4H11a4 4 0 0 1-4-4V13a3 3 0 0 1 3-3zm1 8v21h27V18z"/>
        <path d="M15 23h5v5h-5zm8 0h5v5h-5zm8 0h5v5h-5zM15 31h5v5h-5zm8 0h5v5h-5z"/>
    """,

    "filter": """
        <path d="M5 8a2 2 0 0 1 2-2h36a2 2 0 0 1 1.5 3.3L30 26v14a2 2 0 0 1-2.9 1.8l-7-3.5a2 2 0 0 1-1.1-1.8V26L5.5 9.3A2 2 0 0 1 5 8zm7 2 11 13v11l3 1.5V23l11-13z"/>
    """,

    "rotate-ccw": """
        <path d="M9 12V5L3 11l6 6v-4a16 16 0 1 1-3 10H2a21 21 0 1 0 7-16z"/>
        <path d="M22 15h4v11l8 5-2 3-10-6z"/>
    """,
}


def svg_icon(name, color="#55D9FF", size=28):
    """Render a crisp, self-contained solid SVG icon as a Qt QIcon."""

    paths = _PATHS.get(name)

    if paths is None:
        raise ValueError(f"Unknown custom icon: {name}")

    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg"
         width="64"
         height="64"
         viewBox="0 0 50 50">

        <defs>
            <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stop-color="{color}"/>
                <stop offset="1" stop-color="#B8F3FF"/>
            </linearGradient>
        </defs>

        <g fill="url(#g)" stroke="none">
            {paths}
        </g>
    </svg>
    """

    renderer = QSvgRenderer(
        QByteArray(svg.encode("utf-8"))
    )

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()

    return QIcon(pixmap)


def icon_pixmap(name, color="#55D9FF", size=34):
    """Return a rendered icon as a QPixmap."""

    return svg_icon(name, color, size).pixmap(size, size)

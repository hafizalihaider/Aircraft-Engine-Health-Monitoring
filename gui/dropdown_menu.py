
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QAbstractItemView, QFrame, QWidget


VISIBLE_SENSOR_COUNT = 8
SENSOR_ROW_HEIGHT = 24
POPUP_BACKGROUND = QColor(7, 25, 44)


def apply_dropdown_popup_style(combo):
    """Style a compact dropdown with an opaque dark background."""
    view = combo.view()
    popup = view.window()

    popup_layout = popup.layout()
    if popup_layout is not None:
        popup_layout.setContentsMargins(0, 0, 0, 0)
        popup_layout.setSpacing(0)

    popup.setWindowFlags(
        popup.windowFlags() | Qt.WindowType.FramelessWindowHint
    )

    # Ensure the popup paints its background instead of remaining transparent.
    popup.setAttribute(
        Qt.WidgetAttribute.WA_TranslucentBackground, False
    )
    popup.setAttribute(
        Qt.WidgetAttribute.WA_StyledBackground, True
    )
    popup.setAutoFillBackground(True)
    popup.setWindowOpacity(1.0)

    popup_palette = popup.palette()
    popup_palette.setColor(QPalette.ColorRole.Window, POPUP_BACKGROUND)
    popup.setPalette(popup_palette)

    # Constrain the entire popup to eight visible rows.
    popup.setMaximumHeight(
        VISIBLE_SENSOR_COUNT * SENSOR_ROW_HEIGHT + 2
    )

    popup.setStyleSheet("""
        QFrame {
            background-color: rgb(7, 25, 44);
            border: 1px solid rgba(130, 200, 240, 160);
            border-radius: 9px;
        }
    """)

    view.setFrameShape(QFrame.Shape.NoFrame)
    view.setViewportMargins(0, 0, 0, 0)
    view.setContentsMargins(0, 0, 0, 0)
    view.setSpacing(0)

    # Give both the view and viewport an opaque background.
    view.setAutoFillBackground(True)
    view.viewport().setAutoFillBackground(True)

    view_palette = view.palette()
    view_palette.setColor(QPalette.ColorRole.Base, POPUP_BACKGROUND)
    view_palette.setColor(QPalette.ColorRole.Window, POPUP_BACKGROUND)
    view.setPalette(view_palette)
    view.viewport().setPalette(view_palette)

    view.setStyleSheet("""
        QListView {
            color: white;
            background-color: rgb(7, 25, 44);
            border: none;
            outline: none;
            padding: 0px;
            margin: 0px;
        }

        QListView::item {
            color: white;
            background: transparent;
            min-height: 20px;
            padding: 1px 8px;
            margin: 0px;
            border-radius: 4px;
        }

        QListView::item:hover {
            background: rgba(55, 135, 180, 180);
        }

        QListView::item:selected {
            background: rgba(35, 115, 165, 220);
            color: white;
        }

        QScrollBar:vertical {
            background: rgb(7, 25, 44);
            width: 5px;
            margin: 0px;
            border: none;
            border-radius: 2px;
        }

        QScrollBar::handle:vertical {
            background: rgba(65, 155, 200, 190);
            min-height: 28px;
            border: none;
            border-radius: 2px;
        }

        QScrollBar::handle:vertical:hover {
            background: rgba(95, 195, 235, 230);
        }

        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical,
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {
            width: 0px;
            height: 0px;
            background: transparent;
            border: none;
            image: none;
        }
    """)

    view.setVerticalScrollMode(
        QAbstractItemView.ScrollMode.ScrollPerPixel
    )
    view.setVerticalScrollBarPolicy(
        Qt.ScrollBarPolicy.ScrollBarAsNeeded
    )
    view.setHorizontalScrollBarPolicy(
        Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )

    view.verticalScrollBar().setSingleStep(4)
    view.setUniformItemSizes(True)

    combo.setMaxVisibleItems(VISIBLE_SENSOR_COUNT)


def inspect_dropdown_popup(combo):
    popup = combo.view().window()

    print("\n========== DROPDOWN POPUP AUDIT ==========")

    def inspect(widget, depth=0):
        indent = " " * depth

        print(
            f"{indent}{type(widget).__name__} | "
            f"name={widget.objectName()} | "
            f"geometry={widget.geometry()} | "
            f"margins={widget.contentsMargins()}"
        )

        layout = widget.layout()
        if layout:
            print(
                f"{indent}  Layout margins={layout.contentsMargins()} "
                f"spacing={layout.spacing()}"
            )

        for child in widget.findChildren(
            QWidget,
            options=Qt.FindChildOption.FindDirectChildrenOnly
        ):
            inspect(child, depth + 2)

    inspect(popup)

    view = combo.view()

    print("\nPopup height:", popup.height())
    print("Viewport height:", view.viewport().height())
    print("Item count:", view.model().rowCount())
    print(
        "Scrollbar maximum:",
        view.verticalScrollBar().maximum()
    )
    print("Popup translucent:", popup.testAttribute(
        Qt.WidgetAttribute.WA_TranslucentBackground
    ))
    print("==========================================\n")

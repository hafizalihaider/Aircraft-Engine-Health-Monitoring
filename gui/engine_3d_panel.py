
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QHBoxLayout

from gui.custom_icons import svg_icon
from gui.workspace_panels import GlassPanel


def make_panel_heading(title, subtitle):
    """Create the standard dashboard panel heading."""

    heading_layout = QVBoxLayout()
    heading_layout.setContentsMargins(0, 0, 0, 0)
    heading_layout.setSpacing(2)

    title_row = QHBoxLayout()
    title_row.setContentsMargins(0, 0, 0, 0)
    title_row.setSpacing(8)

    icon_label = QLabel()
    icon_label.setFixedSize(27, 27)
    icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon_label.setStyleSheet(
        "background:transparent;"
        "border:0;"
        "padding:0;"
    )
    icon_label.setPixmap(
        svg_icon("intelligence", "#69D9FF", 25).pixmap(25, 25)
    )

    text_column = QVBoxLayout()
    text_column.setContentsMargins(0, 0, 0, 0)
    text_column.setSpacing(2)

    title_label = QLabel(title.upper())
    title_label.setStyleSheet(
        "color:#F1F7FC;"
        "font-size:14px;"
        "font-weight:800;"
        "letter-spacing:.65px;"
        "background:transparent;"
        "border:0;"
    )

    subtitle_label = QLabel(subtitle.upper())
    subtitle_label.setStyleSheet(
        "color:#91AFC2;"
        "font-size:8px;"
        "font-weight:700;"
        "letter-spacing:1px;"
        "background:transparent;"
        "border:0;"
    )

    text_column.addWidget(title_label)
    text_column.addWidget(subtitle_label)

    title_row.addWidget(icon_label)
    title_row.addLayout(text_column)
    title_row.addStretch(1)

    heading_layout.addLayout(title_row)

    return heading_layout


class Engine3DPanel(GlassPanel):
    """Interactive VTK view of the supplied turbofan GLB model."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._vtk_ready = False
        self._initialization_started = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        # Standard dashboard heading
        layout.addLayout(
            make_panel_heading(
                "3D TURBOFAN MODEL",
                "INTERACTIVE ENGINE VISUALIZATION"
            )
        )

        self.model_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "models"
            / "turbofan.glb"
        )

        try:
            import vtkmodules.vtkRenderingOpenGL2

            from vtkmodules.qt.QVTKRenderWindowInteractor import (
                QVTKRenderWindowInteractor
            )

            self.vtk_widget = QVTKRenderWindowInteractor(self)
            layout.addWidget(self.vtk_widget, 1)

        except Exception as error:
            self._show_fallback(error)

    def showEvent(self, event):
        super().showEvent(event)

        if (
            not self._initialization_started
            and hasattr(self, "vtk_widget")
        ):
            self._initialization_started = True
            QTimer.singleShot(0, self._initialize_vtk)

    def _initialize_vtk(self):
        print(
            "[VTK] Starting deferred initialization.",
            flush=True
        )

        try:
            from vtkmodules.vtkIOImport import vtkGLTFImporter

            if not self.model_path.is_file():
                raise FileNotFoundError(
                    f"3D model not found: {self.model_path}"
                )

            render_window = self.vtk_widget.GetRenderWindow()

            print(
                "[VTK] Initializing render window.",
                flush=True
            )
            self.vtk_widget.Initialize()

            print("[VTK] Loading GLB model.", flush=True)

            self.importer = vtkGLTFImporter()
            self.importer.SetFileName(str(self.model_path))
            self.importer.SetRenderWindow(render_window)
            self.importer.Update()

            self.renderer = self.importer.GetRenderer()

            if self.renderer is None:
                raise RuntimeError(
                    "VTK did not create a renderer for the GLB model."
                )

            self.renderer.SetBackground(
                0.025,
                0.065,
                0.11
            )

            self.renderer.ResetCamera()
            self.renderer.GetActiveCamera().Zoom(1.18)
            self.renderer.ResetCameraClippingRange()

            print("[VTK] Rendering model.", flush=True)
            render_window.Render()

            self._vtk_ready = True

            print(
                "[VTK] Initialization completed.",
                flush=True
            )

        except Exception as error:
            print(
                f"[VTK] Initialization failed: {error}",
                flush=True
            )
            self._show_fallback(error)

    def _show_fallback(self, error):
        if hasattr(self, "fallback"):
            self.fallback.setText(
                f"3D model could not be loaded\n{error}"
            )
            return

        self.fallback = QLabel(
            f"3D model could not be loaded\n{error}"
        )

        self.fallback.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.fallback.setWordWrap(True)
        self.fallback.setStyleSheet(
            "color:rgba(230,240,250,190);"
            "font-size:10px;"
            "background:transparent;"
            "padding:12px;"
            "border:0;"
        )

        self.layout().addWidget(self.fallback, 1)

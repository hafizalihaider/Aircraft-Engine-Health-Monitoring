
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout

from gui.workspace_panels import GlassPanel


class Engine3DPanel(GlassPanel):
    """Interactive VTK view of the supplied turbofan GLB model."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._vtk_ready = False
        self._initialization_started = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        heading = QLabel("3D TURBOFAN MODEL")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setStyleSheet(
            "color: white; font-size: 14px; font-weight: 800; "
            "letter-spacing: 0.8px; background: transparent;"
        )
        layout.addWidget(heading)

        self.model_path = (
            Path(__file__).resolve().parent.parent
            / "assets" / "models" / "turbofan.glb"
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

        if not self._initialization_started and hasattr(self, "vtk_widget"):
            self._initialization_started = True
            QTimer.singleShot(0, self._initialize_vtk)

    def _initialize_vtk(self):
        print("[VTK] Starting deferred initialization.", flush=True)

        try:
            from vtkmodules.vtkIOImport import vtkGLTFImporter

            if not self.model_path.is_file():
                raise FileNotFoundError(
                    f"3D model not found: {self.model_path}"
                )

            render_window = self.vtk_widget.GetRenderWindow()

            print("[VTK] Initializing render window.", flush=True)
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

            self.renderer.SetBackground(0.025, 0.065, 0.11)
            self.renderer.ResetCamera()
            self.renderer.GetActiveCamera().Zoom(1.18)
            self.renderer.ResetCameraClippingRange()

            print("[VTK] Rendering model.", flush=True)
            render_window.Render()

            self._vtk_ready = True
            print("[VTK] Initialization completed.", flush=True)

        except Exception as error:
            print(f"[VTK] Initialization failed: {error}", flush=True)
            self._show_fallback(error)

    def _show_fallback(self, error):
        self.fallback = QLabel(
            f"3D model could not be loaded\n{error}"
        )
        self.fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fallback.setWordWrap(True)
        self.fallback.setStyleSheet(
            "color: rgba(230,240,250,190); font-size: 10px; "
            "background: transparent; padding: 12px;"
        )

        self.layout().addWidget(self.fallback, 1)

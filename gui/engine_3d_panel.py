import math
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from gui.custom_icons import svg_icon
from gui.glass_effect import GlassPanel


def make_panel_heading(title, subtitle):
    """Create the existing standard dashboard panel heading."""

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
    """
    Analysis-driven VTK turbofan viewer.

    The GLB is loaded only after a successful prediction is supplied.
    Mouse interaction is provided by VTK's trackball-camera style:
    left drag rotates, middle drag pans, and right drag / wheel zooms.
    """

    error_occurred = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._analysis_active = False
        self._initialization_started = False
        self._vtk_ready = False
        self._error_reported = False
        self._initialization_error = None

        self.importer = None
        self.renderer = None
        self.vtk_widget = None
        self.fallback = None

        self._actors = []
        self._actor_origins = []
        self._actor_explosion_vectors = []
        self._model_diagonal = 1.0
        self._initial_camera = None
        self._analysis_result = None
        self._engine_context_text = "ENGINE"

        self.model_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "models"
            / "turbofan.glb"
        )

        self._build_interface()

    def _build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(5)

        # Preserve the existing heading and its exact visual treatment.
        layout.addLayout(
            make_panel_heading(
                "3D TURBOFAN MODEL",
                "INTERACTIVE ENGINE VISUALIZATION",
            )
        )

        self.viewport_frame = QFrame(self)
        self.viewport_frame.setObjectName("engine3DViewport")
        self.viewport_frame.setStyleSheet(
            "QFrame#engine3DViewport{"
            "background:rgba(3,17,30,105);"
            "border:1px solid rgba(105,170,205,48);"
            "border-radius:10px;"
            "}"
        )

        self.viewport_layout = QVBoxLayout(self.viewport_frame)
        self.viewport_layout.setContentsMargins(5, 5, 5, 5)
        self.viewport_layout.setSpacing(0)

        self.placeholder = QLabel(
            "ENGINE DIGITAL TWIN\n\n"
            "Run an engine analysis to load the 3D model."
        )
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setWordWrap(True)
        self.placeholder.setStyleSheet(
            "color:#A9C2D3;"
            "font-size:11px;"
            "font-weight:700;"
            "background:transparent;"
            "border:0;"
            "padding:18px;"
        )
        self.viewport_layout.addWidget(self.placeholder, 1)

        layout.addWidget(self.viewport_frame, 1)

        self.toolbar = self._build_toolbar()
        self.toolbar.hide()
        layout.addWidget(self.toolbar)

        footer = QHBoxLayout()
        footer.setContentsMargins(2, 1, 2, 0)
        footer.setSpacing(8)

        self.model_status_label = QLabel("WAITING FOR ANALYSIS")
        self.model_status_label.setStyleSheet(
            "color:#8FAFC3;"
            "font-size:8px;"
            "font-weight:800;"
            "letter-spacing:.6px;"
            "background:transparent;"
            "border:0;"
        )

        self.rul_label = QLabel("PREDICTED RUL: —")
        self.rul_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.rul_label.setStyleSheet(
            "color:#75D9F2;"
            "font-size:9px;"
            "font-weight:900;"
            "background:transparent;"
            "border:0;"
        )

        footer.addWidget(self.model_status_label, 1)
        footer.addWidget(self.rul_label)
        layout.addLayout(footer)

    def _build_toolbar(self):
        toolbar = QFrame(self)
        toolbar.setObjectName("engine3DToolbar")
        toolbar.setStyleSheet(
            "QFrame#engine3DToolbar{"
            "background:rgba(7,27,43,125);"
            "border:1px solid rgba(120,180,210,48);"
            "border-radius:8px;"
            "}"
        )

        row = QHBoxLayout(toolbar)
        row.setContentsMargins(8, 5, 8, 5)
        row.setSpacing(7)

        self.reset_button = QPushButton("RESET VIEW")
        self.reset_button.setToolTip(
            "Restore the original camera orientation, zoom and assembled model."
        )
        self.reset_button.clicked.connect(self.reset_view)

        self.explode_button = QPushButton("EXPLODED VIEW")
        self.explode_button.setCheckable(True)
        self.explode_button.setToolTip(
            "Separate the engine's individual GLB components."
        )
        self.explode_button.toggled.connect(self._toggle_exploded_view)

        for button in (self.reset_button, self.explode_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(25)
            button.setStyleSheet(
                "QPushButton{"
                "color:#CBE7F4;"
                "background:rgba(28,77,101,100);"
                "border:1px solid rgba(105,190,220,85);"
                "border-radius:5px;"
                "padding:2px 9px;"
                "font-size:8px;"
                "font-weight:900;"
                "}"
                "QPushButton:hover{"
                "background:rgba(35,112,140,155);"
                "}"
                "QPushButton:checked{"
                "color:#F2FCFF;"
                "background:rgba(25,119,145,190);"
                "border-color:rgba(104,220,239,180);"
                "}"
            )

        explosion_label = QLabel("SEPARATION")
        explosion_label.setStyleSheet(
            "color:#91AFC2;"
            "font-size:8px;"
            "font-weight:800;"
            "background:transparent;"
            "border:0;"
        )

        self.explosion_slider = QSlider(Qt.Orientation.Horizontal)
        self.explosion_slider.setRange(0, 100)
        self.explosion_slider.setValue(0)
        self.explosion_slider.setFixedWidth(105)
        self.explosion_slider.setToolTip(
            "Adjust the distance between engine components."
        )
        self.explosion_slider.valueChanged.connect(
            self._apply_explosion
        )
        self.explosion_slider.setStyleSheet(
            "QSlider::groove:horizontal{"
            "height:4px;"
            "background:rgba(125,165,190,65);"
            "border-radius:2px;"
            "}"
            "QSlider::sub-page:horizontal{"
            "background:#45BBD8;"
            "border-radius:2px;"
            "}"
            "QSlider::handle:horizontal{"
            "width:11px;"
            "margin:-4px 0;"
            "border-radius:5px;"
            "background:#DDF8FF;"
            "border:1px solid #55CBE8;"
            "}"
        )

        self.explosion_value_label = QLabel("0%")
        self.explosion_value_label.setMinimumWidth(27)
        self.explosion_value_label.setStyleSheet(
            "color:#B8D5E4;"
            "font-size:8px;"
            "font-weight:800;"
            "background:transparent;"
            "border:0;"
        )

        row.addWidget(self.reset_button)
        row.addSpacing(3)
        row.addWidget(self.explode_button)
        row.addStretch(1)
        row.addWidget(explosion_label)
        row.addWidget(self.explosion_slider)
        row.addWidget(self.explosion_value_label)

        return toolbar

    def set_analysis_result(self, result):
        """Reveal and initialize the engine after a successful prediction."""
        self._analysis_result = dict(result or {})
        self._analysis_active = True

        predicted_rul = self._finite_number(
            self._analysis_result.get("predicted_rul")
        )

        if predicted_rul is None:
            self.rul_label.setText("PREDICTED RUL: UNAVAILABLE")
        else:
            self.rul_label.setText(
                f"PREDICTED RUL: {predicted_rul:.2f} CYCLES"
            )

        subset = self._analysis_result.get("subset", "—")
        unit_id = self._analysis_result.get("unit_id", "—")
        cycle = self._analysis_result.get("cycle", "—")

        self._engine_context_text = (
            f"{subset}  ·  ENGINE {unit_id}  ·  CYCLE {cycle}"
        )
        self.model_status_label.setText(self._engine_context_text)

        if self._vtk_ready:
            self._show_loaded_model()
            return

        if self._initialization_error is not None:
            self._show_failure_message()
            return

        self.placeholder.setText(
            "LOADING ENGINE DIGITAL TWIN\n\n"
            "Importing the turbofan assembly..."
        )

        if not self._initialization_started:
            self._initialization_started = True
            QTimer.singleShot(0, self._initialize_vtk)

    def clear_analysis(self):
        """Hide the model and return the panel to its pre-analysis state."""
        self._analysis_active = False
        self._analysis_result = None

        if self.vtk_widget is not None:
            self.vtk_widget.hide()

        self.toolbar.hide()
        self.placeholder.setText(
            "ENGINE DIGITAL TWIN\n\n"
            "Run an engine analysis to load the 3D model."
        )
        self.placeholder.show()

        self.model_status_label.setText("WAITING FOR ANALYSIS")
        self.rul_label.setText("PREDICTED RUL: —")

        if self._vtk_ready:
            self._set_explosion_value(0)
            self.explode_button.setChecked(False)
            self._restore_camera()

    def _initialize_vtk(self):
        """Load the GLB only after a valid analysis result is available."""
        if not self._analysis_active:
            self._initialization_started = False
            return

        try:
            import vtkmodules.vtkRenderingOpenGL2
            from vtkmodules.qt.QVTKRenderWindowInteractor import (
                QVTKRenderWindowInteractor,
            )
            from vtkmodules.vtkIOImport import vtkGLTFImporter
            from vtkmodules.vtkInteractionStyle import (
                vtkInteractorStyleTrackballCamera,
            )

            if not self.model_path.is_file():
                raise FileNotFoundError(
                    f"3D model not found: {self.model_path}"
                )

            self.vtk_widget = QVTKRenderWindowInteractor(
                self.viewport_frame
            )
            self.viewport_layout.addWidget(self.vtk_widget, 1)

            render_window = self.vtk_widget.GetRenderWindow()
            if render_window is None:
                raise RuntimeError(
                    "VTK did not provide a render window."
                )

            self.vtk_widget.Initialize()

            interactor = render_window.GetInteractor()
            interactor.SetInteractorStyle(
                vtkInteractorStyleTrackballCamera()
            )

            self.importer = vtkGLTFImporter()
            self.importer.SetFileName(str(self.model_path))
            self.importer.SetRenderWindow(render_window)
            self.importer.Update()

            self.renderer = self.importer.GetRenderer()
            if self.renderer is None:
                raise RuntimeError(
                    "The GLB importer did not create a renderer."
                )

            self.renderer.SetBackground(0.018, 0.045, 0.075)
            self.renderer.ResetCamera()
            self.renderer.GetActiveCamera().Zoom(1.12)
            self.renderer.ResetCameraClippingRange()

            self._capture_engine_actors()
            if not self._actors:
                raise RuntimeError(
                    "The GLB loaded but contains no renderable engine actors."
                )

            self._save_initial_camera()
            render_window.Render()

            self._vtk_ready = True
            self._show_loaded_model()

        except Exception as error:
            self._report_failure(
                "3D Visualization Unavailable",
                error,
            )

    def _capture_engine_actors(self):
        """Capture independently imported GLB mesh actors for exploded view."""

        collection = self.renderer.GetActors()

        self._actors = []
        bounds_list = []

        # Use VTK's collection traversal API.
        collection.InitTraversal()

        while True:
            actor = collection.GetNextActor()

            if actor is None:
                break

            bounds = actor.GetBounds()

            if not bounds or len(bounds) != 6:
                continue

            if not all(math.isfinite(float(value)) for value in bounds):
                continue

            self._actors.append(actor)
            bounds_list.append(tuple(float(v) for v in bounds))

        if not self._actors:
            return

        overall = [
            min(bounds[0] for bounds in bounds_list),
            max(bounds[1] for bounds in bounds_list),
            min(bounds[2] for bounds in bounds_list),
            max(bounds[3] for bounds in bounds_list),
            min(bounds[4] for bounds in bounds_list),
            max(bounds[5] for bounds in bounds_list),
        ]

        assembly_center = (
            (overall[0] + overall[1]) / 2.0,
            (overall[2] + overall[3]) / 2.0,
            (overall[4] + overall[5]) / 2.0,
        )

        diagonal = math.sqrt(
            (overall[1] - overall[0]) ** 2
            + (overall[3] - overall[2]) ** 2
            + (overall[5] - overall[4]) ** 2
        )

        self._model_diagonal = max(diagonal, 1e-6)

        self._actor_origins = []
        self._actor_explosion_vectors = []

        for index, (actor, bounds) in enumerate(
            zip(self._actors, bounds_list)
        ):
            origin = tuple(float(v) for v in actor.GetPosition())
            self._actor_origins.append(origin)

            center = (
                (bounds[0] + bounds[1]) / 2.0,
                (bounds[2] + bounds[3]) / 2.0,
                (bounds[4] + bounds[5]) / 2.0,
            )

            vector = [
                center[axis] - assembly_center[axis]
                for axis in range(3)
            ]

            length = math.sqrt(sum(value * value for value in vector))

            if length < self._model_diagonal * 0.015:
                vector = [
                    1.0 if index % 2 == 0 else -1.0,
                    0.35 if index % 3 == 0 else -0.35,
                    0.25 if index % 4 == 0 else -0.25,
                ]

                length = math.sqrt(sum(value * value for value in vector))

            self._actor_explosion_vectors.append(
                tuple(value / length for value in vector)
            )


    def _save_initial_camera(self):
        camera = self.renderer.GetActiveCamera()
        self._initial_camera = {
            "position": tuple(camera.GetPosition()),
            "focal_point": tuple(camera.GetFocalPoint()),
            "view_up": tuple(camera.GetViewUp()),
            "parallel_projection": camera.GetParallelProjection(),
            "parallel_scale": camera.GetParallelScale(),
            "view_angle": camera.GetViewAngle(),
            "clipping_range": tuple(camera.GetClippingRange()),
        }

    def _restore_camera(self):
        if not self._vtk_ready or self._initial_camera is None:
            return

        camera = self.renderer.GetActiveCamera()
        camera.SetPosition(*self._initial_camera["position"])
        camera.SetFocalPoint(*self._initial_camera["focal_point"])
        camera.SetViewUp(*self._initial_camera["view_up"])
        camera.SetParallelProjection(
            self._initial_camera["parallel_projection"]
        )
        camera.SetParallelScale(self._initial_camera["parallel_scale"])
        camera.SetViewAngle(self._initial_camera["view_angle"])
        camera.SetClippingRange(*self._initial_camera["clipping_range"])

        self.renderer.ResetCameraClippingRange()
        self.vtk_widget.GetRenderWindow().Render()

    def reset_view(self):
        """Restore the original assembled model and exact initial camera."""
        if not self._vtk_ready:
            return

        self._set_explosion_value(0)
        self.explode_button.blockSignals(True)
        self.explode_button.setChecked(False)
        self.explode_button.blockSignals(False)
        self._restore_camera()

    def _toggle_exploded_view(self, checked):
        self._set_explosion_value(65 if checked else 0)

    def _set_explosion_value(self, value):
        self.explosion_slider.blockSignals(True)
        self.explosion_slider.setValue(int(value))
        self.explosion_slider.blockSignals(False)
        self._apply_explosion(int(value))

    def _apply_explosion(self, value):
        value = int(value)
        self.explosion_value_label.setText(f"{value}%")

        if not self._vtk_ready or not self._actors:
            return

        amount = value / 100.0
        maximum_offset = self._model_diagonal * 0.24 * amount

        for actor, origin, direction in zip(
            self._actors,
            self._actor_origins,
            self._actor_explosion_vectors,
        ):
            actor.SetPosition(
                origin[0] + direction[0] * maximum_offset,
                origin[1] + direction[1] * maximum_offset,
                origin[2] + direction[2] * maximum_offset,
            )

        self.renderer.ResetCameraClippingRange()
        self.vtk_widget.GetRenderWindow().Render()

        self.explode_button.blockSignals(True)
        self.explode_button.setChecked(value > 0)
        self.explode_button.blockSignals(False)

    def _show_loaded_model(self):
        if not self._analysis_active or not self._vtk_ready:
            return

        self.placeholder.hide()
        self.vtk_widget.show()
        self.toolbar.show()
        self.model_status_label.setText(
            f"{self._engine_context_text}  ·  MODEL READY"
        )
        self.vtk_widget.GetRenderWindow().Render()

    def _report_failure(self, title, error):
        if self._error_reported:
            return

        self._error_reported = True
        message = str(error).strip() or repr(error)
        self._initialization_error = (str(title), message)

        self._show_failure_message()
        self.error_occurred.emit(str(title), message)

    def _show_failure_message(self):
        if self._initialization_error is None:
            return

        title, message = self._initialization_error
        if self.vtk_widget is not None:
            self.vtk_widget.hide()
        self.placeholder.setText(
            f"{title.upper()}\n\n"
            f"{message}\n\n"
            "The prediction remains available; only the 3D view failed."
        )
        self.placeholder.show()
        self.toolbar.hide()
        self.model_status_label.setText("3D MODEL UNAVAILABLE")

    @staticmethod
    def _finite_number(value):
        try:
            number = float(value)
            return number if math.isfinite(number) else None
        except (TypeError, ValueError):
            return None

    @property
    def is_vtk_ready(self):
        return self._vtk_ready

    @property
    def initialization_error(self):
        return self._initialization_error

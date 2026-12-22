
import math
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from gui.custom_icons import svg_icon
from gui.glass_effect import GlassPanel


# ---------------------------------------------------------------------
# PANEL HEADING
# ---------------------------------------------------------------------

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


# ---------------------------------------------------------------------
# ENGINE 3D PANEL
# ---------------------------------------------------------------------

class Engine3DPanel(GlassPanel):
    """
    Analysis-driven turbofan engine visualization.

    Features:
        - Lazy GLB loading after successful analysis
        - Fully exploded default configuration
        - Adjustable component separation
        - RUL-driven procedural spool animation
        - Component-specific colours
        - X-ray casing visualization
        - Interactive VTK camera controls
        - Camera reset

    IMPORTANT:
        Animation speed is a visualization indicator derived from RUL.
        It is NOT a measured or predicted physical engine RPM.
    """

    error_occurred = Signal(str, str)

    # Engine-X GLB component indices.
    #
    # These indices are used only when the importer produces exactly
    # 113 actors in the same order as the GLB mesh/node inventory.

    EXPECTED_ACTOR_COUNT = 113

    FAN_COMPONENTS = set(range(1, 27))

    LP_SPOOL_COMPONENTS = set(range(0, 34))
    HP_SPOOL_COMPONENTS = set(range(34, 45))

    BOOSTER_COMPONENTS = set(range(27, 30))
    HPC_COMPONENTS = set(range(35, 44))

    LPT_COMPONENTS = set(range(30, 34))
    HPT_COMPONENTS = {44}

    COMBUSTOR_COMPONENTS = set(range(63, 88))

    CASING_COMPONENTS = {
        88, 89, 90, 91, 92, 93, 94, 95, 96,
        102, 103, 104, 105, 106,
    }

    BEARING_COMPONENTS = {97, 98, 99, 100, 101}

    ACCESSORY_COMPONENTS = {107, 108, 109, 110, 111, 112}

    # Component palette.
    COLORS = {
        "fan": (0.20, 0.65, 0.88),
        "booster": (0.22, 0.78, 0.76),
        "compressor": (0.20, 0.80, 0.88),
        "turbine": (0.92, 0.35, 0.24),
        "combustor": (0.96, 0.58, 0.20),
        "casing": (0.39, 0.49, 0.60),
        "bearing": (0.68, 0.55, 0.85),
        "accessory": (0.82, 0.72, 0.39),
        "shaft": (0.60, 0.70, 0.78),
        "neutral": (0.65, 0.73, 0.80),
    }

    CRITICAL_COLOR = (1.0, 0.12, 0.12)
    WARNING_COLOR = (1.0, 0.48, 0.12)

    MAX_RUL = 125.0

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

        self._actors = []
        self._actor_bounds = []
        self._actor_origins = []
        self._actor_positions = []
        self._actor_orientations = []
        self._actor_explosion_vectors = []
        self._actor_base_colors = []
        self._actor_base_opacities = []

        self._model_diagonal = 1.0
        self._assembly_center = (0.0, 0.0, 0.0)
        self._shaft_axis_pivot = (0.0, 0.0, 0.0)

        self._initial_camera = None
        self._analysis_result = None

        self._engine_context_text = "ENGINE"
        self._predicted_rul = None
        self._condition_level = "UNKNOWN"

        self._actor_mapping_valid = False

        self._explosion_amount = 100
        self._xray_enabled = False
        self._component_colors_enabled = True

        self._animation_angle = 0.0
        self._animation_speed = 0.0

        self.model_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "models"
            / "turbofan.glb"
        )

        self.animation_timer = QTimer(self)
        self.animation_timer.setInterval(33)
        self.animation_timer.timeout.connect(self._animate_engine)

        self._build_interface()

    # -----------------------------------------------------------------
    # INTERFACE
    # -----------------------------------------------------------------

    def _build_interface(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(5)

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
            "Restore the initial camera and fully exploded configuration."
        )
        self.reset_button.clicked.connect(self.reset_view)

        self.explode_button = QPushButton("EXPLODED")
        self.explode_button.setCheckable(True)
        self.explode_button.setChecked(True)
        self.explode_button.setToolTip(
            "Enable or disable the exploded engine configuration."
        )
        self.explode_button.toggled.connect(
            self._toggle_exploded_view
        )

        self.xray_button = QPushButton("X-RAY")
        self.xray_button.setCheckable(True)
        self.xray_button.setToolTip(
            "Make external engine casings transparent."
        )
        self.xray_button.toggled.connect(self.set_xray_mode)

        self.color_button = QPushButton("COMPONENT COLORS")
        self.color_button.setCheckable(True)
        self.color_button.setChecked(True)
        self.color_button.setToolTip(
            "Toggle component-specific visualization colours."
        )
        self.color_button.toggled.connect(
            self.set_component_colors
        )

        for button in (
            self.reset_button,
            self.explode_button,
            self.xray_button,
            self.color_button,
        ):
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

        self.explosion_slider = QSlider(
            Qt.Orientation.Horizontal
        )

        self.explosion_slider.setRange(0, 100)
        self.explosion_slider.setValue(100)
        self.explosion_slider.setFixedWidth(95)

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

        self.explosion_value_label = QLabel("100%")

        self.explosion_value_label.setMinimumWidth(27)
        self.explosion_value_label.setStyleSheet(
            "color:#B8D5E4;"
            "font-size:8px;"
            "font-weight:800;"
            "background:transparent;"
            "border:0;"
        )

        row.addWidget(self.reset_button)
        row.addWidget(self.explode_button)
        row.addWidget(self.xray_button)
        row.addWidget(self.color_button)

        row.addStretch(1)

        row.addWidget(explosion_label)
        row.addWidget(self.explosion_slider)
        row.addWidget(self.explosion_value_label)

        return toolbar

    # -----------------------------------------------------------------
    # ANALYSIS HANDLING
    # -----------------------------------------------------------------

    def set_analysis_result(self, result):
        """Reveal the engine after a successful prediction."""

        self._analysis_result = dict(result or {})
        self._analysis_active = True

        self._predicted_rul = self._finite_number(
            self._analysis_result.get("predicted_rul")
        )

        if self._predicted_rul is None:
            self.rul_label.setText(
                "PREDICTED RUL: UNAVAILABLE"
            )
        else:
            self.rul_label.setText(
                f"PREDICTED RUL: {self._predicted_rul:.2f} CYCLES"
            )

        subset = self._analysis_result.get("subset", "—")
        unit_id = self._analysis_result.get("unit_id", "—")
        cycle = self._analysis_result.get("cycle", "—")

        self._engine_context_text = (
            f"{subset}  ·  ENGINE {unit_id}  ·  CYCLE {cycle}"
        )

        self._update_condition()

        if self._vtk_ready:
            self._apply_condition_colors()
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
        """Hide the engine when analysis is cleared."""

        self._analysis_active = False
        self._analysis_result = None
        self._predicted_rul = None

        self.animation_timer.stop()

        if self.vtk_widget is not None:
            self.vtk_widget.hide()

        self.toolbar.hide()

        self.placeholder.setText(
            "ENGINE DIGITAL TWIN\n\n"
            "Run an engine analysis to load the 3D model."
        )

        self.placeholder.show()

        self.model_status_label.setText(
            "WAITING FOR ANALYSIS"
        )

        self.rul_label.setText("PREDICTED RUL: —")

        if self._vtk_ready:
            self._animation_angle = 0.0
            self._set_explosion_value(100)
            self._restore_actor_rotations()
            self._restore_camera()

    def _update_condition(self):

        if self._predicted_rul is None:
            self._condition_level = "UNKNOWN"
            return

        rul = max(0.0, self._predicted_rul)

        if rul <= 25:
            self._condition_level = "CRITICAL"
        elif rul <= 62.5:
            self._condition_level = "WARNING"
        else:
            self._condition_level = "HEALTHY"

        normalized_rul = min(
            max(rul / self.MAX_RUL, 0.0),
            1.0,
        )

        # This is a visualization rate, not physical engine RPM.
        self._animation_speed = (
            0.8 + normalized_rul * 7.2
        )

    # -----------------------------------------------------------------
    # VTK INITIALIZATION
    # -----------------------------------------------------------------

    def _initialize_vtk(self):
        """Import the GLB after an analysis result becomes available."""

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

            self.viewport_layout.addWidget(
                self.vtk_widget,
                1,
            )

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

            self.renderer.SetBackground(
                0.018,
                0.045,
                0.075,
            )

            self._capture_engine_actors()

            if not self._actors:
                raise RuntimeError(
                    "The GLB loaded but contains no renderable actors."
                )

            self._vtk_ready = True

            # Apply component colours before the initial render.
            self._apply_component_colors()
            self._apply_condition_colors()

            # Start in a fully exploded configuration.
            self._set_explosion_value(100)

            self.renderer.ResetCamera()
            self.renderer.GetActiveCamera().Zoom(1.10)
            self.renderer.ResetCameraClippingRange()

            self._save_initial_camera()

            render_window.Render()

            self._show_loaded_model()

        except Exception as error:

            self._report_failure(
                "3D Visualization Unavailable",
                error,
            )

    # -----------------------------------------------------------------
    # ACTOR CAPTURE
    # -----------------------------------------------------------------

    def _capture_engine_actors(self):
        """
        Capture imported actors and their original properties.

        The component index mapping is enabled only when the importer
        returns the expected 113 actors. This avoids silently applying
        the wrong component labels to an unexpected actor collection.
        """

        collection = self.renderer.GetActors()

        self._actors = []
        self._actor_bounds = []
        self._actor_origins = []
        self._actor_positions = []
        self._actor_orientations = []
        self._actor_explosion_vectors = []
        self._actor_base_colors = []
        self._actor_base_opacities = []

        collection.InitTraversal()

        while True:

            actor = collection.GetNextActor()

            if actor is None:
                break

            bounds = actor.GetBounds()

            if not bounds or len(bounds) != 6:
                continue

            if not all(
                math.isfinite(float(value))
                for value in bounds
            ):
                continue

            self._actors.append(actor)
            self._actor_bounds.append(
                tuple(float(value) for value in bounds)
            )

            self._actor_origins.append(
                tuple(float(v) for v in actor.GetOrigin())
            )

            self._actor_positions.append(
                tuple(float(v) for v in actor.GetPosition())
            )

            self._actor_orientations.append(
                tuple(float(v) for v in actor.GetOrientation())
            )

            prop = actor.GetProperty()

            self._actor_base_colors.append(
                tuple(float(v) for v in prop.GetColor())
            )

            self._actor_base_opacities.append(
                float(prop.GetOpacity())
            )

        actor_count = len(self._actors)

        self._actor_mapping_valid = (
            actor_count == self.EXPECTED_ACTOR_COUNT
        )

        if not self._actor_mapping_valid:

            self.model_status_label.setText(
                f"MODEL LOADED · {actor_count} ACTORS"
            )

        self._calculate_model_geometry()

    def _calculate_model_geometry(self):

        if not self._actor_bounds:
            return

        bounds = self._actor_bounds

        overall = (
            min(item[0] for item in bounds),
            max(item[1] for item in bounds),
            min(item[2] for item in bounds),
            max(item[3] for item in bounds),
            min(item[4] for item in bounds),
            max(item[5] for item in bounds),
        )

        center = (
            (overall[0] + overall[1]) / 2.0,
            (overall[2] + overall[3]) / 2.0,
            (overall[4] + overall[5]) / 2.0,
        )

        self._assembly_center = center

        diagonal = math.sqrt(
            (overall[1] - overall[0]) ** 2
            + (overall[3] - overall[2]) ** 2
            + (overall[5] - overall[4]) ** 2
        )

        self._model_diagonal = max(
            diagonal,
            1e-6,
        )

        # The Engine-X model's shaft axis is assumed to be X.
        # This should be visually verified against the imported GLB.
        self._shaft_axis_pivot = center

        self._actor_explosion_vectors = []

        for index, item in enumerate(bounds):

            component_center = (
                (item[0] + item[1]) / 2.0,
                (item[2] + item[3]) / 2.0,
                (item[4] + item[5]) / 2.0,
            )

            vector = [
                component_center[axis] - center[axis]
                for axis in range(3)
            ]

            length = math.sqrt(
                sum(value * value for value in vector)
            )

            if length < self._model_diagonal * 0.015:

                vector = self._fallback_explosion_direction(
                    index
                )

                length = math.sqrt(
                    sum(value * value for value in vector)
                )

            self._actor_explosion_vectors.append(
                tuple(
                    value / max(length, 1e-9)
                    for value in vector
                )
            )

    @staticmethod
    def _fallback_explosion_direction(index):
        """Generate deterministic directions for central components."""

        angle = index * 2.399963229728653

        x = math.cos(angle) * 0.65
        y = math.sin(angle) * 0.85
        z = 0.55 if index % 2 == 0 else -0.55

        return (x, y, z)

    # -----------------------------------------------------------------
    # COMPONENT COLOURS
    # -----------------------------------------------------------------

    def _get_component_color(self, index):

        if index in self.FAN_COMPONENTS:
            return self.COLORS["fan"]

        if index in self.BOOSTER_COMPONENTS:
            return self.COLORS["booster"]

        if index in self.HPC_COMPONENTS:
            return self.COLORS["compressor"]

        if index in self.LPT_COMPONENTS:
            return self.COLORS["turbine"]

        if index in self.HPT_COMPONENTS:
            return self.COLORS["turbine"]

        if index in self.COMBUSTOR_COMPONENTS:
            return self.COLORS["combustor"]

        if index in self.CASING_COMPONENTS:
            return self.COLORS["casing"]

        if index in self.BEARING_COMPONENTS:
            return self.COLORS["bearing"]

        if index in self.ACCESSORY_COMPONENTS:
            return self.COLORS["accessory"]

        if index in {0, 34}:
            return self.COLORS["shaft"]

        return self.COLORS["neutral"]

    def _apply_component_colors(self):

        if not self._vtk_ready:
            return

        for index, actor in enumerate(self._actors):

            prop = actor.GetProperty()

            if self._component_colors_enabled:

                if self._actor_mapping_valid:
                    color = self._get_component_color(index)
                else:
                    color = self.COLORS["neutral"]

                prop.SetColor(*color)

            else:

                if index < len(self._actor_base_colors):
                    prop.SetColor(
                        *self._actor_base_colors[index]
                    )

            prop.SetInterpolationToPhong()
            prop.SetAmbient(0.20)
            prop.SetDiffuse(0.78)
            prop.SetSpecular(0.35)
            prop.SetSpecularPower(28)

    def set_component_colors(self, enabled):

        self._component_colors_enabled = bool(enabled)

        self._apply_component_colors()
        self._apply_condition_colors()

        self._render()

    # -----------------------------------------------------------------
    # RUL CONDITION VISUALIZATION
    # -----------------------------------------------------------------

    def _apply_condition_colors(self):
        """
        Apply condition colours to turbine hot-section components.

        The base component palette is retained when condition is healthy.
        Warning and critical states highlight turbine components.
        """

        if not self._vtk_ready:
            return

        if not self._actor_mapping_valid:
            return

        if not self._component_colors_enabled:
            return

        if self._condition_level == "HEALTHY":
            self._apply_component_colors()
            return

        if self._condition_level == "WARNING":
            highlight = self.WARNING_COLOR
        elif self._condition_level == "CRITICAL":
            highlight = self.CRITICAL_COLOR
        else:
            return

        for index, actor in enumerate(self._actors):

            if index in self.HPT_COMPONENTS or index in self.LPT_COMPONENTS:
                actor.GetProperty().SetColor(*highlight)

    # -----------------------------------------------------------------
    # EXPLODED VIEW
    # -----------------------------------------------------------------

    def _toggle_exploded_view(self, checked):

        self._set_explosion_value(
            100 if checked else 0
        )

    def _set_explosion_value(self, value):

        value = max(0, min(100, int(value)))

        self.explosion_slider.blockSignals(True)
        self.explosion_slider.setValue(value)
        self.explosion_slider.blockSignals(False)

        self._apply_explosion(value)

    def _apply_explosion(self, value):

        value = max(0, min(100, int(value)))

        self._explosion_amount = value

        self.explosion_value_label.setText(
            f"{value}%"
        )

        if not self._vtk_ready or not self._actors:
            return

        amount = value / 100.0

        # Full separation is deliberately stronger than the old
        # implementation, which only moved components by 24% of
        # the model diagonal.
        maximum_offset = (
            self._model_diagonal * 0.42 * amount
        )

        for actor, position, direction in zip(
            self._actors,
            self._actor_positions,
            self._actor_explosion_vectors,
        ):

            actor.SetPosition(
                position[0] + direction[0] * maximum_offset,
                position[1] + direction[1] * maximum_offset,
                position[2] + direction[2] * maximum_offset,
            )

        self.explode_button.blockSignals(True)
        self.explode_button.setChecked(value > 0)
        self.explode_button.blockSignals(False)

        self._render()

    # -----------------------------------------------------------------
    # X-RAY MODE
    # -----------------------------------------------------------------

    def set_xray_mode(self, enabled):

        self._xray_enabled = bool(enabled)

        if not self._vtk_ready:
            return

        if not self._actor_mapping_valid:
            self.model_status_label.setText(
                "X-RAY UNAVAILABLE · COMPONENT MAP INVALID"
            )
            self._render()
            return

        for index, actor in enumerate(self._actors):

            if index not in self.CASING_COMPONENTS:
                continue

            prop = actor.GetProperty()

            if self._xray_enabled:
                prop.SetOpacity(0.13)
                prop.SetSpecular(0.05)
            else:
                prop.SetOpacity(
                    self._actor_base_opacities[index]
                )
                prop.SetSpecular(0.35)

        self._render()

    # -----------------------------------------------------------------
    # ENGINE ANIMATION
    # -----------------------------------------------------------------

    def _animate_engine(self):
        """
        Procedural spool animation.

        RUL controls the visualization speed only.
        This is not a physical RPM prediction.
        """

        if not self._analysis_active or not self._vtk_ready:
            return

        if not self._actor_mapping_valid:
            return

        if self._predicted_rul is None:
            return

        self._animation_angle += self._animation_speed

        self._animation_angle %= 360.0

        self._apply_spool_rotations()

        self._render()

    def _apply_spool_rotations(self):

        angle = self._animation_angle

        for index, actor in enumerate(self._actors):

            if index in self.LP_SPOOL_COMPONENTS:

                base = self._actor_orientations[index]

                actor.SetOrigin(
                    *self._shaft_axis_pivot
                )

                actor.SetOrientation(
                    base[0] + angle,
                    base[1],
                    base[2],
                )

            elif index in self.HP_SPOOL_COMPONENTS:

                base = self._actor_orientations[index]

                actor.SetOrigin(
                    *self._shaft_axis_pivot
                )

                actor.SetOrientation(
                    base[0] + angle * 1.35,
                    base[1],
                    base[2],
                )

    def _restore_actor_rotations(self):

        for index, actor in enumerate(self._actors):

            actor.SetOrigin(
                *self._actor_origins[index]
            )

            actor.SetOrientation(
                *self._actor_orientations[index]
            )

    # -----------------------------------------------------------------
    # CAMERA
    # -----------------------------------------------------------------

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

        if not self._vtk_ready:
            return

        if self._initial_camera is None:
            return

        camera = self.renderer.GetActiveCamera()

        camera.SetPosition(
            *self._initial_camera["position"]
        )

        camera.SetFocalPoint(
            *self._initial_camera["focal_point"]
        )

        camera.SetViewUp(
            *self._initial_camera["view_up"]
        )

        camera.SetParallelProjection(
            self._initial_camera["parallel_projection"]
        )

        camera.SetParallelScale(
            self._initial_camera["parallel_scale"]
        )

        camera.SetViewAngle(
            self._initial_camera["view_angle"]
        )

        camera.SetClippingRange(
            *self._initial_camera["clipping_range"]
        )

        self.renderer.ResetCameraClippingRange()

        self._render()

    def reset_view(self):
        """Restore the original camera and default exploded layout."""

        if not self._vtk_ready:
            return

        self._animation_angle = 0.0

        self._restore_actor_rotations()

        self._set_explosion_value(100)

        self.explode_button.blockSignals(True)
        self.explode_button.setChecked(True)
        self.explode_button.blockSignals(False)

        self._restore_camera()

    # -----------------------------------------------------------------
    # DISPLAY
    # -----------------------------------------------------------------

    def _show_loaded_model(self):

        if not self._analysis_active or not self._vtk_ready:
            return

        self.placeholder.hide()

        self.vtk_widget.show()
        self.toolbar.show()

        self.model_status_label.setText(
            f"{self._engine_context_text}"
            f"  ·  {self._condition_level}"
            f"  ·  MODEL READY"
        )

        if self._predicted_rul is not None:
            self.animation_timer.start()
        else:
            self.animation_timer.stop()

        self._render()

    def _render(self):

        if self.vtk_widget is None:
            return

        if self.renderer is None:
            return

        self.renderer.ResetCameraClippingRange()

        render_window = self.vtk_widget.GetRenderWindow()

        if render_window is not None:
            render_window.Render()

    # -----------------------------------------------------------------
    # ERROR HANDLING
    # -----------------------------------------------------------------

    def _report_failure(self, title, error):

        if self._error_reported:
            return

        self._error_reported = True

        message = str(error).strip() or repr(error)

        self._initialization_error = (
            str(title),
            message,
        )

        self._show_failure_message()

        self.error_occurred.emit(
            str(title),
            message,
        )

    def _show_failure_message(self):

        if self._initialization_error is None:
            return

        title, message = self._initialization_error

        self.animation_timer.stop()

        if self.vtk_widget is not None:
            self.vtk_widget.hide()

        self.placeholder.setText(
            f"{title.upper()}\n\n"
            f"{message}\n\n"
            "The prediction remains available; "
            "only the 3D view failed."
        )

        self.placeholder.show()
        self.toolbar.hide()

        self.model_status_label.setText(
            "3D MODEL UNAVAILABLE"
        )

    # -----------------------------------------------------------------
    # UTILITIES
    # -----------------------------------------------------------------

    @staticmethod
    def _finite_number(value):

        try:

            number = float(value)

            return (
                number
                if math.isfinite(number)
                else None
            )

        except (TypeError, ValueError):
            return None

    @property
    def is_vtk_ready(self):
        return self._vtk_ready

    @property
    def initialization_error(self):
        return self._initialization_error

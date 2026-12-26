
import json
import math
import struct
from pathlib import Path
from time import perf_counter
from vtkmodules.vtkCommonMath import vtkMatrix4x4
from vtkmodules.vtkCommonTransforms import vtkTransform
from vtkmodules.vtkFiltersGeneral import vtkTransformPolyDataFilter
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
from PySide6.QtWidgets import QApplication

from src.hand_gesture_controller import HandGestureWorker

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
# ENGINE DIGITAL TWIN
# ---------------------------------------------------------------------

class Engine3DPanel(GlassPanel):
    """
    Analysis-driven turbofan digital twin.

    Capabilities:
        - Lazy GLB loading after successful analysis
        - GLB node-to-VTK actor mapping using geometric bounds
        - Fully exploded default configuration
        - Adjustable component separation
        - X-ray external casing visualization
        - Component-specific subsystem colours
        - Independent LP and HP spool animation
        - RUL and health-dependent visual animation
        - Interactive VTK camera controls
        - Camera-only reset

    IMPORTANT:
        Animation is a visual representation of predicted condition.
        It is not measured or predicted physical engine RPM.

        When health_score is unavailable, stable-sensor fraction is
        used only as a provisional visual proxy. It is not a validated
        engine-health metric.
    """

    error_occurred = Signal(str, str)

    EXPECTED_ACTOR_COUNT = 113
    MAX_RUL = 125.0

    MIN_VISUAL_SPEED = 30.0
    MAX_VISUAL_SPEED = 360.0
    HP_VISUAL_SPEED_RATIO = 1.12

    # GLB node identifiers.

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

    ACCESSORY_COMPONENTS = {
        107, 108, 109, 110, 111,
    }

    FIXED_COMPONENTS = {112}

    ROTATING_COMPONENTS = (
        LP_SPOOL_COMPONENTS | HP_SPOOL_COMPONENTS
    )

    XRAY_COMPONENTS = CASING_COMPONENTS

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

    def __init__(self, parent=None):
        super().__init__(parent)

        self._analysis_active = False
        self._initialization_started = False
        self._initialization_error = None
        self._error_reported = False
        self._vtk_ready = False

        self.importer = None
        self.renderer = None
        self.vtk_widget = None

        self._actors = []
        self._actor_bounds = []

        self._actor_node_ids = []
        self._node_to_actor = {}

        self._actor_positions = []
        self._actor_origins = []
        self._actor_orientations = []

        # Original GLTF transformations and geometry filters.
        self._actor_base_matrices = []
        self._actor_geometry_transforms = []
        self._actor_geometry_filters = []

        self._actor_base_colors = []
        self._actor_base_opacities = []
        self._actor_base_specular = []
        self._actor_base_ambient = []

        self._actor_explosion_vectors = []
        self._actor_explosion_scales = []

        # Hierarchical matrix explosion.
        self._actor_explosion_axial_vectors = []
        self._actor_explosion_radial_vectors = []

        self._actor_explosion_axial_scales = []
        self._actor_explosion_radial_scales = []

        self._assembly_center = (0.0, 0.0, 0.0)
        self._model_diagonal = 1.0

        self._shaft_axis_pivot = (0.0, 0.0, 0.0)
        self._initial_camera = None

        self._analysis_result = None
        self._engine_context_text = "ENGINE"

        self._predicted_rul = None
        self._health_score = None
        self._health_score_source = None

        self._lp_rpm = None
        self._hp_rpm = None

        self._lp_speed = 0.0
        self._hp_speed = 0.0

        self._lp_target_speed = 0.0
        self._hp_target_speed = 0.0

        self._condition_level = "UNKNOWN"

        self._actor_mapping_valid = False

        self._explosion_amount = 0
        self._xray_enabled = False
        self._component_colors_enabled = True

        # Hand gesture controller
        self._gesture_worker = None
        self._gesture_zoom_previous = None
        self._gesture_error_state = False

        self._gesture_last_explosion_update = 0.0
        self._gesture_explosion_interval = 1.0 / 15.0

        self._gesture_rotation_anchor = None
        self._gesture_rotation_camera_state = None
        self._gesture_rotation_sensitivity = 150.0

        # Prevent hand gestures from fighting VTK mouse interaction.
        self._vtk_mouse_interaction_active = False

        self._gesture_zoom_sensitivity = 1.8
        self._gesture_status = "HAND CONTROL OFF"


        self._hp_angle = 0.0

        # Actual RPM from the selected C-MAPSS cycle
        self._lp_rpm = 0.0
        self._hp_rpm = 0.0

        # Animation speeds in degrees per second
        self._lp_speed = 0.0
        self._hp_speed = 0.0

        # Target animation speeds
        self._lp_target_speed = 0.0
        self._hp_target_speed = 0.0

        # Visual scaling: actual RPM remains unchanged in the display
        self.RPM_VISUAL_SCALE = 0.01

        self._last_animation_time = None

        self.model_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "models"
            / "turbofan.glb"
        )

        self.animation_timer = QTimer(self)
        self.animation_timer.setInterval(33)
        self.animation_timer.timeout.connect(
            self._animate_engine
        )

        self._build_interface()
        app = QApplication.instance()

        if app is not None:
            app.aboutToQuit.connect(
                self.stop_hand_gesture_control
            )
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

        # Empty state: let the dashboard background show through.
        # The blue viewport background is enabled only after the model
        # has loaded successfully. Qt border-radius does not guarantee
        # clipping of a native VTK/OpenGL surface to rounded corners.
        self.viewport_frame.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.viewport_frame.setAttribute(
            Qt.WidgetAttribute.WA_NoSystemBackground,
            True,
        )
        self.viewport_frame.setAutoFillBackground(False)
        self._set_viewport_model_style(False)

        self.viewport_layout = QVBoxLayout(
            self.viewport_frame
        )
        self.viewport_layout.setContentsMargins(0, 0, 0, 0)
        self.viewport_layout.setSpacing(0)

        self.placeholder = QLabel(
            "ENGINE DIGITAL TWIN\n\n"
            "Run an engine analysis to load the 3D model."
        )

        self.placeholder.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.placeholder.setWordWrap(True)

        self.placeholder.setStyleSheet(
            "color:#A9C2D3;"
            "font-size:11px;"
            "font-weight:700;"
            "background:transparent;"
            "border:0;"
            "padding:18px;"
        )

        self.viewport_layout.addWidget(
            self.placeholder,
            1,
        )

        layout.addWidget(self.viewport_frame, 1)

        self.toolbar = self._build_toolbar()
        self.toolbar.hide()

        layout.addWidget(self.toolbar)

        footer = QHBoxLayout()
        footer.setContentsMargins(2, 1, 2, 0)
        footer.setSpacing(8)

        self.model_status_label = QLabel(
            "WAITING FOR ANALYSIS"
        )

        self.model_status_label.setStyleSheet(
            "color:#8FAFC3;"
            "font-size:8px;"
            "font-weight:800;"
            "letter-spacing:.6px;"
            "background:transparent;"
            "border:0;"
        )

        self.lp_rpm_label = QLabel("LP FAN: — RPM")
        self.hp_rpm_label = QLabel("HP CORE: — RPM")
        self.rul_label = QLabel("PREDICTED RUL: —")

        rpm_style = (
            "color:#65D9FF;"
            "font-size:9px;"
            "font-weight:900;"
            "background:transparent;"
            "border:0;"
        )

        self.lp_rpm_label.setStyleSheet(rpm_style)
        self.hp_rpm_label.setStyleSheet(rpm_style)

        self.rul_label.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )

        self.rul_label.setStyleSheet(
            "color:#75D9F2;"
            "font-size:9px;"
            "font-weight:900;"
            "background:transparent;"
            "border:0;"
        )

        footer.addWidget(self.model_status_label, 1)
        footer.addWidget(self.lp_rpm_label)
        footer.addWidget(self.hp_rpm_label)
        footer.addWidget(self.rul_label)
        self.rul_label.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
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

        self.hand_control_button = QPushButton(
            "HAND CONTROL"
        )

        self.hand_control_button.setCheckable(True)

        self.hand_control_button.setToolTip(
            "Enable webcam-based engine gesture controls."
        )

        self.hand_control_button.toggled.connect(
            self.toggle_hand_gesture_control
        )

        self.hand_status_label = QLabel("CAMERA OFF")

        self.hand_status_label.setStyleSheet(
            "color:#91AFC2;"
            "font-size:8px;"
            "font-weight:800;"
            "background:transparent;"
            "border:0;"
        )
        self.reset_button.setToolTip(
            "Restore the original camera position only."
        )
        self.reset_button.clicked.connect(
            self.reset_view
        )

        self.xray_button = QPushButton("X-RAY")
        self.xray_button.setCheckable(True)
        self.xray_button.setToolTip(
            "Make external engine casings transparent."
        )
        self.xray_button.toggled.connect(
            self.set_xray_mode
        )

        self.color_button = QPushButton(
            "COMPONENT COLORS"
        )
        self.color_button.setCheckable(True)
        self.color_button.setChecked(True)
        self.color_button.setToolTip(
            "Toggle component-specific colours."
        )
        self.color_button.toggled.connect(
            self.set_component_colors
        )

        button_style = (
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
        for button in (
            self.hand_control_button,
            self.reset_button,
            self.xray_button,
            self.color_button,
        ):
            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            button.setFixedHeight(25)
            button.setStyleSheet(button_style)

        explosion_label = QLabel("EXPLODED VIEW")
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
        # 0% keeps the engine assembled; moving right increases separation.
        self.explosion_slider.setValue(0)
        self.explosion_slider.setFixedWidth(140)
        self.explosion_slider.setToolTip(
            "Adjust the separation distance between components."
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

        row.addWidget(self.hand_control_button)
        row.addWidget(self.hand_status_label)

        row.addWidget(self.reset_button)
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
        """Reveal the digital twin after a successful prediction."""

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
                f"PREDICTED RUL: "
                f"{self._predicted_rul:.2f} CYCLES"
            )

        subset = self._analysis_result.get("subset", "—")
        unit_id = self._analysis_result.get("unit_id", "—")
        cycle = self._analysis_result.get("cycle", "—")

        self._engine_context_text = (
            f"{subset}  ·  ENGINE {unit_id}  ·  CYCLE {cycle}"
        )

        self._extract_health_score()
        self._update_condition()

        if self._vtk_ready:
            self._apply_component_colors()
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
        """Hide the digital twin when the analysis is cleared."""

        self._analysis_active = False
        self._analysis_result = None

        self._predicted_rul = None
        self._health_score = None
        self._health_score_source = None

        # Reset RPM telemetry
        self._lp_rpm = None
        self._hp_rpm = None

        # Reset current animation speeds
        self._lp_speed = 0.0
        self._hp_speed = 0.0

        # Reset target animation speeds
        self._lp_target_speed = 0.0
        self._hp_target_speed = 0.0

        # Reset shaft rotation angles
        self._lp_angle = 0.0
        self._hp_angle = 0.0

        self.animation_timer.stop()
        self._last_animation_time = None

        if self.vtk_widget is not None:
            self.vtk_widget.hide()

        self._set_viewport_model_style(False)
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
            self._lp_angle = 0.0
            self._hp_angle = 0.0

            self._restore_actor_rotations()
            self._set_explosion_value(0)
            self._set_xray_state(False)

            self._component_colors_enabled = True

            self.color_button.blockSignals(True)
            self.color_button.setChecked(True)
            self.color_button.blockSignals(False)

            self._apply_component_colors()
            self._render()

    # -----------------------------------------------------------------
    # HEALTH AND CONDITION
    # -----------------------------------------------------------------

    def _extract_health_score(self):
        """
        Extract a health score from the analysis result.

        Preferred:
            health_score: 0-100 or 0-1.

        Fallback:
            stable_sensors / total_sensors.

        The fallback measures sensor stability only. It is not a
        validated engine-health score.
        """

        self._health_score = None
        self._health_score_source = None

        supplied_score = self._finite_number(
            self._analysis_result.get("health_score")
        )

        if supplied_score is not None:

            if 0.0 <= supplied_score <= 1.0:
                self._health_score = supplied_score

            elif 0.0 <= supplied_score <= 100.0:
                self._health_score = supplied_score / 100.0

            if self._health_score is not None:
                self._health_score_source = "health_score"
                return

        health_status = self._analysis_result.get(
            "health_status"
        )

        if not isinstance(health_status, dict):
            return

        increasing = self._finite_number(
            health_status.get("increasing_sensors")
        )
        decreasing = self._finite_number(
            health_status.get("decreasing_sensors")
        )
        stable = self._finite_number(
            health_status.get("stable_sensors")
        )

        if (
            increasing is None
            or decreasing is None
            or stable is None
        ):
            return

        total = increasing + decreasing + stable

        if total <= 0:
            return

        self._health_score = min(
            max(stable / total, 0.0),
            1.0,
        )

        self._health_score_source = "sensor_stability_proxy"

    def _update_condition(self):
        """Drive visual spool speed from the displayed predicted RUL."""

        rul = self._predicted_rul

        # Determine engine condition from the same RUL value.
        if rul is None:
            self._condition_level = "UNKNOWN"
        elif rul <= 15:
            self._condition_level = "CRITICAL"
        elif rul <= 40:
            self._condition_level = "WARNING"
        else:
            self._condition_level = "HEALTHY"

        # Preserve actual measured RPM as separate telemetry.
        sensor_values = (
            self._analysis_result or {}
        ).get("sensor_values", {})

        self._lp_rpm = self._finite_number(
            sensor_values.get("sensor_8")
        )

        self._hp_rpm = self._finite_number(
            sensor_values.get("sensor_9")
        )

        self.lp_rpm_label.setText(
            f"LP FAN: {self._lp_rpm:,.0f} RPM"
            if self._lp_rpm is not None
            else "LP FAN: N/A"
        )

        self.hp_rpm_label.setText(
            f"HP CORE: {self._hp_rpm:,.0f} RPM"
            if self._hp_rpm is not None
            else "HP CORE: N/A"
        )

        # No valid prediction: stop the visual animation.
        if rul is None or rul <= 0:
            self._lp_target_speed = 0.0
            self._hp_target_speed = 0.0
            return

        # Normalize the exact RUL value displayed on screen.
        normalized_rul = min(
            max(rul / self.MAX_RUL, 0.0),
            1.0,
        )

        # Higher RUL = faster visual rotation.
        base_speed = (
            self.MIN_VISUAL_SPEED
            + normalized_rul
            * (
                self.MAX_VISUAL_SPEED
                - self.MIN_VISUAL_SPEED
            )
        )

        self._lp_target_speed = base_speed

        self._hp_target_speed = (
            base_speed * self.HP_VISUAL_SPEED_RATIO
        )

    # -----------------------------------------------------------------
    # GLB METADATA
    # -----------------------------------------------------------------

    @staticmethod
    def _read_glb(path):
        """Read the JSON and binary chunks from a GLB file."""

        with open(path, "rb") as file:
            data = file.read()

        if len(data) < 20:
            raise ValueError("GLB file is incomplete.")

        magic, version, total_length = struct.unpack_from(
            "<4sII",
            data,
            0,
        )

        if magic != b"glTF":
            raise ValueError("Invalid GLB file signature.")

        if version != 2:
            raise ValueError(
                f"Unsupported GLB version: {version}"
            )

        if total_length > len(data):
            raise ValueError(
                "GLB declares a length larger than the file."
            )

        offset = 12
        gltf_json = None
        binary_data = b""

        while offset + 8 <= total_length:

            chunk_length, chunk_type = struct.unpack_from(
                "<II",
                data,
                offset,
            )
            offset += 8

            chunk = data[offset:offset + chunk_length]
            offset += chunk_length

            if chunk_type == 0x4E4F534A:
                gltf_json = json.loads(
                    chunk.decode("utf-8").rstrip("\x00 ")
                )

            elif chunk_type == 0x004E4942:
                binary_data = chunk

        if gltf_json is None:
            raise ValueError(
                "GLB JSON chunk was not found."
            )

        return gltf_json, binary_data

    @staticmethod
    def _accessor_position_bounds(
        gltf,
        binary_data,
        accessor_index,
    ):
        """Read POSITION min/max values from a GLB accessor."""

        accessors = gltf.get("accessors", [])

        if accessor_index >= len(accessors):
            raise ValueError(
                "GLB references an invalid accessor."
            )

        accessor = accessors[accessor_index]

        if "min" in accessor and "max" in accessor:
            minimum = accessor["min"]
            maximum = accessor["max"]

            return (
                tuple(float(v) for v in minimum),
                tuple(float(v) for v in maximum),
            )

        if accessor.get("componentType") != 5126:
            raise ValueError(
                "Unsupported POSITION component type."
            )

        if accessor.get("type") != "VEC3":
            raise ValueError(
                "Expected POSITION VEC3 accessor."
            )

        buffer_views = gltf.get("bufferViews", [])

        buffer_view_index = accessor.get("bufferView")

        if buffer_view_index is None:
            raise ValueError(
                "Sparse POSITION accessors are unsupported."
            )

        view = buffer_views[buffer_view_index]

        start = (
            view.get("byteOffset", 0)
            + accessor.get("byteOffset", 0)
        )

        stride = view.get("byteStride", 12)
        count = accessor["count"]

        points = []

        for index in range(count):
            x, y, z = struct.unpack_from(
                "<fff",
                binary_data,
                start + index * stride,
            )
            points.append((x, y, z))

        if not points:
            raise ValueError(
                "POSITION accessor contains no vertices."
            )

        minimum = tuple(
            min(point[axis] for point in points)
            for axis in range(3)
        )

        maximum = tuple(
            max(point[axis] for point in points)
            for axis in range(3)
        )

        return minimum, maximum

    def _get_glb_node_bounds(self):
        """
        Build node-index -> expected world-space bounds.

        The model uses a root scale of 0.001.
        """

        gltf, binary_data = self._read_glb(self.model_path)

        nodes = gltf.get("nodes", [])
        meshes = gltf.get("meshes", [])

        scenes = gltf.get("scenes", [])
        scene_index = gltf.get("scene", 0)

        if scenes and scene_index < len(scenes):
            roots = scenes[scene_index].get("nodes", [])
        else:
            roots = list(range(len(nodes)))

        world_scales = {}

        def walk(node_index, parent_scale):

            node = nodes[node_index]

            local_scale = node.get(
                "scale",
                [1.0, 1.0, 1.0],
            )

            combined_scale = tuple(
                parent_scale[axis] * float(local_scale[axis])
                for axis in range(3)
            )

            world_scales[node_index] = combined_scale

            for child in node.get("children", []):
                walk(child, combined_scale)

        for root_index in roots:
            walk(root_index, (1.0, 1.0, 1.0))

        node_bounds = {}

        for node_index, node in enumerate(nodes):

            mesh_index = node.get("mesh")

            if mesh_index is None:
                continue

            if mesh_index >= len(meshes):
                continue

            primitives = meshes[mesh_index].get(
                "primitives",
                [],
            )

            if not primitives:
                continue

            attributes = primitives[0].get(
                "attributes",
                {},
            )

            position_accessor = attributes.get("POSITION")

            if position_accessor is None:
                continue

            minimum, maximum = self._accessor_position_bounds(
                gltf,
                binary_data,
                position_accessor,
            )

            scale = world_scales.get(
                node_index,
                (1.0, 1.0, 1.0),
            )

            transformed_min = []
            transformed_max = []

            for axis in range(3):

                a = minimum[axis] * scale[axis]
                b = maximum[axis] * scale[axis]

                transformed_min.append(min(a, b))
                transformed_max.append(max(a, b))

            node_bounds[node_index] = (
                transformed_min[0],
                transformed_max[0],
                transformed_min[1],
                transformed_max[1],
                transformed_min[2],
                transformed_max[2],
            )

        if len(node_bounds) != self.EXPECTED_ACTOR_COUNT:
            raise RuntimeError(
                "Unexpected GLB component inventory: "
                f"{len(node_bounds)} mesh nodes found; "
                f"{self.EXPECTED_ACTOR_COUNT} expected."
            )

        return node_bounds

    # -----------------------------------------------------------------
    # VTK INITIALIZATION
    # -----------------------------------------------------------------

    def _initialize_vtk(self):
        """Import the GLB after a successful analysis."""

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

            self.vtk_widget.setAttribute(
                Qt.WidgetAttribute.WA_TranslucentBackground,
                False,
            )
            self.vtk_widget.setStyleSheet(
                "background:#061426;"
                "border:0;"
                "border-radius:20px;"
            )

            self.viewport_layout.addWidget(
                self.vtk_widget,
                1,
            )
            # Keep the native VTK surface hidden while it initializes.
            self.vtk_widget.hide()

            render_window = self.vtk_widget.GetRenderWindow()

            if render_window is None:
                raise RuntimeError(
                    "VTK did not provide a render window."
                )

            render_window.SetAlphaBitPlanes(0)
            render_window.SetMultiSamples(0)

            self.vtk_widget.Initialize()

            interactor = render_window.GetInteractor()

            interactor.SetInteractorStyle(
                vtkInteractorStyleTrackballCamera()
            )

            # Track mouse interaction so gesture rotation cannot
            # overwrite a camera movement performed with the mouse.
            interactor.AddObserver(
                "LeftButtonPressEvent",
                self._on_vtk_mouse_press,
            )
            interactor.AddObserver(
                "LeftButtonReleaseEvent",
                self._on_vtk_mouse_release,
            )
            interactor.AddObserver(
                "MiddleButtonPressEvent",
                self._on_vtk_mouse_press,
            )
            interactor.AddObserver(
                "MiddleButtonReleaseEvent",
                self._on_vtk_mouse_release,
            )
            interactor.AddObserver(
                "RightButtonPressEvent",
                self._on_vtk_mouse_press,
            )
            interactor.AddObserver(
                "RightButtonReleaseEvent",
                self._on_vtk_mouse_release,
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

            # Blue gradient background for the 3D engine viewport.
            self.renderer.SetGradientBackground(True)

            self.renderer.SetBackground(0.020, 0.055, 0.095)
            self.renderer.SetBackground2(0.065, 0.155, 0.235)

            self.renderer.SetBackgroundAlpha(1.0)

            self.renderer.SetUseDepthPeeling(True)
            self.renderer.SetMaximumNumberOfPeels(100)
            self.renderer.SetOcclusionRatio(0.1)

            self._capture_engine_actors()

            if not self._actors:
                raise RuntimeError(
                    "The GLB contains no renderable actors."
                )

            self._map_actors_to_glb_nodes()

            self._vtk_ready = True

            self._apply_component_colors()
            self._apply_condition_colors()

            self._set_explosion_value(0)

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
    # ACTOR CAPTURE AND MAPPING
    # -----------------------------------------------------------------

    def _capture_engine_actors(self):

        collection = self.renderer.GetActors()

        self._actors = []
        self._actor_bounds = []

        self._actor_positions = []
        self._actor_origins = []
        self._actor_orientations = []

        self._actor_base_matrices = []
        self._actor_geometry_transforms = []
        self._actor_geometry_filters = []

        self._actor_base_colors = []
        self._actor_base_opacities = []
        self._actor_base_specular = []
        self._actor_base_ambient = []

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

            mapper = actor.GetMapper()

            if mapper is None:
                raise RuntimeError(
                    "A GLB component has no VTK mapper."
                )

            polydata = mapper.GetInput()

            if polydata is None:
                raise RuntimeError(
                    "A GLB component has no polygonal input."
                )

            # Preserve the complete original GLTF transformation.
            base_matrix = vtkMatrix4x4()
            base_matrix.DeepCopy(actor.GetMatrix())

            # Bake the original actor transformation into its geometry.
            geometry_transform = vtkTransform()
            geometry_transform.SetMatrix(base_matrix)

            geometry_filter = vtkTransformPolyDataFilter()
            geometry_filter.SetInputData(polydata)
            geometry_filter.SetTransform(geometry_transform)
            geometry_filter.Update()

            # The mapper now renders transformed geometry.
            mapper.SetInputConnection(
                geometry_filter.GetOutputPort()
            )

            # Clear the original actor transformation.
            # Future movement will happen through the geometry filter.
            actor.SetUserMatrix(None)
            actor.SetPosition(0.0, 0.0, 0.0)
            actor.SetOrigin(0.0, 0.0, 0.0)
            actor.SetOrientation(0.0, 0.0, 0.0)
            actor.SetScale(1.0, 1.0, 1.0)

            self._actors.append(actor)

            self._actor_bounds.append(
                tuple(float(v) for v in bounds)
            )

            self._actor_positions.append(
                (0.0, 0.0, 0.0)
            )

            self._actor_origins.append(
                (0.0, 0.0, 0.0)
            )

            self._actor_orientations.append(
                (0.0, 0.0, 0.0)
            )

            self._actor_base_matrices.append(
                base_matrix
            )

            self._actor_geometry_transforms.append(
                geometry_transform
            )

            self._actor_geometry_filters.append(
                geometry_filter
            )

            prop = actor.GetProperty()

            self._actor_base_colors.append(
                tuple(float(v) for v in prop.GetColor())
            )

            self._actor_base_opacities.append(
                float(prop.GetOpacity())
            )

            self._actor_base_specular.append(
                float(prop.GetSpecular())
            )

            self._actor_base_ambient.append(
                float(prop.GetAmbient())
            )

            actor.Modified()

        if len(self._actors) != self.EXPECTED_ACTOR_COUNT:
            raise RuntimeError(
                "Unexpected VTK actor count: "
                f"{len(self._actors)} actors found; "
                f"{self.EXPECTED_ACTOR_COUNT} expected."
            )

        print(
            "[EXPLODED VIEW] Geometry transformation filters created:",
            len(self._actor_geometry_filters),
            flush=True
        )


    @staticmethod
    def _bounds_error(first, second):

        return max(
            abs(float(first[index]) - float(second[index]))
            for index in range(6)
        )

    def _map_actors_to_glb_nodes(self):
        """
        Match VTK actors to GLB node IDs using bounding boxes.

        Actor traversal order is deliberately not used as a mapping.
        """

        expected_bounds = self._get_glb_node_bounds()

        candidates = []

        for actor_index, actor_bounds in enumerate(
            self._actor_bounds
        ):

            for node_index, node_bounds in expected_bounds.items():

                error = self._bounds_error(
                    actor_bounds,
                    node_bounds,
                )

                candidates.append(
                    (error, actor_index, node_index)
                )

        candidates.sort(key=lambda item: item[0])

        actor_to_node = {}
        used_nodes = set()

        tolerance = 1e-5

        for error, actor_index, node_index in candidates:

            if error > tolerance:
                break

            if actor_index in actor_to_node:
                continue

            if node_index in used_nodes:
                continue

            actor_to_node[actor_index] = node_index
            used_nodes.add(node_index)

        if len(actor_to_node) != self.EXPECTED_ACTOR_COUNT:
            raise RuntimeError(
                "GLB actor mapping failed. "
                f"Only {len(actor_to_node)} of "
                f"{self.EXPECTED_ACTOR_COUNT} actors "
                "could be uniquely identified."
            )

        self._actor_node_ids = [
            actor_to_node[index]
            for index in range(len(self._actors))
        ]

        self._node_to_actor = {
            node_id: actor_index
            for actor_index, node_id
            in enumerate(self._actor_node_ids)
        }

        self._actor_mapping_valid = True

        self._calculate_model_geometry()

    # -----------------------------------------------------------------
    # MODEL GEOMETRY AND EXPLOSION DIRECTIONS
    # -----------------------------------------------------------------

    def _calculate_model_geometry(self):
        """
        Calculate hierarchical explosion directions.

        X-axis:
            Main engine shaft and axial assembly separation.

        Y-Z plane:
            Radial component separation.

        Each component retains its original GLB transformation.
        """

        engine_bounds = [
            bounds
            for index, bounds in enumerate(self._actor_bounds)
            if self._actor_node_ids[index] not in self.FIXED_COMPONENTS
        ]

        if not engine_bounds:
            raise RuntimeError("No engine geometry was found.")

        overall = (
            min(b[0] for b in engine_bounds),
            max(b[1] for b in engine_bounds),
            min(b[2] for b in engine_bounds),
            max(b[3] for b in engine_bounds),
            min(b[4] for b in engine_bounds),
            max(b[5] for b in engine_bounds),
        )

        center = (
            (overall[0] + overall[1]) / 2,
            (overall[2] + overall[3]) / 2,
            (overall[4] + overall[5]) / 2,
        )

        self._assembly_center = center

        diagonal = math.sqrt(
            (overall[1] - overall[0]) ** 2
            + (overall[3] - overall[2]) ** 2
            + (overall[5] - overall[4]) ** 2
        )

        self._model_diagonal = max(diagonal, 1e-6)

        front_nodes = (
            self.FAN_COMPONENTS
            | self.BOOSTER_COMPONENTS
            | self.HPC_COMPONENTS
        )

        rear_nodes = (
            self.LPT_COMPONENTS
            | self.HPT_COMPONENTS
        )

        self._actor_explosion_vectors = []
        self._actor_explosion_scales = []

        self._actor_explosion_axial_vectors = []
        self._actor_explosion_radial_vectors = []

        self._actor_explosion_axial_scales = []
        self._actor_explosion_radial_scales = []

        for index, bounds in enumerate(self._actor_bounds):

            node_id = self._actor_node_ids[index]

            if node_id in self.FIXED_COMPONENTS:

                self._actor_explosion_vectors.append((0.0, 0.0, 0.0))
                self._actor_explosion_scales.append(0.0)

                self._actor_explosion_axial_vectors.append(
                    (0.0, 0.0, 0.0)
                )
                self._actor_explosion_radial_vectors.append(
                    (0.0, 0.0, 0.0)
                )

                self._actor_explosion_axial_scales.append(0.0)
                self._actor_explosion_radial_scales.append(0.0)

                continue

            component_center = (
                (bounds[0] + bounds[1]) / 2,
                (bounds[2] + bounds[3]) / 2,
                (bounds[4] + bounds[5]) / 2,
            )

            dx = component_center[0] - center[0]
            dy = component_center[1] - center[1]
            dz = component_center[2] - center[2]

            # ---------------------------------------------------------
            # AXIAL DIRECTION
            # ---------------------------------------------------------

            if node_id in front_nodes:
                axial_direction = -1.0

            elif node_id in rear_nodes:
                axial_direction = 1.0

            elif node_id == 0:
                axial_direction = -1.0

            elif node_id == 34:
                axial_direction = 1.0

            elif abs(dx) > self._model_diagonal * 0.015:
                axial_direction = 1.0 if dx > 0 else -1.0

            else:
                axial_direction = 0.0

            # ---------------------------------------------------------
            # RADIAL DIRECTION
            # ---------------------------------------------------------

            radial_length = math.hypot(dy, dz)

            if radial_length > 1e-8:
                radial_y = dy / radial_length
                radial_z = dz / radial_length
            else:
                radial_y = 0.0
                radial_z = 0.0

            # ---------------------------------------------------------
            # ASSEMBLY MOVEMENT PROFILES
            # ---------------------------------------------------------

            if node_id in front_nodes:
                axial_scale = 1.00
                radial_scale = 0.10

            elif node_id in rear_nodes:
                axial_scale = 1.00
                radial_scale = 0.12

            elif node_id in {0, 34}:
                axial_scale = 0.90
                radial_scale = 0.0

            elif node_id in self.CASING_COMPONENTS:
                axial_scale = 0.05
                radial_scale = 1.20

            elif node_id in self.BEARING_COMPONENTS:
                axial_scale = 0.55
                radial_scale = 0.65

            elif node_id in self.ACCESSORY_COMPONENTS:
                axial_scale = 0.20
                radial_scale = 1.10

            elif node_id in self.COMBUSTOR_COMPONENTS:
                axial_scale = 0.25
                radial_scale = 0.95

            elif 45 <= node_id <= 62:
                axial_scale = 0.55
                radial_scale = 0.45

            else:
                axial_scale = 0.40
                radial_scale = 0.40

            axial_vector = (
                axial_direction,
                0.0,
                0.0,
            )

            radial_vector = (
                0.0,
                radial_y,
                radial_z,
            )

            self._actor_explosion_axial_vectors.append(
                axial_vector
            )

            self._actor_explosion_radial_vectors.append(
                radial_vector
            )

            self._actor_explosion_axial_scales.append(
                axial_scale
            )

            self._actor_explosion_radial_scales.append(
                radial_scale
            )

            # Preserve the existing compatibility arrays.
            combined = (
                axial_direction * axial_scale,
                radial_y * radial_scale,
                radial_z * radial_scale,
            )

            length = math.sqrt(
                sum(component ** 2 for component in combined)
            )

            if length > 1e-8:
                combined = tuple(
                    component / length
                    for component in combined
                )

            self._actor_explosion_vectors.append(combined)

            self._actor_explosion_scales.append(
                self._component_explosion_scale(node_id)
            )

    @staticmethod
    def _central_component_direction(node_id):
        """Assign deterministic directions to central components."""

        if node_id in {0, 34}:
            return (1.0, 0.0, 0.0)

        if node_id in {1, 2} or 27 <= node_id <= 29:
            return (-1.0, 0.0, 0.0)

        if 30 <= node_id <= 33:
            return (1.0, 0.0, 0.0)

        if 35 <= node_id <= 44:
            return (-1.0, 0.0, 0.0)

        if 63 <= node_id <= 87:
            return (0.0, 0.0, 1.0)

        if node_id in {97, 98, 99, 100, 101}:
            return (0.0, 1.0, 0.0)

        return (0.0, 0.0, 1.0)

    @staticmethod
    def _component_explosion_scale(node_id):
        """Visual separation multipliers, not manufacturing tolerances."""

        if node_id in {0, 34}:
            return 1.35

        if 1 <= node_id <= 26:
            return 1.15

        if 27 <= node_id <= 44:
            return 1.10

        if 45 <= node_id <= 62:
            return 0.90

        if 63 <= node_id <= 87:
            return 1.00

        if 88 <= node_id <= 106:
            return 1.20

        if 107 <= node_id <= 111:
            return 1.35

        return 1.0

    # -----------------------------------------------------------------
    # COMPONENT CLASSIFICATION AND COLOURS
    # -----------------------------------------------------------------

    def _get_component_color(self, node_id):

        if node_id in self.FAN_COMPONENTS:
            return self.COLORS["fan"]

        if node_id in self.BOOSTER_COMPONENTS:
            return self.COLORS["booster"]

        if node_id in self.HPC_COMPONENTS:
            return self.COLORS["compressor"]

        if (
            node_id in self.LPT_COMPONENTS
            or node_id in self.HPT_COMPONENTS
        ):
            return self.COLORS["turbine"]

        if node_id in self.COMBUSTOR_COMPONENTS:
            return self.COLORS["combustor"]

        if node_id in self.CASING_COMPONENTS:
            return self.COLORS["casing"]

        if node_id in self.BEARING_COMPONENTS:
            return self.COLORS["bearing"]

        if node_id in self.ACCESSORY_COMPONENTS:
            return self.COLORS["accessory"]

        if node_id in {0, 34}:
            return self.COLORS["shaft"]

        return self.COLORS["neutral"]

    def _apply_component_colors(self):

        if not self._vtk_ready:
            return

        for actor_index, actor in enumerate(self._actors):

            prop = actor.GetProperty()

            if self._component_colors_enabled:
                node_id = self._actor_node_ids[actor_index]

                prop.SetColor(
                    *self._get_component_color(node_id)
                )
            else:
                prop.SetColor(
                    *self._actor_base_colors[actor_index]
                )

            prop.SetInterpolationToPhong()
            prop.SetAmbient(0.20)
            prop.SetDiffuse(0.78)
            prop.SetSpecular(0.35)
            prop.SetSpecularPower(28)

        self._apply_xray_properties()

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
        Apply RUL-based visual highlights.

        These are visualization heuristics, not validated
        maintenance thresholds.
        """

        if not self._vtk_ready:
            return

        if not self._component_colors_enabled:
            return

        if not self._actor_mapping_valid:
            return

        if self._condition_level == "HEALTHY":
            return

        if self._condition_level == "WARNING":
            highlight = self.WARNING_COLOR

        elif self._condition_level == "CRITICAL":
            highlight = self.CRITICAL_COLOR

        else:
            return

        for actor_index, actor in enumerate(self._actors):

            node_id = self._actor_node_ids[actor_index]

            if (
                node_id in self.HPT_COMPONENTS
                or node_id in self.LPT_COMPONENTS
            ):
                actor.GetProperty().SetColor(*highlight)

    # -----------------------------------------------------------------
    # EXPLODED VIEW
    # -----------------------------------------------------------------

    def _set_explosion_value(self, value):

        value = max(0, min(100, int(value)))

        self.explosion_slider.blockSignals(True)
        self.explosion_slider.setValue(value)
        self.explosion_slider.blockSignals(False)

        self._apply_explosion(value)


    # -----------------------------------------------------------------
    # HAND GESTURE CONTROL
    # -----------------------------------------------------------------


    def toggle_hand_gesture_control(self, enabled):
        """Start or stop the webcam gesture controller."""

        if not enabled:
            self.stop_hand_gesture_control()
            return

        self._gesture_error_state = False

        # Prevent multiple webcam workers and clean up
        # a previously terminated worker.
        if self._gesture_worker is not None:

            if self._gesture_worker.isRunning():
                return

            old_worker = self._gesture_worker
            self._gesture_worker = None
            old_worker.deleteLater()

        model_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "gestures"
            / "hand_landmarker.task"
        )

        if not model_path.is_file():

            self.hand_control_button.blockSignals(True)
            self.hand_control_button.setChecked(False)
            self.hand_control_button.blockSignals(False)

            self.hand_status_label.setText("MODEL NOT FOUND")

            self.error_occurred.emit(
                "Hand Gesture Model Missing",
                f"Model not found: {model_path}"
            )
            return

        self._gesture_zoom_previous = None
        self._gesture_last_explosion_update = 0.0

        self._gesture_worker = HandGestureWorker(
            model_path=model_path,
            camera_index=0,
            parent=self,
            preview_enabled=False,
        )

        self._gesture_worker.status_changed.connect(
            self._on_hand_gesture_status
        )

        self._gesture_worker.gesture_ready.connect(
            self._apply_hand_gesture
        )

        self._gesture_worker.error_occurred.connect(
            self._on_hand_gesture_error
        )

        self.hand_control_button.setText("STOP HAND CONTROL")

        self.hand_status_label.setText(
            "STARTING CAMERA..."
        )

        self._gesture_worker.start()

    def _on_hand_gesture_status(self, message):
        """Update camera status without overwriting an error."""

        if self._gesture_error_state:
            return

        self._gesture_status = message

        if hasattr(self, "hand_status_label"):
            self.hand_status_label.setText(message)


    def _on_hand_gesture_error(self, message):
        """Handle worker errors without blocking the GUI unnecessarily."""

        self._gesture_error_state = True
        self._gesture_status = "GESTURE ERROR"

        if hasattr(self, "hand_status_label"):
            self.hand_status_label.setText("GESTURE ERROR")

        self.error_occurred.emit(
            "Hand Gesture Controller Error",
            message,
        )

        if hasattr(self, "hand_control_button"):

            self.hand_control_button.blockSignals(True)
            self.hand_control_button.setChecked(False)
            self.hand_control_button.blockSignals(False)

        # The worker is already exiting after its exception.
        # Request interruption without starting another blocking wait.
        worker = self._gesture_worker

        if worker is not None and worker.isRunning():
            worker.requestInterruption()



    def stop_hand_gesture_control(self):
        """Stop the worker and safely release the webcam."""

        worker = self._gesture_worker

        if worker is not None:

            if worker.isRunning():

                stopped = worker.stop(5000)

                if not stopped:
                    # Never destroy a running QThread.
                    # Wait until it has actually terminated.
                    worker.wait()

            self._gesture_worker = None
            worker.deleteLater()

        self._gesture_zoom_previous = None

        if self._gesture_error_state:
            status = "GESTURE ERROR"
        else:
            status = "CAMERA OFF"

        self._gesture_status = status

        if hasattr(self, "hand_status_label"):
            self.hand_status_label.setText(status)

        if hasattr(self, "hand_control_button"):

            self.hand_control_button.blockSignals(True)
            self.hand_control_button.setChecked(False)
            self.hand_control_button.setText("HAND CONTROL")
            self.hand_control_button.blockSignals(False)

    def _on_vtk_mouse_press(self, _interactor, _event):
        """Suspend gesture rotation while the user controls the mouse."""

        self._vtk_mouse_interaction_active = True

        # Discard the old gesture reference. The next gesture frame
        # after mouse release will capture the updated camera.
        self._gesture_rotation_anchor = None
        self._gesture_rotation_camera_state = None

    def _on_vtk_mouse_release(self, _interactor, _event):
        """Allow gesture rotation to resume after mouse interaction."""

        self._vtk_mouse_interaction_active = False

        # Force a fresh camera reference on the next rotation frame.
        self._gesture_rotation_anchor = None
        self._gesture_rotation_camera_state = None

    def _apply_hand_gesture(self, data):
        """
        Apply mutually exclusive hand gesture controls.

        All VTK operations execute in the GUI thread.
        Mouse interaction has priority over gesture rotation.
        """

        if not self._analysis_active or not self._vtk_ready:
            return

        if self.renderer is None:
            return

        mode = data.get("mode")

        # --------------------------------------------------
        # EXPLODED VIEW
        # --------------------------------------------------

        explosion = data.get("explosion")

        if explosion is not None:
            self._gesture_zoom_previous = None
            self._gesture_rotation_anchor = None
            self._gesture_rotation_camera_state = None

            if not self._actor_mapping_valid:
                return

            now = perf_counter()

            if (
                now - self._gesture_last_explosion_update
                < self._gesture_explosion_interval
            ):
                return

            self._gesture_last_explosion_update = now

            target = max(
                0.0,
                min(100.0, float(explosion) * 100.0),
            )

            current = self.explosion_slider.value()

            new_value = int(round(
                current + (target - current) * 0.45
            ))

            if mode in ("single_hand_open", "single_hand_fist"):
                new_value = int(round(target))

            if new_value != current:
                self.explosion_slider.setValue(new_value)

            return

        # --------------------------------------------------
        # CAMERA ZOOM
        # --------------------------------------------------

        if data.get("zoom_active", False):

            self._gesture_rotation_anchor = None
            self._gesture_rotation_camera_state = None

            ratio = data.get("zoom_ratio")

            if ratio is None:
                return

            ratio = max(0.0, min(2.5, float(ratio)))

            if self._gesture_zoom_previous is None:
                self._gesture_zoom_previous = ratio
                return

            previous = self._gesture_zoom_previous
            self._gesture_zoom_previous = ratio

            delta = ratio - previous

            # Increasing thumb-index separation zooms IN.
            # Decreasing separation zooms OUT.
            factor = 1.0 + (
                delta * self._gesture_zoom_sensitivity
            )

            factor = max(0.94, min(1.06, factor))

            camera = self.renderer.GetActiveCamera()
            camera.Dolly(factor)

            self.renderer.ResetCameraClippingRange()
            self._render()
            return

        self._gesture_zoom_previous = None

        # --------------------------------------------------
        # INDEX-FINGER ROTATION
        # --------------------------------------------------

        if data.get("rotation_active", False):

            if self._vtk_mouse_interaction_active:
                return

            finger_x = data.get("finger_x")
            finger_y = data.get("finger_y")

            if finger_x is None or finger_y is None:
                return

            finger_x = float(finger_x)
            finger_y = float(finger_y)

            camera = self.renderer.GetActiveCamera()

            # Capture the camera only once per continuous gesture.
            if self._gesture_rotation_camera_state is None:

                self._gesture_rotation_camera_state = {
                    "position": camera.GetPosition(),
                    "focal_point": camera.GetFocalPoint(),
                    "view_up": camera.GetViewUp(),
                }

                # Fixed screen-center reference.
                self._gesture_rotation_anchor = (0.5, 0.5)

            base = self._gesture_rotation_camera_state

            # Reconstruct the gesture-start camera so the fingertip
            # position maps consistently to the same screen reference.
            camera.SetPosition(*base["position"])
            camera.SetFocalPoint(*base["focal_point"])
            camera.SetViewUp(*base["view_up"])

            dx = finger_x - self._gesture_rotation_anchor[0]
            dy = finger_y - self._gesture_rotation_anchor[1]

            horizontal_angle = (
                dx * self._gesture_rotation_sensitivity
            )

            vertical_angle = (
                -dy * self._gesture_rotation_sensitivity
            )

            camera.Azimuth(horizontal_angle)
            camera.Elevation(vertical_angle)
            camera.OrthogonalizeViewUp()

            self.renderer.ResetCameraClippingRange()
            self._render()
            return

        # --------------------------------------------------
        # NO ACTIVE GESTURE
        # --------------------------------------------------

        self._gesture_rotation_anchor = None
        self._gesture_rotation_camera_state = None

    def _apply_explosion(self, value):

        """
        Apply hierarchical matrix-based exploded view.

        0%   = Original assembled engine.
        100% = Maximum axial and radial separation.
        """

        value = max(0, min(100, int(value)))

        self._explosion_amount = value
        self.explosion_value_label.setText(f"{value}%")

        if not self._vtk_ready:
            return

        if not self._actor_mapping_valid:
            return

        actor_count = len(self._actors)

        arrays = (
            self._actor_base_matrices,
            self._actor_geometry_transforms,
            self._actor_geometry_filters,
            self._actor_explosion_scales,
            self._actor_explosion_axial_vectors,
            self._actor_explosion_radial_vectors,
            self._actor_explosion_axial_scales,
            self._actor_explosion_radial_scales,
            self._actor_node_ids,
        )

        if any(len(array) != actor_count for array in arrays):
            print(
                "[EXPLODED VIEW] ERROR: Inconsistent component arrays.",
                flush=True
            )
            return

        # Slightly nonlinear slider response.
        amount = (value / 100.0) ** 0.90

        maximum_offset = self._model_diagonal * 0.30 * amount

        for index, actor in enumerate(self._actors):

            node_id = self._actor_node_ids[index]

            if node_id in self.FIXED_COMPONENTS:
                distance = 0.0
            else:
                distance = (
                    maximum_offset
                    * self._actor_explosion_scales[index]
                )

            axial_direction = (
                self._actor_explosion_axial_vectors[index]
            )

            radial_direction = (
                self._actor_explosion_radial_vectors[index]
            )

            axial_scale = (
                self._actor_explosion_axial_scales[index]
            )

            radial_scale = (
                self._actor_explosion_radial_scales[index]
            )

            # ---------------------------------------------------------
            # AXIAL TRANSLATION MATRIX
            # ---------------------------------------------------------

            axial_matrix = vtkMatrix4x4()
            axial_matrix.Identity()

            axial_matrix.SetElement(
                0, 3,
                axial_direction[0] * distance * axial_scale
            )

            # ---------------------------------------------------------
            # RADIAL TRANSLATION MATRIX
            # ---------------------------------------------------------

            radial_matrix = vtkMatrix4x4()
            radial_matrix.Identity()

            radial_matrix.SetElement(
                1, 3,
                radial_direction[1] * distance * radial_scale
            )

            radial_matrix.SetElement(
                2, 3,
                radial_direction[2] * distance * radial_scale
            )

            # ---------------------------------------------------------
            # COMPOSE MATRICES
            # ---------------------------------------------------------

            component_matrix = vtkMatrix4x4()

            vtkMatrix4x4.Multiply4x4(
                axial_matrix,
                radial_matrix,
                component_matrix
            )

            final_matrix = vtkMatrix4x4()

            vtkMatrix4x4.Multiply4x4(
                component_matrix,
                self._actor_base_matrices[index],
                final_matrix
            )

            # ---------------------------------------------------------
            # UPDATE ORIGINAL COMPONENT GEOMETRY
            # ---------------------------------------------------------

            geometry_transform = (
                self._actor_geometry_transforms[index]
            )

            geometry_filter = (
                self._actor_geometry_filters[index]
            )

            geometry_transform.SetMatrix(final_matrix)

            geometry_filter.Update()

            actor.Modified()

        self._render()

        if value in (0, 100):
            print(
                f"[EXPLODED VIEW] Matrix separation applied: "
                f"{value}% | {actor_count} components.",
                flush=True
            )

    # -----------------------------------------------------------------
    # X-RAY MODE
    # -----------------------------------------------------------------

    def set_xray_mode(self, enabled):

        self._xray_enabled = bool(enabled)

        if not self._vtk_ready:
            return

        self._apply_xray_properties()
        self._render()

    def _set_xray_state(self, enabled):

        self._xray_enabled = bool(enabled)

        self.xray_button.blockSignals(True)
        self.xray_button.setChecked(self._xray_enabled)
        self.xray_button.blockSignals(False)

        self._apply_xray_properties()

    def _apply_xray_properties(self):

        if not self._vtk_ready:
            return

        for actor_index, actor in enumerate(self._actors):

            node_id = self._actor_node_ids[actor_index]

            if node_id not in self.XRAY_COMPONENTS:
                continue

            prop = actor.GetProperty()

            if self._xray_enabled:
                prop.SetOpacity(0.15)
                prop.SetSpecular(0.08)
                prop.SetAmbient(0.35)
            else:
                prop.SetOpacity(
                    self._actor_base_opacities[actor_index]
                )
                prop.SetSpecular(
                    self._actor_base_specular[actor_index]
                )
                prop.SetAmbient(
                    self._actor_base_ambient[actor_index]
                )

    # -----------------------------------------------------------------
    # LP AND HP SPOOL ANIMATION
    # -----------------------------------------------------------------

    def _animate_engine(self):
        """Animate LP and HP shafts using predicted RUL."""

        if (
            not self._analysis_active
            or self._predicted_rul is None
            or not self._vtk_ready
            or not self._actor_mapping_valid
        ):
            return

        now = perf_counter()

        if self._last_animation_time is None:
            self._last_animation_time = now
            return

        delta_time = min(
            max(now - self._last_animation_time, 0.0),
            0.1,
        )

        self._last_animation_time = now

        # Smooth speed transitions.
        smoothing = min(1.0, delta_time * 4.0)

        self._lp_speed += (
            self._lp_target_speed - self._lp_speed
        ) * smoothing

        self._hp_speed += (
            self._hp_target_speed - self._hp_speed
        ) * smoothing

        # Update both shaft angles.
        self._lp_angle = (
            self._lp_angle + self._lp_speed * delta_time
        ) % 360.0

        self._hp_angle = (
            self._hp_angle + self._hp_speed * delta_time
        ) % 360.0

        # Apply the new rotations to the VTK actors.
        self._apply_spool_rotations()

        # Display the updated frame.
        self._render()

    def _apply_spool_rotations(self):

        for actor_index, actor in enumerate(self._actors):

            node_id = self._actor_node_ids[actor_index]

            base = self._actor_orientations[actor_index]

            if node_id in self.LP_SPOOL_COMPONENTS:

                actor.SetOrigin(*self._shaft_axis_pivot)

                actor.SetOrientation(
                    base[0] + self._lp_angle,
                    base[1],
                    base[2],
                )

            elif node_id in self.HP_SPOOL_COMPONENTS:

                actor.SetOrigin(*self._shaft_axis_pivot)

                actor.SetOrientation(
                    base[0] + self._hp_angle,
                    base[1],
                    base[2],
                )

    def _restore_actor_rotations(self):

        for index, actor in enumerate(self._actors):

            actor.SetOrigin(*self._actor_origins[index])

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
        """Restore camera parameters without changing model state."""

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
        """
        Reset only the camera.

        Intentionally does not modify:
            - exploded-view slider
            - component positions
            - X-ray state
            - component colours
            - spool animation angles
        """

        self._restore_camera()

    # -----------------------------------------------------------------
    # DISPLAY
    # -----------------------------------------------------------------

    def _set_viewport_model_style(self, model_visible):
        """Switch the viewport between transparent and loaded-model states."""

        if model_visible:
            self.viewport_frame.setAttribute(
                Qt.WidgetAttribute.WA_TranslucentBackground,
                False,
            )
            self.viewport_frame.setAttribute(
                Qt.WidgetAttribute.WA_NoSystemBackground,
                False,
            )
            self.viewport_frame.setStyleSheet(
                "QFrame#engine3DViewport{"
                "background:#061426;"
                "border:0;"
                "border-radius:20px;"
                "}"
            )
        else:
            self.viewport_frame.setAttribute(
                Qt.WidgetAttribute.WA_TranslucentBackground,
                True,
            )
            self.viewport_frame.setAttribute(
                Qt.WidgetAttribute.WA_NoSystemBackground,
                True,
            )
            self.viewport_frame.setStyleSheet(
                "QFrame#engine3DViewport{"
                "background:transparent;"
                "border:0;"
                "border-radius:20px;"
                "}"
            )

        self.viewport_frame.setAutoFillBackground(False)
        self.viewport_frame.update()

    def _show_loaded_model(self):

        if not self._analysis_active:
            return

        if not self._vtk_ready:
            return

        self.placeholder.hide()

        self._set_viewport_model_style(True)
        self.vtk_widget.show()
        self.toolbar.show()

        health_description = ""

        if self._health_score_source == "sensor_stability_proxy":
            health_description = "  ·  STABILITY PROXY"
        elif self._health_score_source == "health_score":
            health_description = "  ·  HEALTH SCORE"
        else:
            health_description = "  ·  HEALTH UNAVAILABLE"

        self.model_status_label.setText(
            f"{self._engine_context_text}"
            f"  ·  {self._condition_level}"
            f"{health_description}"
            f"  ·  MODEL READY"
        )

        if self._predicted_rul is not None:
            self._last_animation_time = None
            self.animation_timer.start()
        else:
            self.animation_timer.stop()

        self._render()

    def _render(self):

        if self.vtk_widget is None:
            return

        if self.renderer is None:
            return

        render_window = self.vtk_widget.GetRenderWindow()

        if render_window is None:
            return

        self.renderer.ResetCameraClippingRange()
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

        self._set_viewport_model_style(False)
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

            if math.isfinite(number):
                return number

            return None

        except (TypeError, ValueError):
            return None

    @property
    def is_vtk_ready(self):
        return self._vtk_ready

    @property
    def initialization_error(self):
        return self._initialization_error

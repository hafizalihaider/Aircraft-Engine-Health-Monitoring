import math
import sys
import time
import tkinter as tk
from pathlib import Path

if sys.platform != "win32":
    raise RuntimeError("TurbofanViewer currently supports Windows only.")

from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
from vtkmodules.vtkCommonMath import vtkMatrix4x4
from vtkmodules.vtkCommonTransforms import vtkTransform
from vtkmodules.vtkFiltersGeneral import vtkTransformPolyDataFilter
from vtkmodules.vtkIOImport import vtkGLTFImporter
from vtkmodules.vtkRenderingCore import vtkRenderer, vtkRenderWindowInteractor
from vtkmodules.vtkRenderingOpenGL2 import vtkWin32OpenGLRenderWindow


class TurbofanViewer(tk.Frame):
    BG = "#11191f"
    PANEL = "#202d35"
    TEXT = "#e8eef1"
    MUTED = "#9aa9b2"
    CYAN = "#36d7d9"
    GREEN = "#49d66b"
    YELLOW = "#f2b84b"

    def __init__(self, master, model_path, **kwargs):
        super().__init__(master, bg=self.BG, **kwargs)
        self.model_path = Path(model_path).resolve()
        if not self.model_path.is_file():
            raise FileNotFoundError(self.model_path)

        self.initialized = False
        self.closing = False
        self.animation_running = False
        self.animation_job = None
        self.last_tick = None
        self.rotation_angle = 0.0
        self.rpm = 300
        self.explode_percent = 0
        self.actor_records = []
        self.fan_records = []
        self.model_center = (0.0, 0.0, 0.0)
        self.fan_center = (0.0, 0.0, 0.0)
        self.rotation_axis = (1.0, 0.0, 0.0)
        self.explode_distance = 0.0

        self._build_controls()
        self._build_viewport()
        self._load_model()

    def _build_controls(self):
        controls = tk.Frame(self, bg=self.PANEL)
        controls.pack(fill="x", padx=6, pady=6)

        actions = tk.Frame(controls, bg=self.PANEL)
        actions.pack(fill="x", padx=8, pady=(7, 2))
        tk.Label(
            actions, text="3D ENGINE INSPECTION", bg=self.PANEL,
            fg=self.TEXT, font=("Segoe UI", 9, "bold")
        ).pack(side="left")

        self.start_button = tk.Button(
            actions, text="▶ START", command=self.start_animation,
            bg=self.GREEN, fg="#101820", activebackground="#70e58a",
            relief="flat", font=("Segoe UI", 8, "bold"),
            padx=10, pady=5, cursor="hand2"
        )
        self.start_button.pack(side="right", padx=(5, 0))

        self.pause_button = tk.Button(
            actions, text="Ⅱ PAUSE", command=self.pause_animation,
            bg="#354650", fg=self.TEXT, activebackground="#49616d",
            relief="flat", font=("Segoe UI", 8, "bold"),
            padx=10, pady=5, cursor="hand2"
        )
        self.pause_button.pack(side="right", padx=5)

        self.reset_camera_button = tk.Button(
            actions, text="RESET CAMERA", command=self.reset_camera,
            bg="#354650", fg=self.TEXT, activebackground="#49616d",
            relief="flat", font=("Segoe UI", 8, "bold"),
            padx=9, pady=5, cursor="hand2"
        )
        self.reset_camera_button.pack(side="right", padx=5)

        rpm_row = tk.Frame(controls, bg=self.PANEL)
        rpm_row.pack(fill="x", padx=8, pady=(4, 0))
        tk.Label(
            rpm_row, text="VISUAL FAN SPEED", bg=self.PANEL,
            fg=self.MUTED, font=("Segoe UI", 8, "bold")
        ).pack(side="left")

        self.rpm_value_label = tk.Label(
            rpm_row, text="300 RPM", bg=self.PANEL,
            fg=self.CYAN, font=("Segoe UI", 9, "bold")
        )
        self.rpm_value_label.pack(side="right")

        self.rpm_scale = tk.Scale(
            controls, from_=3, to=600, orient="horizontal",
            showvalue=False, resolution=1, command=self._on_rpm_change,
            bg=self.PANEL, fg=self.TEXT, troughcolor="#354650",
            activebackground=self.CYAN, highlightthickness=0,
            bd=0, sliderrelief="flat"
        )
        self.rpm_scale.set(self.rpm)
        self.rpm_scale.pack(fill="x", padx=8, pady=(0, 2))

        tk.Label(
            controls,
            text="Visual animation speed only — not measured C-MAPSS engine RPM",
            bg=self.PANEL, fg=self.MUTED, font=("Segoe UI", 7)
        ).pack(anchor="w", padx=9, pady=(0, 4))

        explode_row = tk.Frame(controls, bg=self.PANEL)
        explode_row.pack(fill="x", padx=8, pady=(2, 0))
        tk.Label(
            explode_row, text="EXPLODED VIEW", bg=self.PANEL,
            fg=self.MUTED, font=("Segoe UI", 8, "bold")
        ).pack(side="left")

        self.explode_value_label = tk.Label(
            explode_row, text="0%", bg=self.PANEL,
            fg=self.CYAN, font=("Segoe UI", 9, "bold")
        )
        self.explode_value_label.pack(side="right")

        self.explode_scale = tk.Scale(
            controls, from_=0, to=100, orient="horizontal",
            showvalue=False, resolution=1, command=self._on_explode_change,
            bg=self.PANEL, fg=self.TEXT, troughcolor="#354650",
            activebackground=self.CYAN, highlightthickness=0,
            bd=0, sliderrelief="flat"
        )
        self.explode_scale.set(0)
        self.explode_scale.pack(fill="x", padx=8, pady=(0, 2))

        bottom = tk.Frame(controls, bg=self.PANEL)
        bottom.pack(fill="x", padx=8, pady=(1, 7))
        self.assemble_button = tk.Button(
            bottom, text="ASSEMBLE ENGINE", command=self.assemble_engine,
            bg="#354650", fg=self.TEXT, activebackground="#49616d",
            relief="flat", font=("Segoe UI", 8, "bold"),
            padx=10, pady=5, cursor="hand2"
        )
        self.assemble_button.pack(side="left")

        self.status_label = tk.Label(
            bottom, text="Loading model...", bg=self.PANEL,
            fg=self.MUTED, font=("Segoe UI", 7), anchor="e"
        )
        self.status_label.pack(side="right", fill="x", expand=True, padx=(8, 0))

    def _build_viewport(self):
        self.viewport = tk.Frame(
            self, bg=self.BG, highlightthickness=1,
            highlightbackground="#354650"
        )
        self.viewport.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.viewport.update_idletasks()

        self.renderer = vtkRenderer()
        self.renderer.SetBackground(0.055, 0.085, 0.11)

        self.render_window = vtkWin32OpenGLRenderWindow()
        self.render_window.SetParentInfo(str(self.viewport.winfo_id()))
        self.render_window.AddRenderer(self.renderer)

        self.interactor = vtkRenderWindowInteractor()
        self.interactor.SetRenderWindow(self.render_window)
        self.interactor.SetInteractorStyle(vtkInteractorStyleTrackballCamera())
        self.viewport.bind("<Configure>", self._on_resize)

    def _load_model(self):
        self.importer = vtkGLTFImporter()
        self.importer.SetFileName(str(self.model_path))
        self.importer.SetRenderWindow(self.render_window)

        success = self.importer.Update()
        imported = self.importer.GetImportedActors()
        if not success or imported is None or imported.GetNumberOfItems() == 0:
            raise RuntimeError("VTK could not import the turbofan GLB model.")

        actor_count = imported.GetNumberOfItems()
        hierarchy = self.importer.GetSceneHierarchy()
        if hierarchy is None:
            raise RuntimeError("VTK did not provide the GLB scene hierarchy.")

        # VTK stores each imported actor's exact collection index in the
        # hierarchy as the "flat_actor_id" attribute. This avoids guessing
        # that actor order matches the GLB node order.
        actor_names = {}
        for node_id in hierarchy.GetChildNodes(hierarchy.GetRootNode(), True):
            raw_index = hierarchy.GetAttributeOrDefault(node_id, "flat_actor_id", "-1")
            try:
                actor_index = int(raw_index)
            except (TypeError, ValueError):
                continue
            if actor_index < 0:
                continue
            name = hierarchy.GetAttributeOrDefault(
                node_id, "label", hierarchy.GetNodeName(node_id)
            )
            actor_names[actor_index] = str(name)

        expected_indices = set(range(actor_count))
        if set(actor_names) != expected_indices:
            raise RuntimeError(
                "VTK scene hierarchy could not map every actor safely: "
                f"mapped {len(actor_names)} of {actor_count} actors. "
                "No component motion was applied."
            )

        imported.InitTraversal()
        actors = []
        for _ in range(actor_count):
            actor = imported.GetNextActor()
            if actor is None:
                raise RuntimeError("VTK returned an incomplete actor collection.")
            actors.append(actor)

        bounds_list = []
        for actor_index, actor in enumerate(actors):
            name = actor_names[actor_index]
            actor.SetObjectName(name)
            bounds = actor.GetBounds()
            if not bounds or len(bounds) != 6 or not all(math.isfinite(v) for v in bounds):
                raise RuntimeError(f"Invalid geometry bounds for GLB component: {name}")

            center = (
                (bounds[0] + bounds[1]) / 2,
                (bounds[2] + bounds[3]) / 2,
                (bounds[4] + bounds[5]) / 2
            )
            # GLTF-imported actors may carry their node transform in a user
            # matrix. SetPosition() alone can then fail to produce the expected
            # visible displacement. Bake the complete original actor matrix
            # into a polydata transform filter and animate that filter instead.
            mapper = actor.GetMapper()
            polydata = mapper.GetInput() if mapper is not None else None
            if polydata is None:
                raise RuntimeError(f"No polygonal mapper input for GLB component: {name}")

            base_matrix = vtkMatrix4x4()
            base_matrix.DeepCopy(actor.GetMatrix())

            geometry_transform = vtkTransform()
            geometry_filter = vtkTransformPolyDataFilter()
            geometry_filter.SetInputData(polydata)
            geometry_filter.SetTransform(geometry_transform)
            geometry_filter.Update()
            mapper.SetInputConnection(geometry_filter.GetOutputPort())

            # Geometry is now in model/world coordinates. Reset the actor
            # transform so the filter owns component translation while actor
            # rotation remains available for the fan animation.
            actor.SetUserMatrix(None)
            actor.SetPosition(0.0, 0.0, 0.0)
            actor.SetOrigin(0.0, 0.0, 0.0)
            actor.SetOrientation(0.0, 0.0, 0.0)
            actor.SetScale(1.0, 1.0, 1.0)

            record = {
                "actor": actor,
                "name": name,
                "center": center,
                "bounds": tuple(bounds),
                "base_matrix": base_matrix,
                "geometry_transform": geometry_transform,
                "geometry_filter": geometry_filter,
                "base_orientation": (0.0, 0.0, 0.0),
                "explode_vector": (0.0, 0.0, 0.0),
                "index": actor_index
            }
            self.actor_records.append(record)
            bounds_list.append(bounds)

        model_bounds = (
            min(b[0] for b in bounds_list), max(b[1] for b in bounds_list),
            min(b[2] for b in bounds_list), max(b[3] for b in bounds_list),
            min(b[4] for b in bounds_list), max(b[5] for b in bounds_list)
        )
        self.model_center = (
            (model_bounds[0] + model_bounds[1]) / 2,
            (model_bounds[2] + model_bounds[3]) / 2,
            (model_bounds[4] + model_bounds[5]) / 2
        )
        extents = (
            model_bounds[1] - model_bounds[0],
            model_bounds[3] - model_bounds[2],
            model_bounds[5] - model_bounds[4]
        )
        self.explode_distance = math.sqrt(sum(v * v for v in extents)) * 0.22

        # The visible fan rotor group in this model is the spinner, fan disk,
        # and 24 fan blades. Stators, cases, and guide vanes are excluded.
        for record in self.actor_records:
            name = record["name"].strip().lower()
            if name == "spinner" or name == "fan disk" or name.startswith("fan blade "):
                self.fan_records.append(record)

        if len(self.fan_records) != 26:
            raise RuntimeError(
                "Expected 26 fan rotating components (spinner, disk, 24 blades), "
                f"but mapped {len(self.fan_records)}. Fan animation is disabled."
            )

        disk_record = next(r for r in self.fan_records if r["name"].lower() == "fan disk")
        self.fan_center = disk_record["center"]
        disk_bounds = disk_record["bounds"]
        disk_extents = (
            disk_bounds[1] - disk_bounds[0],
            disk_bounds[3] - disk_bounds[2],
            disk_bounds[5] - disk_bounds[4]
        )
        axis_index = min(range(3), key=lambda i: disk_extents[i])
        axis = [0.0, 0.0, 0.0]
        axis[axis_index] = 1.0
        self.rotation_axis = tuple(axis)

        self.status_label.config(
            text=f"{len(self.actor_records)} parts | {len(self.fan_records)} fan rotor parts mapped",
            fg=self.GREEN
        )
        print(f"GLB mesh nodes mapped to VTK actors: {len(self.actor_records)}")
        print("Fan rotor group:", ", ".join(r["name"] for r in self.fan_records))

        self.renderer.ResetCamera()
        self.after_idle(self._initialize_viewer)

    def _initialize_viewer(self):
        if self.closing or not self.winfo_exists():
            return
        self.update_idletasks()
        width = max(self.viewport.winfo_width(), 400)
        height = max(self.viewport.winfo_height(), 250)
        self.render_window.SetSize(width, height)
        self.interactor.Initialize()
        self.renderer.ResetCamera()
        self.render_window.Render()
        self.initialized = True

    def _on_resize(self, event):
        if self.initialized and not self.closing and event.width > 1 and event.height > 1:
            self.render_window.SetSize(event.width, event.height)
            self.render_window.Render()

    def _render(self):
        if self.initialized and not self.closing:
            self.render_window.Render()

    def _on_rpm_change(self, value):
        self.rpm = max(3, min(600, int(float(value))))
        self.rpm_value_label.config(text=f"{self.rpm} RPM")
        if self.animation_running:
            self.status_label.config(
                text=f"Fan animation running | visual setting {self.rpm} RPM",
                fg=self.GREEN
            )

    def _on_explode_change(self, value):
        self.explode_percent = max(0, min(100, int(float(value))))
        self.explode_value_label.config(text=f"{self.explode_percent}%")
        self._apply_explosion()

    def _apply_explosion(self):
        if not self.actor_records:
            return

        fraction = self.explode_percent / 100.0
        for record in self.actor_records:
            center = record["center"]
            vector = tuple(center[i] - self.model_center[i] for i in range(3))
            magnitude = math.sqrt(sum(component * component for component in vector))

            if magnitude > 1e-8:
                direction = tuple(component / magnitude for component in vector)
            else:
                # Give centerline parts a deterministic axial separation.
                sign = -1.0 if record["index"] % 2 else 1.0
                direction = tuple(sign * component for component in self.rotation_axis)

            offset = tuple(component * self.explode_distance * fraction for component in direction)
            record["explode_vector"] = offset

            # Apply a world-space translation AFTER the original GLB node
            # transform. This avoids relying on vtkActor.SetPosition(), which
            # may not move actors imported with a GLTF user matrix.
            translation = vtkMatrix4x4()
            translation.Identity()
            translation.SetElement(0, 3, offset[0])
            translation.SetElement(1, 3, offset[1])
            translation.SetElement(2, 3, offset[2])

            final_matrix = vtkMatrix4x4()
            vtkMatrix4x4.Multiply4x4(
                translation, record["base_matrix"], final_matrix
            )
            record["geometry_transform"].SetMatrix(final_matrix)
            record["geometry_filter"].Update()
            record["actor"].Modified()

        self._apply_fan_rotation(render=False)
        self._render()

    def assemble_engine(self):
        self.pause_animation()
        self.explode_scale.set(0)
        self.explode_percent = 0
        self.explode_value_label.config(text="0%")
        self._apply_explosion()
        self.status_label.config(text="Illustrative exploded view reset", fg=self.GREEN)

    def start_animation(self):
        if not self.fan_records:
            self.status_label.config(text="Fan rotor components were not mapped", fg=self.YELLOW)
            return
        if self.animation_running:
            return
        self.animation_running = True
        self.last_tick = time.perf_counter()
        self.status_label.config(
            text=f"Fan animation running | visual setting {self.rpm} RPM",
            fg=self.GREEN
        )
        self._schedule_animation()

    def pause_animation(self):
        self.animation_running = False
        self.last_tick = None
        if self.animation_job is not None:
            try:
                self.after_cancel(self.animation_job)
            except tk.TclError:
                pass
            self.animation_job = None
        if not self.closing and hasattr(self, "status_label"):
            self.status_label.config(text="Fan animation paused", fg=self.MUTED)

    def _schedule_animation(self):
        if self.animation_running and not self.closing:
            self.animation_job = self.after(33, self._animation_tick)

    def _animation_tick(self):
        self.animation_job = None
        if not self.animation_running or self.closing:
            return
        now = time.perf_counter()
        elapsed = max(0.0, min(now - (self.last_tick or now), 0.1))
        self.last_tick = now
        self.rotation_angle = (self.rotation_angle + self.rpm * 6.0 * elapsed) % 360.0
        self._apply_fan_rotation()
        self._schedule_animation()

    def _apply_fan_rotation(self, render=True):
        if not self.fan_records:
            return

        fan_offsets = [r["explode_vector"] for r in self.fan_records]
        average_offset = tuple(
            sum(offset[i] for offset in fan_offsets) / len(fan_offsets)
            for i in range(3)
        )
        pivot = tuple(self.fan_center[i] + average_offset[i] for i in range(3))

        for record in self.fan_records:
            actor = record["actor"]
            actor.SetOrigin(*pivot)
            actor.SetOrientation(*record["base_orientation"])
            if self.rotation_angle:
                actor.RotateWXYZ(self.rotation_angle, *self.rotation_axis)

        if render:
            self._render()

    def reset_camera(self):
        if self.initialized and not self.closing:
            self.renderer.ResetCamera()
            self._render()

    def close(self):
        if self.closing:
            return
        self.pause_animation()
        self.closing = True
        if self.initialized:
            self.render_window.Finalize()
            self.initialized = False

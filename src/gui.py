
import sys
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.turbofan_viewer import TurbofanViewer
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from main import get_engine_catalog, predict_engine, get_prediction_history

class AircraftHealthMonitorGUI:
    BG = "#172229"
    PANEL = "#202d35"
    PANEL_DARK = "#11191f"
    BORDER = "#3b4d57"
    TEXT = "#e8eef1"
    MUTED = "#9aa9b2"
    CYAN = "#36d7d9"
    GREEN = "#49d66b"
    YELLOW = "#f2b84b"
    RED = "#ef6257"
    BLUE = "#57a6e6"
    SEVERE = "#b83b45"
    ORANGE = "#f28c45"

    STATUS_COLORS = {
        "Critical": RED,
        "Severe Warning": SEVERE,
        "Warning": ORANGE,
        "Caution": YELLOW,
        "Normal": GREEN
    }

    def __init__(self, root):
        self.root = root
        self.root.title("AERIS — Aircraft Engine Health Monitoring")
        self.root.geometry("1500x900")
        self.root.minsize(1200, 760)
        self.root.configure(bg=self.BG)

        self.viewer = None
        self.current_sensor_history = []

        self.setup_style()

        self.engine_catalog = get_engine_catalog()
        self.engine_options = {
            f"Engine {i:03d} | {subset} / Unit {unit_id}": (subset, unit_id)
            for i, (subset, unit_id) in enumerate(self.engine_catalog, start=1)
        }

        self.build_interface()
        self.root.protocol("WM_DELETE_WINDOW", self.close_application)

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "TCombobox",
            fieldbackground=self.PANEL_DARK,
            background=self.PANEL_DARK,
            foreground=self.TEXT,
            arrowcolor=self.CYAN,
            bordercolor=self.BORDER,
            lightcolor=self.BORDER,
            darkcolor=self.BORDER,
            borderwidth=0,
            padding=6
        )

        style.map(
            "TCombobox",
            fieldbackground=[("readonly", self.PANEL_DARK)],
            foreground=[("readonly", self.TEXT)],
            background=[("readonly", self.PANEL_DARK), ("active", self.BORDER)]
        )

        self.root.option_add("*TCombobox*Listbox.background", self.PANEL_DARK)
        self.root.option_add("*TCombobox*Listbox.foreground", self.TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", self.CYAN)
        self.root.option_add("*TCombobox*Listbox.selectForeground", self.PANEL_DARK)

        style.configure(
            "Treeview",
            background=self.PANEL_DARK,
            foreground=self.TEXT,
            fieldbackground=self.PANEL_DARK,
            borderwidth=0,
            rowheight=27
        )

        style.configure(
            "Treeview.Heading",
            background=self.PANEL,
            foreground=self.TEXT,
            font=("Segoe UI", 8, "bold"),
            borderwidth=0
        )

    def panel(self, parent, title=None):
        frame = tk.Frame(
            parent,
            bg=self.PANEL,
            highlightbackground=self.BORDER,
            highlightthickness=1
        )

        if title:
            tk.Label(
                frame,
                text=title,
                bg=self.PANEL,
                fg=self.TEXT,
                font=("Segoe UI", 9, "bold")
            ).pack(anchor="w", padx=12, pady=(8, 5))

        return frame

    def build_interface(self):
        self.build_header()

        main = tk.Frame(self.root, bg=self.BG)
        main.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        main.grid_rowconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=0)
        main.grid_columnconfigure(0, weight=5)
        main.grid_columnconfigure(1, weight=4)
        main.grid_columnconfigure(2, weight=4)

        self.build_engine_panel(main)
        self.build_health_panel(main)
        self.build_alert_panel(main)

        bottom = tk.Frame(main, bg=self.BG)
        bottom.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))

        bottom.grid_columnconfigure(0, weight=4)
        bottom.grid_columnconfigure(1, weight=5)
        bottom.grid_columnconfigure(2, weight=4)

        self.build_maintenance_panel(bottom)
        self.build_sensor_panel(bottom)
        self.build_console_panel(bottom)

    def build_header(self):
        header = tk.Frame(self.root, bg=self.PANEL_DARK, height=58)
        header.pack(fill="x")
        header.pack_propagate(False)

        left = tk.Frame(header, bg=self.PANEL_DARK)
        left.pack(side="left", padx=14)

        tk.Label(
            left,
            text="✈",
            bg=self.PANEL_DARK,
            fg=self.CYAN,
            font=("Segoe UI Symbol", 24)
        ).pack(side="left")

        tk.Label(
            left,
            text="AERIS",
            bg=self.PANEL_DARK,
            fg=self.TEXT,
            font=("Segoe UI", 18, "bold")
        ).pack(side="left", padx=(8, 4))

        tk.Label(
            left,
            text="AERO-DIAGNOSTICS",
            bg=self.PANEL_DARK,
            fg=self.MUTED,
            font=("Segoe UI", 10)
        ).pack(side="left")

        right = tk.Frame(header, bg=self.PANEL_DARK)
        right.pack(side="right", padx=15)

        self.header_target = tk.Label(
            right,
            text="TARGET: ENGINE 001",
            bg=self.PANEL_DARK,
            fg=self.TEXT,
            font=("Segoe UI", 9)
        )
        self.header_target.pack(side="left", padx=12)

        tk.Label(
            right,
            text="|",
            bg=self.PANEL_DARK,
            fg=self.BORDER
        ).pack(side="left")

        tk.Label(
            right,
            text="DATA SOURCE: LOCAL C-MAPSS",
            bg=self.PANEL_DARK,
            fg=self.GREEN,
            font=("Segoe UI", 9, "bold")
        ).pack(side="left", padx=12)

        tk.Label(
            right,
            text="|",
            bg=self.PANEL_DARK,
            fg=self.BORDER
        ).pack(side="left")

        tk.Label(
            right,
            text="SYSTEM: OPERATIONAL",
            bg=self.PANEL_DARK,
            fg=self.GREEN,
            font=("Segoe UI", 9, "bold")
        ).pack(side="left", padx=12)

        tk.Button(
            right,
            text="PREDICTION HISTORY",
            command=self.open_prediction_history,
            bg=self.CYAN,
            fg=self.PANEL_DARK,
            activebackground=self.GREEN,
            activeforeground=self.PANEL_DARK,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=5
        ).pack(side="right", padx=(12, 0))

    def build_engine_panel(self, parent):
        panel = self.panel(parent, "ENGINE ANALYSIS / C-MAPSS DATA")
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        top = tk.Frame(panel, bg=self.PANEL)
        top.pack(fill="x", padx=10, pady=(2, 6))

        tk.Label(
            top,
            text="ENGINE SELECTION",
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold")
        ).pack(side="left")

        engine_names = list(self.engine_options)
        self.engine_var = tk.StringVar(value=engine_names[0] if engine_names else "")

        self.engine_selector = ttk.Combobox(
            top,
            textvariable=self.engine_var,
            values=engine_names,
            state="readonly",
            width=27
        )
        self.engine_selector.pack(side="left", padx=7)

        self.analyze_button = tk.Button(
            top,
            text="ANALYZE",
            bg=self.CYAN,
            fg="#0c1519",
            activebackground="#69e5e7",
            relief="flat",
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
            command=self.analyze_engine
        )
        self.analyze_button.pack(side="left")

        self.reset_button = tk.Button(
            top,
            text="RESET",
            bg=self.BORDER,
            fg=self.TEXT,
            activebackground=self.PANEL_DARK,
            relief="flat",
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
            command=self.reset_dashboard
        )
        self.reset_button.pack(side="left", padx=5)

        model_path = PROJECT_DIR / "assets" / "engine" / "turbofan.glb"
        self.viewer = TurbofanViewer(panel, model_path)
        self.viewer.pack(fill="both", expand=True, padx=5, pady=(0, 5))

    def reset_dashboard(self):
        self.current_sensor_history = []

        self.header_target.config(text="TARGET: ENGINE 001")
        self.draw_rul_ring(None)

        self.health_status_label.config(text="SENSOR HISTORY: —")
        self.rul_detail_label.config(text="Awaiting engine analysis")

        self.alert_status.config(text="AWAITING ANALYSIS", fg=self.MUTED)
        self.alert_detail.config(text="Maintenance status will appear after analysis.")

        self.increasing_label.config(text="Increasing sensors: —")
        self.decreasing_label.config(text="Decreasing sensors: —")
        self.stable_label.config(text="Stable sensors: —")

        self.maintenance_text.config(text="Awaiting engine analysis.")

        for label in self.maintenance_steps:
            label.config(text="Awaiting analysis")

        self.telemetry_text.config(state="normal")
        self.telemetry_text.delete("1.0", "end")
        self.telemetry_text.config(state="disabled")

        self.update_sensor_plot([], self.selected_sensor.get())

        self.log("Dashboard reset. Awaiting new analysis.", self.CYAN)

    def build_health_panel(self, parent):
        panel = self.panel(parent, "RUL ASSESSMENT / ENGINE HEALTH")
        panel.grid(row=0, column=1, sticky="nsew", padx=4)

        rul_frame = tk.Frame(panel, bg=self.PANEL)
        rul_frame.pack(fill="both", expand=True, padx=8, pady=8)

        tk.Label(
            rul_frame,
            text="PREDICTED REMAINING USEFUL LIFE",
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold")
        ).pack(pady=(10, 2))

        self.rul_canvas = tk.Canvas(
            rul_frame,
            width=240,
            height=240,
            bg=self.PANEL,
            highlightthickness=0
        )
        self.rul_canvas.pack(pady=5)

        self.draw_rul_ring(None)

        self.health_status_label = tk.Label(
            rul_frame,
            text="SENSOR HISTORY: —",
            bg=self.PANEL,
            fg=self.CYAN,
            font=("Segoe UI", 11, "bold")
        )
        self.health_status_label.pack(pady=(4, 2))

        self.rul_detail_label = tk.Label(
            rul_frame,
            text="Awaiting engine analysis",
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 8)
        )
        self.rul_detail_label.pack()

    def draw_rul_ring(self, rul):
        canvas = self.rul_canvas
        canvas.delete("all")

        center, radius = 120, 82
        box = (
            center - radius,
            center - radius,
            center + radius,
            center + radius
        )

        canvas.create_oval(
            box,
            outline="#33434c",
            width=14
        )

        if rul is not None:
            rul = float(rul)
            percentage = max(0, min(rul, 125)) / 125

            if rul <= 10:
                color = self.RED
            elif rul <= 20:
                color = self.SEVERE
            elif rul <= 40:
                color = self.ORANGE
            elif rul <= 75:
                color = self.YELLOW
            else:
                color = self.GREEN

            canvas.create_arc(
                box,
                start=90,
                extent=-360 * percentage,
                style="arc",
                outline=color,
                width=14
            )

            value_text = f"{rul:.1f}"
        else:
            value_text = "—"

        canvas.create_text(
            center,
            center - 8,
            text=value_text,
            fill=self.TEXT,
            font=("Segoe UI", 25, "bold")
        )

        canvas.create_text(
            center,
            center + 23,
            text="CYCLES RUL",
            fill=self.MUTED,
            font=("Segoe UI", 8, "bold")
        )

    def build_alert_panel(self, parent):
        panel = self.panel(parent, "ACTIVE SYSTEM STATUS")
        panel.grid(row=0, column=2, sticky="nsew", padx=(4, 0))

        status_frame = tk.Frame(panel, bg=self.PANEL_DARK)
        status_frame.pack(fill="x", padx=10, pady=10)

        self.alert_status = tk.Label(
            status_frame,
            text="AWAITING ANALYSIS",
            bg=self.PANEL_DARK,
            fg=self.MUTED,
            font=("Segoe UI", 14, "bold")
        )
        self.alert_status.pack(anchor="w", padx=10, pady=(10, 4))

        self.alert_detail = tk.Label(
            status_frame,
            text="Maintenance status will appear after analysis.",
            bg=self.PANEL_DARK,
            fg=self.TEXT,
            font=("Segoe UI", 9),
            wraplength=280,
            justify="left"
        )
        self.alert_detail.pack(anchor="w", padx=10, pady=(0, 10))

        tk.Label(
            panel,
            text="SENSOR TREND SUMMARY",
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=10, pady=(5, 4))

        trend_frame = tk.Frame(panel, bg=self.PANEL_DARK)
        trend_frame.pack(fill="x", padx=10, pady=(0, 10))

        self.increasing_label = tk.Label(
            trend_frame,
            text="Increasing sensors: —",
            bg=self.PANEL_DARK,
            fg=self.GREEN,
            font=("Segoe UI", 10)
        )
        self.increasing_label.pack(anchor="w", padx=10, pady=5)

        self.decreasing_label = tk.Label(
            trend_frame,
            text="Decreasing sensors: —",
            bg=self.PANEL_DARK,
            fg=self.RED,
            font=("Segoe UI", 10)
        )
        self.decreasing_label.pack(anchor="w", padx=10, pady=5)

        self.stable_label = tk.Label(
            trend_frame,
            text="Stable sensors: —",
            bg=self.PANEL_DARK,
            fg=self.MUTED,
            font=("Segoe UI", 10)
        )
        self.stable_label.pack(anchor="w", padx=10, pady=5)

        tk.Label(
            panel,
            text="ENGINE SENSOR MEASUREMENTS",
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=10, pady=(5, 4))

        self.telemetry_text = tk.Text(
            panel,
            bg=self.PANEL_DARK,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief="flat",
            font=("Consolas", 9),
            height=12,
            state="disabled"
        )
        self.telemetry_text.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def build_maintenance_panel(self, parent):
        panel = self.panel(parent, "MAINTENANCE ACTION PLAN")
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        content = tk.Frame(panel, bg=self.PANEL_DARK)
        content.pack(fill="both", expand=True, padx=10, pady=8)

        tk.Label(
            content,
            text="RECOMMENDED ACTION",
            bg=self.PANEL_DARK,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=10, pady=(8, 3))

        self.maintenance_text = tk.Label(
            content,
            text="Awaiting engine analysis.",
            bg=self.PANEL_DARK,
            fg=self.TEXT,
            font=("Segoe UI", 10, "bold"),
            wraplength=360,
            justify="left"
        )
        self.maintenance_text.pack(anchor="w", padx=10, pady=(0, 10))

        tk.Frame(content, bg=self.BORDER, height=1).pack(
            fill="x", padx=10, pady=5
        )

        tk.Label(
            content,
            text="SUGGESTED MAINTENANCE WORKFLOW",
            bg=self.PANEL_DARK,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", padx=10, pady=(5, 7))

        self.maintenance_steps = []

        for i in range(4):
            step_frame = tk.Frame(content, bg=self.PANEL_DARK)
            step_frame.pack(fill="x", padx=10, pady=3)

            number = tk.Label(
                step_frame,
                text=str(i + 1),
                bg=self.PANEL,
                fg=self.CYAN,
                font=("Segoe UI", 8, "bold"),
                width=2
            )
            number.pack(side="left", anchor="n", padx=(0, 8))

            step_label = tk.Label(
                step_frame,
                text="Awaiting analysis",
                bg=self.PANEL_DARK,
                fg=self.TEXT,
                font=("Segoe UI", 8),
                wraplength=320,
                justify="left"
            )
            step_label.pack(side="left", fill="x", expand=True)

            self.maintenance_steps.append(step_label)

        tk.Label(
            content,
            text="Decision basis: model-predicted RUL and project-defined maintenance thresholds. Final maintenance actions require qualified inspection.",
            bg=self.PANEL_DARK,
            fg=self.MUTED,
            font=("Segoe UI", 7),
            wraplength=360,
            justify="left"
        ).pack(anchor="w", padx=10, pady=(10, 5))




    def update_maintenance_panel(self, status, recommendation):
        workflows = {
            "Critical": [
                "Prioritize immediate maintenance assessment.",
                "Arrange inspection by qualified maintenance personnel.",
                "Review engine sensor history and available inspection records.",
                "Document findings and determine required corrective action."
            ],
            "Severe Warning": [
                "Arrange an urgent maintenance assessment.",
                "Review the selected engine's recent sensor measurements.",
                "Inspect relevant systems using approved procedures.",
                "Document findings and determine maintenance requirements."
            ],
            "Warning": [
                "Schedule a maintenance assessment soon.",
                "Increase monitoring of the engine's sensor measurements.",
                "Review available operating and maintenance records.",
                "Document assessment findings and required actions."
            ],
            "Caution": [
                "Continue enhanced condition monitoring.",
                "Review sensor trends for unusual measurement changes.",
                "Plan a maintenance assessment as appropriate.",
                "Record monitoring results and assessment decisions."
            ],
            "Normal": [
                "Continue routine condition monitoring.",
                "Review sensor measurements during normal monitoring.",
                "Follow the established maintenance schedule.",
                "Record any inspection findings or abnormal observations."
            ]
        }

        steps = workflows.get(status)

        self.maintenance_text.config(text=recommendation)

        if steps is None:
            steps = [
                "Maintenance workflow unavailable.",
                "Verify the backend maintenance classification.",
                "Review the engine prediction.",
                "Consult approved maintenance procedures."
            ]

        for label, step in zip(self.maintenance_steps, steps):
            label.config(text=step)



    def build_sensor_panel(self, parent):
        panel = self.panel(parent, "SENSOR TREND / ENGINE PARAMETERS")
        panel.grid(row=0, column=1, sticky="nsew", padx=4)

        self.selected_sensor = tk.StringVar(value="sensor_1")

        self.sensor_selector = ttk.Combobox(
            panel,
            textvariable=self.selected_sensor,
            values=[f"sensor_{i}" for i in range(1, 22)],
            state="readonly",
            width=15
        )
        self.sensor_selector.pack(anchor="ne", padx=8, pady=5)
        self.sensor_selector.bind(
            "<<ComboboxSelected>>",
            self.on_sensor_selected
        )

        self.sensor_figure = Figure(
            figsize=(6, 2.5),
            dpi=100,
            facecolor=self.PANEL_DARK
        )
        self.sensor_axes = self.sensor_figure.add_subplot(111)
        self.sensor_axes.set_facecolor(self.PANEL_DARK)

        self.sensor_axes.set_title(
            "Engine Sensor Measurements",
            color=self.TEXT,
            fontsize=10,
            fontweight="bold"
        )
        self.sensor_axes.set_xlabel("Engine Cycle", color=self.MUTED)
        self.sensor_axes.set_ylabel("Measurement", color=self.MUTED)
        self.sensor_axes.tick_params(axis="both", colors=self.MUTED)
        self.sensor_axes.grid(True, color=self.BORDER, alpha=0.6)

        for spine in self.sensor_axes.spines.values():
            spine.set_color(self.BORDER)

        self.sensor_axes.text(
            0.5,
            0.5,
            "RUN ENGINE ANALYSIS TO DISPLAY SENSOR DATA",
            color=self.MUTED,
            ha="center",
            va="center",
            transform=self.sensor_axes.transAxes,
            fontsize=9
        )

        self.sensor_figure.tight_layout()

        self.sensor_canvas = FigureCanvasTkAgg(
            self.sensor_figure,
            master=panel
        )
        self.sensor_canvas.get_tk_widget().pack(
            fill="both",
            expand=True,
            padx=8,
            pady=8
        )
        self.sensor_canvas.draw()

    def update_sensor_plot(self, sensor_history, selected_sensor):
        self.sensor_axes.clear()
        self.sensor_axes.set_facecolor(self.PANEL_DARK)

        if not sensor_history or selected_sensor not in sensor_history[0]:
            self.sensor_axes.text(
                0.5,
                0.5,
                "SENSOR DATA UNAVAILABLE",
                color=self.MUTED,
                ha="center",
                va="center",
                transform=self.sensor_axes.transAxes
            )
        else:
            cycles = [row["cycle"] for row in sensor_history]
            measurements = [row[selected_sensor] for row in sensor_history]

            self.sensor_axes.plot(
                cycles,
                measurements,
                color=self.CYAN,
                linewidth=1.5
            )

        self.sensor_axes.set_title(
            f"{selected_sensor.upper()} — ENGINE TREND",
            color=self.TEXT,
            fontsize=10,
            fontweight="bold"
        )
        self.sensor_axes.set_xlabel("Engine Cycle", color=self.MUTED)
        self.sensor_axes.set_ylabel("Measurement", color=self.MUTED)
        self.sensor_axes.tick_params(axis="both", colors=self.MUTED)
        self.sensor_axes.grid(True, color=self.BORDER, alpha=0.6)

        for spine in self.sensor_axes.spines.values():
            spine.set_color(self.BORDER)

        self.sensor_figure.tight_layout()
        self.sensor_canvas.draw()

    def build_console_panel(self, parent):
        panel = self.panel(parent, "DIAGNOSTIC ENGINE LOG / PYTHON CONSOLE")
        panel.grid(row=0, column=2, sticky="nsew", padx=(4, 0))

        self.console = tk.Text(
            panel,
            bg="#0b1115",
            fg="#c9d6dc",
            insertbackground=self.TEXT,
            relief="flat",
            font=("Consolas", 8),
            height=10
        )
        self.console.pack(fill="both", expand=True, padx=8, pady=8)

        self.log("Initializing engine monitoring pipeline... OK", self.GREEN)
        self.log("C-MAPSS interface ready.", self.GREEN)
        self.log("Health monitoring subsystem ready.", self.GREEN)
        self.log("3D turbofan inspection module loaded.", self.CYAN)
        self.log("Awaiting engine analysis request...", self.CYAN)

    def log(self, message, color):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.console.insert("end", f"[{timestamp}] {message}\n")
        self.console.tag_add("last", "end-2l", "end-1l")
        self.console.tag_config("last", foreground=color)
        self.console.see("end")

    def on_sensor_selected(self, event=None):
        if self.current_sensor_history:
            self.update_sensor_plot(
                self.current_sensor_history,
                self.selected_sensor.get()
            )

    def open_prediction_history(self):
        history_window = tk.Toplevel(self.root)
        history_window.title("AERIS | Prediction History")
        history_window.geometry("1050x500")
        history_window.configure(bg=self.BG)

        header = tk.Frame(history_window, bg=self.PANEL_DARK)
        header.pack(fill="x", padx=10, pady=10)

        tk.Label(
            header,
            text="PREDICTION HISTORY",
            bg=self.PANEL_DARK,
            fg=self.TEXT,
            font=("Segoe UI", 13, "bold")
        ).pack(side="left", padx=10, pady=10)

        ttk.Button(
            header,
            text="REFRESH",
            command=lambda: self.refresh_prediction_history(tree, empty_label)
        ).pack(side="right", padx=10)

        columns = ("timestamp", "subset", "unit_id", "cycle", "rul", "status")

        tree = ttk.Treeview(
            history_window,
            columns=columns,
            show="headings",
            height=16
        )

        headings = {
            "timestamp": "TIMESTAMP",
            "subset": "DATASET",
            "unit_id": "ENGINE ID",
            "cycle": "CYCLE",
            "rul": "PREDICTED RUL",
            "status": "MAINTENANCE STATUS"
        }

        widths = {
            "timestamp": 180,
            "subset": 100,
            "unit_id": 100,
            "cycle": 100,
            "rul": 140,
            "status": 220
        }

        for column in columns:
            tree.heading(column, text=headings[column])
            tree.column(column, width=widths[column], anchor="center")

        tree.pack(fill="both", expand=True, padx=10, pady=5)

        scrollbar = ttk.Scrollbar(history_window, orient="vertical", command=tree.yview)
        scrollbar.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scrollbar.set)

        empty_label = tk.Label(
            history_window,
            text="",
            bg=self.BG,
            fg=self.MUTED,
            font=("Segoe UI", 10)
        )
        empty_label.pack(pady=5)

        self.refresh_prediction_history(tree, empty_label)

    def refresh_prediction_history(self, tree, empty_label):
        for item in tree.get_children():
            tree.delete(item)

        try:
            records = get_prediction_history(limit=100)

            for record in records:
                tree.insert("", "end", values=(
                    record[7],
                    record[1],
                    record[2],
                    record[3],
                    f"{record[4]:.2f}",
                    record[5]
                ))

            empty_label.config(
                text="No prediction records found." if not records else ""
            )

        except Exception as error:
            empty_label.config(text=f"Failed to load history: {error}")

    def analyze_engine(self):
        selected_engine = self.engine_var.get()

        if not selected_engine:
            return

        subset, unit_id = self.engine_options[selected_engine]

        self.header_target.config(text=f"TARGET: {selected_engine}")
        self.log(f"Analyzing {subset}, Unit {unit_id}...", self.CYAN)
        self.analyze_button.config(state="disabled")

        try:
            result = predict_engine(subset, unit_id)
            health = result["health_status"]

            self.current_sensor_history = result["sensor_history"]

            self.update_sensor_plot(
                self.current_sensor_history,
                self.selected_sensor.get()
            )

            if isinstance(health, dict):
                self.increasing_label.config(
                    text=f"Increasing sensors: {health['increasing_sensors']}"
                )
                self.decreasing_label.config(
                    text=f"Decreasing sensors: {health['decreasing_sensors']}"
                )
                self.stable_label.config(
                    text=f"Stable sensors: {health['stable_sensors']}"
                )
            else:
                self.increasing_label.config(text="Increasing sensors: —")
                self.decreasing_label.config(text="Decreasing sensors: —")
                self.stable_label.config(text=f"Stable sensors: {health}")

            predicted_rul = float(result["predicted_rul"])
            status = result["maintenance_status"]
            recommendation = result["recommendation"]

            status_color = self.STATUS_COLORS.get(status, self.MUTED)

            self.draw_rul_ring(predicted_rul)

            self.health_status_label.config(
                text=f"SENSOR HISTORY: {len(self.current_sensor_history)} CYCLES"
            )
            self.rul_detail_label.config(
                text="Model prediction | Training target capped at 125 cycles"
            )

            self.alert_status.config(
                text=status.upper(),
                fg=status_color
            )

            self.alert_detail.config(
                text=f"Predicted RUL: {predicted_rul:.2f} cycles\n\n{recommendation}"
            )

            self.update_maintenance_panel(
                status,
                recommendation
            )

            self.telemetry_text.config(state="normal")
            self.telemetry_text.delete("1.0", "end")

            for sensor, value in result["sensor_values"].items():
                self.telemetry_text.insert(
                    "end",
                    f"{sensor:<12} {value:>12.4f}\n"
                )

            self.telemetry_text.config(state="disabled")

            self.log(
                f"Prediction completed: {predicted_rul:.2f} cycles RUL.",
                self.GREEN
            )
            self.log(
                f"Maintenance classification: {status}.",
                status_color
            )
            self.log(
                f"SQLite record saved: {result['record_id']}.",
                self.GREEN
            )

        except Exception as error:
            self.alert_status.config(
                text="ANALYSIS FAILED",
                fg=self.RED
            )
            self.alert_detail.config(text=str(error))
            self.log(f"Analysis failed: {error}", self.RED)

        finally:
            self.analyze_button.config(state="normal")

    def close_application(self):
        if self.viewer is not None:
            self.viewer.close()

        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = AircraftHealthMonitorGUI(root)
    root.mainloop()
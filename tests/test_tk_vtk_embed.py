
import sys
import tkinter as tk
from pathlib import Path

project_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_dir))

from src.turbofan_viewer import TurbofanViewer

model_path = project_dir / "assets" / "engine" / "turbofan.glb"

root = tk.Tk()
root.title("Aircraft Engine Health Monitoring - 3D Viewer")
root.geometry("1100x750")
root.configure(bg="#172229")

toolbar = tk.Frame(root, bg="#202d35")
toolbar.pack(fill="x", padx=8, pady=8)

tk.Label(
    toolbar,
    text="TURBOFAN ENGINE | 3D INSPECTION",
    bg="#202d35",
    fg="#e8eef1",
    font=("Segoe UI", 11, "bold")
).pack(side="left", padx=12, pady=10)

viewer = TurbofanViewer(root, model_path)
viewer.pack(fill="both", expand=True, padx=8, pady=(0, 8))

tk.Button(
    toolbar,
    text="RESET CAMERA",
    command=viewer.reset_camera,
    bg="#36d7d9",
    fg="#11191f",
    relief="flat",
    padx=12
).pack(side="right", padx=12)

def close_application():
    viewer.close()
    root.destroy()

root.protocol("WM_DELETE_WINDOW", close_application)
root.mainloop()

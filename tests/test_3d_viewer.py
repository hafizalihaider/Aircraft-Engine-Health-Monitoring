
import tkinter as tk
from vtkmodules.tk.vtkTkRenderWidget import vtkTkRenderWidget

root = tk.Tk()
root.title("Aircraft Engine - 3D Viewer Test")
root.geometry("1000x700")
root.configure(bg="#172229")

viewer = vtkTkRenderWidget(root, width=1000, height=700)
viewer.pack(fill="both", expand=True)

render_window = viewer.GetRenderWindow()
render_window.Render()

root.mainloop()

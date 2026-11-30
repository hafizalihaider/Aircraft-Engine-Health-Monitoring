
from pathlib import Path

from vtkmodules.vtkRenderingOpenGL2 import *
from vtkmodules.vtkInteractionStyle import *
from vtkmodules.vtkIOImport import vtkGLTFImporter
from vtkmodules.vtkRenderingCore import (
    vtkRenderWindow,
    vtkRenderer,
    vtkRenderWindowInteractor
)

project_dir = Path(__file__).resolve().parent.parent
model_path = project_dir / "assets" / "engine" / "turbofan.glb"

if not model_path.is_file():
    raise FileNotFoundError(model_path)

renderer = vtkRenderer()
renderer.SetBackground(0.08, 0.11, 0.14)

render_window = vtkRenderWindow()
render_window.SetWindowName("Aircraft Engine - Turbofan 3D")
render_window.SetSize(1200, 800)
render_window.AddRenderer(renderer)

importer = vtkGLTFImporter()
importer.SetFileName(str(model_path))
importer.SetRenderWindow(render_window)

success = importer.Update()
actors = importer.GetImportedActors()

print("Import successful:", success)
print("Imported actors:", actors.GetNumberOfItems())

if not success or actors.GetNumberOfItems() == 0:
    raise RuntimeError("GLB import failed.")

renderer.ResetCamera()

interactor = vtkRenderWindowInteractor()
interactor.SetRenderWindow(render_window)
interactor.Initialize()

render_window.Render()
interactor.Start()

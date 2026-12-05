
from pathlib import Path
import traceback

print("1. SCRIPT STARTED", flush=True)

# Register VTK rendering implementations before creating the render window.
import vtkmodules.vtkRenderingOpenGL2
import vtkmodules.vtkRenderingFreeType
import vtkmodules.vtkInteractionStyle

from vtkmodules.vtkIOImport import vtkGLTFImporter
from vtkmodules.vtkRenderingCore import vtkRenderWindow, vtkRenderer

print("2. VTK IMPORTS SUCCESSFUL", flush=True)

model_path = Path(__file__).resolve().parents[1] / "assets" / "models" / "turbofan.glb"
print("3. MODEL PATH:", model_path, flush=True)

if not model_path.exists():
    raise FileNotFoundError(model_path)

renderer = vtkRenderer()
render_window = vtkRenderWindow()
render_window.AddRenderer(renderer)

importer = vtkGLTFImporter()
importer.SetFileName(str(model_path))
importer.SetRenderWindow(render_window)

print("4. STARTING GLB IMPORT", flush=True)

try:
    success = importer.Update()
    print("5. IMPORT RESULT:", success, flush=True)

    actors = importer.GetImportedActors()
    print("6. ACTOR COUNT:", actors.GetNumberOfItems(), flush=True)

    actors.InitTraversal()

    for index in range(actors.GetNumberOfItems()):
        actor = actors.GetNextActor()
        if actor is None:
            break
        print(
            f"ACTOR {index + 1}:",
            actor.GetObjectName(),
            "BOUNDS:",
            actor.GetBounds(),
            flush=True
        )

except Exception:
    traceback.print_exc()

print("7. SCRIPT FINISHED", flush=True)

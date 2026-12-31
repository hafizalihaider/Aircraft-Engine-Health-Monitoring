from pathlib import Path
import traceback

print("1. SCRIPT STARTED", flush=True)


def main():
    render_window = None
    exit_code = 0

    try:
        # Register VTK rendering implementations before creating the window.
        import vtkmodules.vtkRenderingOpenGL2
        import vtkmodules.vtkRenderingFreeType
        import vtkmodules.vtkInteractionStyle

        from vtkmodules.vtkIOImport import vtkGLTFImporter
        from vtkmodules.vtkRenderingCore import vtkRenderWindow, vtkRenderer

        print("2. VTK IMPORTS SUCCESSFUL", flush=True)

        model_path = (
            Path(__file__).resolve().parents[1]
            / "assets"
            / "models"
            / "turbofan.glb"
        )
        print("3. MODEL PATH:", model_path, flush=True)

        if not model_path.is_file():
            raise FileNotFoundError(model_path)

        renderer = vtkRenderer()
        render_window = vtkRenderWindow()
        render_window.AddRenderer(renderer)

        importer = vtkGLTFImporter()
        importer.SetFileName(str(model_path))
        importer.SetRenderWindow(render_window)

        print("4. STARTING GLB IMPORT", flush=True)

        success = importer.Update()
        print("5. IMPORT RESULT:", success, flush=True)

        actors = importer.GetImportedActors()

        if actors is None:
            raise RuntimeError("GLB importer returned no actor collection.")

        actor_count = actors.GetNumberOfItems()
        print("6. ACTOR COUNT:", actor_count, flush=True)

        if actor_count <= 0:
            raise RuntimeError("GLB import produced no actors.")

        actors.InitTraversal()

        for index in range(actor_count):
            actor = actors.GetNextActor()

            if actor is None:
                raise RuntimeError(
                    f"Actor traversal stopped unexpectedly at index {index}."
                )

            print(
                f"ACTOR {index + 1}:",
                actor.GetObjectName(),
                "BOUNDS:",
                actor.GetBounds(),
                flush=True
            )

        print("GLB INSPECTION PASSED.", flush=True)

    except Exception:
        traceback.print_exc()
        exit_code = 1

    finally:
        if render_window is not None:
            try:
                render_window.Finalize()
                print("VTK RENDER WINDOW FINALIZED.", flush=True)
            except Exception:
                traceback.print_exc()
                exit_code = 1

    print("7. SCRIPT FINISHED", flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

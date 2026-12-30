from pathlib import Path
import re
import shutil

root = Path.cwd()
main_path = root / "main.py"
window_path = root / "gui" / "main_window.py"
header_path = root / "gui" / "header_panel.py"

files = [main_path, window_path, header_path]
for path in files:
    if not path.is_file():
        raise SystemExit(f"Required file missing: {path}")

for path in files:
    backup = path.with_suffix(path.suffix + ".model_availability_backup")
    shutil.copy2(path, backup)
    print(f"Backup: {backup.name}")

main = main_path.read_text(encoding="utf-8")
window = window_path.read_text(encoding="utf-8")
header = header_path.read_text(encoding="utf-8")

def replace_once(source, old, new, description):
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"{description}: expected exactly one match, found {count}"
        )
    return source.replace(old, new, 1)

# 1. Exclude the selected production model from alternatives.
main = replace_once(
    main,
    "def discover_available_models(subset):",
    "def discover_available_models(subset, selected_slug):",
    "Discovery function signature",
)

main = replace_once(
    main,
    "            if not algorithm_slug:\n                continue\n\n            try:",
    "            if not algorithm_slug or algorithm_slug == selected_slug:\n"
    "                continue\n\n            try:",
    "Selected-model exclusion",
)

# 2. Discover alternatives after the selected model passes validation.
main = replace_once(
    main,
    "            logger.info(\n"
    '                "%s model validation passed.",\n'
    "                subset,\n"
    "            )\n\n"
    "        except Exception as exc:",
    "            logger.info(\n"
    '                "%s model validation passed.",\n'
    "                subset,\n"
    "            )\n\n"
    "            available_models[subset] = discover_available_models(\n"
    "                subset,\n"
    '                identity.get("slug"),\n'
    "            )\n\n"
    "        except Exception as exc:",
    "Alternative discovery integration",
)

main = replace_once(
    main,
    "    return model_results, analysis_results, model_identities\n",
    "    return (\n"
    "        model_results,\n"
    "        analysis_results,\n"
    "        model_identities,\n"
    "        available_models,\n"
    "    )\n",
    "Startup-check return values",
)

main = replace_once(
    main,
    "    model_results, analysis_results, model_identities = check_model_assets(\n"
    "        dataset_results\n"
    "    )",
    "    (\n"
    "        model_results,\n"
    "        analysis_results,\n"
    "        model_identities,\n"
    "        available_models,\n"
    "    ) = check_model_assets(dataset_results)",
    "Runtime initialization unpacking",
)

main = replace_once(
    main,
    '    "model_identities_by_subset": {},\n',
    '    "model_identities_by_subset": {},\n'
    '    "available_models_by_subset": {},\n',
    "Default runtime report",
)

main = replace_once(
    main,
    '        "model_identities_by_subset": dict(model_identities),\n',
    '        "model_identities_by_subset": dict(model_identities),\n'
    '        "available_models_by_subset": dict(available_models),\n',
    "Runtime report alternatives",
)

# 3. Store alternatives in the GUI after startup checks.
window = replace_once(
    window,
    '        self.model_identities = self.runtime_health.get(\n'
    '            "model_identities_by_subset", {}\n'
    "        )\n\n"
    "        self.header.set_available_models(\n"
    "            self.model_identities\n"
    "        )",
    '        self.model_identities = self.runtime_health.get(\n'
    '            "model_identities_by_subset", {}\n'
    "        )\n"
    '        self.available_models_by_subset = self.runtime_health.get(\n'
    '            "available_models_by_subset", {}\n'
    "        )",
    "GUI startup report integration",
)

window = replace_once(
    window,
    '            self.header.set_selected_model(\n'
    '                self.model_identities.get(subset, {}).get("name")\n'
    "            )",
    '            selected_model = self.model_identities.get(\n'
    '                subset, {}\n'
    '            ).get("name")\n'
    "            self.header.set_selected_model(selected_model)\n"
    "            self.header.set_available_models(\n"
    "                subset,\n"
    "                selected_model,\n"
    "                self.available_models_by_subset.get(subset, {}),\n"
    "            )",
    "Dataset selection tooltip integration",
)

# 4. Replace the old all-datasets tooltip with an active-dataset tooltip.
pattern = (
    r"    def set_available_models\(self, model_identities\):\n"
    r".*?(?=    # =====================================================\n"
    r"    # PUBLIC DATASET METHOD)"
)

new_method = '''    def set_available_models(
        self,
        subset,
        selected_model,
        available_models,
    ):
        """Show validated alternatives for the active dataset."""

        if not isinstance(available_models, dict):
            available_models = {}

        lines = [
            f"Dataset: {subset}",
            f"Selected production model: {selected_model or 'Unavailable'}",
            "",
            "Other available regression models:",
        ]

        alternatives = [
            name
            for name in available_models.values()
            if name and name != selected_model
        ]

        if alternatives:
            lines.extend(f"- {name}" for name in sorted(alternatives))
        else:
            lines.append("No validated alternatives available.")

        tooltip = "\\\\n".join(lines)

        for widget in (
            self.context_values.get("model"),
            self.context_icons.get("model"),
        ):
            if widget is not None:
                widget.setToolTip(tooltip)

'''

header_new, count = re.subn(pattern, new_method, header, count=1, flags=re.S)
if count != 1:
    raise RuntimeError(
        f"Header tooltip method: expected one match, found {count}"
    )
header = header_new

# Write only after every expected replacement has succeeded.
main_path.write_text(main, encoding="utf-8", newline="\n")
window_path.write_text(window, encoding="utf-8", newline="\n")
header_path.write_text(header, encoding="utf-8", newline="\n")

print("\nPATCH APPLIED.")

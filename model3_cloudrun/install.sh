#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="${UV_PROJECT_ENVIRONMENT}/bin/python"

echo "=== INSTALL REQUIREMENTS ==="
uv pip install --python "$PYTHON_BIN" -r requirements.txt

echo "=== REMOVE STANDARD OPENCV ==="
uv pip uninstall --python "$PYTHON_BIN" opencv-python opencv-contrib-python || true

echo "=== INSTALL HEADLESS OPENCV ==="
uv pip install --python "$PYTHON_BIN" --no-deps --force-reinstall opencv-contrib-python-headless==5.0.0.93

echo "=== GENERATE SCIKIT-IMAGE IMPORT MAP ==="
"$PYTHON_BIN" - <<'PY'
from pathlib import Path
import ast
import importlib.util
import pprint

spec = importlib.util.find_spec("skimage")
if spec is None or spec.origin is None:
    raise RuntimeError("scikit-image tidak ditemukan")

source = Path(spec.origin).parent
mapping = {}

class StubVisitor(ast.NodeVisitor):
    def __init__(self):
        self.submodules = set()
        self.submod_attrs = {}

    def visit_ImportFrom(self, node):
        if node.level != 1:
            raise ValueError(
                f"Import relatif tidak didukung: {ast.dump(node)}"
            )

        if node.module:
            attrs = self.submod_attrs.setdefault(node.module, [])
            attrs.extend(alias.name for alias in node.names)
        else:
            self.submodules.update(
                alias.name for alias in node.names
            )

for stub in source.rglob("__init__.pyi"):
    relative = stub.parent.relative_to(source)
    package = "skimage"

    if relative.parts:
        package += "." + ".".join(relative.parts)

    visitor = StubVisitor()
    visitor.visit(ast.parse(stub.read_text(encoding="utf-8")))

    mapping[package] = {
        "submodules": sorted(visitor.submodules),
        "submod_attrs": {
            key: sorted(set(value))
            for key, value in visitor.submod_attrs.items()
        },
    }

if "skimage" not in mapping:
    raise RuntimeError("Stub skimage utama tidak ditemukan")

output = Path("_skimage_stub_map.py")
output.write_text(
    "STUBS = " + pprint.pformat(mapping, sort_dicts=True) + "\n",
    encoding="utf-8",
)

print(f"Generated {len(mapping)} package mappings")
print(f"Output: {output}")
PY

echo "=== VERIFY DEPENDENCIES ==="
"$PYTHON_BIN" -c "import cv2; from skimage.feature import hog, local_binary_pattern; print('OpenCV:', cv2.__version__); print('HOG and LBP imports OK')"

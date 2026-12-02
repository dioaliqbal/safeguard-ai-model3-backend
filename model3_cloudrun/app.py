import lazy_loader as _lazy
from _skimage_stub_map import STUBS

_original_attach_stub = _lazy.attach_stub


def _vercel_attach_stub(package_name, filename):
    spec = STUBS.get(package_name)

    if spec is None:
        return _original_attach_stub(package_name, filename)

    return _lazy.attach(
        package_name,
        spec["submodules"],
        spec["submod_attrs"],
    )


# Terapkan sebelum sgc2 dan scikit-image diimpor.
_lazy.attach_stub = _vercel_attach_stub

from main import app

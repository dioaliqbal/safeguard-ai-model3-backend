import lazy_loader as _lazy

# Simpan fungsi asli lazy_loader
_original_attach_stub = _lazy.attach_stub


def _vercel_attach_stub(package_name, filename):
    """
    Workaround untuk Vercel yang tidak menyertakan
    file .pyi scikit-image di direktori runtime.
    """

    if package_name == "skimage":
        return _lazy.attach(
            package_name,
            submodules=["feature"],
            submod_attrs={},
        )

    if package_name == "skimage.feature":
        return _lazy.attach(
            package_name,
            submodules=[],
            submod_attrs={
                "_hog": ["hog"],
                "texture": ["local_binary_pattern"],
            },
        )

    # Package lain tetap menggunakan perilaku asli.
    return _original_attach_stub(package_name, filename)


# Terapkan sebelum main.py mengimpor sgc2.
_lazy.attach_stub = _vercel_attach_stub

# Pastikan dua fungsi yang diperlukan tersedia.
from skimage.feature import hog, local_binary_pattern

# Muat FastAPI SAFEGUARD AI.
from main import app

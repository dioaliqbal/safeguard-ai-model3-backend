from pathlib import Path
import lazy_loader as _lazy

# Simpan fungsi asli lazy_loader
_original_attach_stub = _lazy.attach_stub

# Folder stub yang disalin ketika build Vercel
_STUB_ROOT = (
    Path(__file__).resolve().parent
    / "_skimage_stubs"
    / "skimage"
)


def _vercel_attach_stub(package_name, filename):
    """
    Baca file stub dari folder proyek karena Vercel
    tidak menyertakan file .pyi dalam vendor dependency.
    """

    if package_name == "skimage" or package_name.startswith("skimage."):

        parts = package_name.split(".")[1:]
        package_dir = _STUB_ROOT.joinpath(*parts)

        stub_name = Path(filename).stem + ".pyi"
        stub_path = package_dir / stub_name

        if not stub_path.is_file():
            raise FileNotFoundError(
                f"Stub scikit-image tidak ditemukan: {stub_path}"
            )

        return _original_attach_stub(
            package_name,
            str(stub_path)
        )

    # Library selain scikit-image tetap memakai fungsi asli.
    return _original_attach_stub(package_name, filename)


# Pasang workaround sebelum main.py mengimpor sgc2.
_lazy.attach_stub = _vercel_attach_stub

# Import aplikasi FastAPI
from main import app

"""PersianDeID · Persian Legal Document De-identification Framework."""
from pathlib import Path
import sys

__version__ = "0.11.0rc4+private.1"

# In a source checkout, prefer the pinned offline copies. Installed wheels
# declare their dependencies normally and never search the working directory.
_root = Path(__file__).resolve().parents[1]
if (_root / "vendor" / "pypdf" / "__init__.py").is_file() and (_root / "PersianDeID.cmd").is_file():
    sys.path.insert(0, str(_root / "vendor"))

"""seasadj — X-11 style seasonal adjustment for an arbitrary cycle length.

Python counterpart of the Fortran90 program Ver17_00.
"""

from .api import Decomposition, decompose
from .main import run
from .reg import AbortRun, SeasadjError

__version__ = "1.1.3"

__all__ = ["run", "decompose", "Decomposition", "SeasadjError", "AbortRun",
           "__version__"]

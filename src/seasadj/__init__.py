"""seasadj — X-11 style seasonal adjustment for an arbitrary cycle length.

Python counterpart of the Fortran90 program Ver17_00.
"""

from .api import Decomposition, decompose
from .main import run
from .reg import AbortRun, SeasadjError, SeasadjWarning

__version__ = "2.0.0"

__all__ = ["run", "decompose", "Decomposition", "SeasadjError",
           "SeasadjWarning", "AbortRun", "__version__"]

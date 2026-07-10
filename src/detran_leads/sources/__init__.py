from .ac import DetranAC
from .base import Fonte

REGISTRO: dict[str, Fonte] = {fonte.uf: fonte for fonte in (DetranAC(),)}

__all__ = ["Fonte", "REGISTRO"]

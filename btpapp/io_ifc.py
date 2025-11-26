import ifcopenshell
from functools import lru_cache

@lru_cache(maxsize=4)
def open_model(path: str):
    return ifcopenshell.open(path)


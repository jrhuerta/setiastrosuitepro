# src/setiastro/saspro/tool_cores/__init__.py
"""
Migrated tools: one module each. Importing this package registers every tool
module in it with `ops.tool_registry`; adding a module is all it takes.
"""
from __future__ import annotations

import importlib
import pkgutil

for _m in pkgutil.iter_modules(__path__):
    if not _m.name.startswith("_"):
        importlib.import_module(f"{__name__}.{_m.name}")

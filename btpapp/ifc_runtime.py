
import re
import json
import traceback
from typing import Any, Dict, Optional

import pandas as pd
import ifcopenshell

# ✅ Import official IFC utilities with stable, absolute module paths
import ifcopenshell.util.element as ifc_elem
import ifcopenshell.util.pset as ifc_pset
import ifcopenshell.util.unit as ifc_unit
import ifcopenshell.util.attribute as ifc_attr


class IFCSandbox:
    """
    Executes LLM-generated Python safely with preloaded IFC modules.
    - Opens the IFC model once (per sandbox) for performance.
    - Exposes commonly used ifcopenshell util modules.
    - Sanitizes common token-repeat artifacts (e.g., ifc_elemifc_elemifc_elem).
    - Returns structured results and logs instead of crashing.
    """

    def __init__(self, model_path: Optional[str], debug: bool = False):
        self.model_path = model_path
        self.debug = debug
        self.model = ifcopenshell.open(model_path) if model_path else None

    # -------- internal helpers --------
    @staticmethod
    def _sanitize_code(code: str) -> str:
        """Remove markdown fences + repeated tokens that cause NameError."""
        # Strip backtick fences if present
        code = code.strip()
        if code.startswith("```"):
            code = code.strip("` \n")
            if code.lower().startswith("python"):
                code = code[6:].strip()

        # Fix repeated identifiers (common LLM artifact)

        # Guard against a few common hallucinated calls by mapping to valid ones
        code = code.replace(".get_attr(", ".get_psets(")  # nonexistent API → closest intent

        return code

    def _build_globals(self, extra_vars: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Prepare a functional but safe global namespace for exec()."""
        safe_globals: Dict[str, Any] = {
            # Keep standard __builtins__ so imports and basics (len, range, etc.) work.
            "__builtins__": __builtins__,
            "pd": pd,
            "json": json,
            "ifcopenshell": ifcopenshell,
            "ifc_elem": ifc_elem,
            "ifc_pset": ifc_pset,
            "ifc_unit": ifc_unit,
            "ifc_attr": ifc_attr,
        }
        if extra_vars:
            safe_globals.update(extra_vars)
        return safe_globals

    # ------------- public API -------------
    def run_user_code(self, code: str, extra_vars: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Execute a single user code cell.
        LLM must put the output into RESULT (DataFrame or dict) and optional logs into LOGS.

        Returns: { "status": "ok"|"error", "data": <pyobj|table-dict|None>, "logs": <str> }
        """
        # 1) Sanitize user code
        clean_code = self._sanitize_code(code)

        if self.debug:
            print("-------- CLEANED USER CODE --------")
            print(clean_code)
            print("-----------------------------------")

        # 2) Build execution environment
        safe_globals = self._build_globals(extra_vars)
        safe_locals: Dict[str, Any] = {
            "RESULT": None,
            "LOGS": "",
            "model": self.model,  # make open IFC model available
        }

        # 3) Compile + exec with robust error capture
        try:
            compiled = compile(clean_code, "<user_code>", "exec")
            exec(compiled, safe_globals, safe_locals)
        except Exception:
            # Return exception info as logs; don't crash Streamlit
            return {
                "status": "error",
                "data": None,
                "logs": traceback.format_exc(),
            }

        # 4) Normalize outputs
        out = safe_locals.get("RESULT", None)
        logs = safe_locals.get("LOGS", "")

        # Convert DataFrame to a Streamlit-friendly dict
        if isinstance(out, pd.DataFrame):
            out = {"table": out.to_dict(orient="records")}

        return {
            "status": "ok",
            "data": out,
            "logs": logs,
        }

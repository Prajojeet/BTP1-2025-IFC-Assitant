import json
from typing import Dict, Any
from .llm_client import LLMClient
from .ifc_runtime import IFCSandbox
from .rag_is import ISRetriever

class Agent:
    def __init__(self, is_json_path: str):
        self.llm = LLMClient()  # will raise if no API key
        self.retriever = ISRetriever(is_json_path)

    def query_ifc(self, user_query: str, model_path: str) -> Dict[str, Any]:
        # A) NL -> QuerySpec (LLM-only)
        spec = self.llm.json_call(
            system=(
                "You are an IFC query planner. Output ONLY JSON conforming to: "
                "{intent:str, ifc_classes:[str], filters:[obj]?, outputs:[str], unit_expectation:str}."
            ),
            user=user_query,
            schema="QUERY_SPEC",
        )
        # B) QuerySpec -> Python (LLM-only)
        code = self.llm.text_call(
            system=(
        "You are writing Python code for execution inside an IFC sandbox. Don't keep any other text rather than the code. "
        "Environment details: model (ifcopenshell.file) is available, and the modules pd, json, "
        "Never call entity.get_psets() or entity.get_pset(); always use ifc_elem.get_psets(entity). "
        "Handle missing properties safely and skip invalid entities. "
        "Only use the following known imports and functions:\n"
        "- import pandas as pd\n"
        "- import ifcopenshell\n"
        "- import ifcopenshell.util.element as ifc_elem (functions: get_psets, get_decomposition, get_container)\n"
        "- import ifcopenshell.util.pset as ifc_pset (functions: get_pset, get_property)\n"
        "- import ifcopenshell.util.unit as ifc_unit (functions: get_si_unit, convert)\n"
        "Use only valid APIs and keep variable names simple (no repetition like ifc_elemifc_elem)."
        "Never invent new functions or attributes (e.g., get_attr). "
        "Return final results in RESULT (dict or pandas DataFrame) with some meaning followup text for understanding and optional messages in LOGS. "
  
                ),
            user=json.dumps(spec),
        )
        # C) Execute in sandbox
        sand = IFCSandbox(model_path)
        exec_res = sand.run_user_code(code)
        payload = {"spec": spec, "code": code, "exec": exec_res, "_model_path": model_path}
        return payload

    def is_relevance(self, data_result: Dict[str, Any], user_hint: str = "") -> Dict[str, Any]:
        # D) IS-CheckSpec plan (LLM-only)
        prior_shape = "table" if isinstance(data_result.get("exec", {}).get("data"), dict) and "table" in data_result["exec"]["data"] else "object"
        prompt = f"Prior result: {prior_shape}. {user_hint}"
        check_spec = self.llm.json_call(
            system=(
                "You are an IS-code check planner. Output ONLY JSON conforming to: "
                "{scope:str, topics:[str], assumptions:[str]?, evidence_query:str}."
            ),
            user=prompt,
            schema="IS_CHECK_SPEC",
        )
        # E) Retrieve clauses
        docs = self.retriever.search(check_spec["evidence_query"], k=8)
        # F) Checker code from clauses + data (LLM-only)
        code = self.llm.text_call(
            system=(
                "You are a structural compliance assistant. Given 'retrieved_clauses' and 'data_result', "
                "generate Python that computes clause-grounded findings and puts them in RESULT as a dict: "
                "{'findings': [...], 'notes': str}. Use the two variables directly: retrieved_clauses, data_result."
            ),
            user=json.dumps({"retrieved_clauses": docs, "data_result": data_result.get("exec", {}).get("data")}),
        )
        # G) Execute checker with variables injected
        sand = IFCSandbox(data_result.get("_model_path"))
        exec_res = sand.run_user_code(code, extra_vars={
            "retrieved_clauses": docs,
            "data_result": data_result.get("exec", {}).get("data")
        })
        # H) Simple synthesis (can also be LLM if you prefer)
        findings = (exec_res.get("data") or {}).get("findings", []) if exec_res.get("data") else []
        lines = []
        for f in findings:
            b = f.get("basis") or {}
            lines.append(
                f"[{f.get('status','').upper()}] {f.get('topic')}: {f.get('message')} (Clause: {b.get('code','?')} {b.get('clause','?')})"
            )
        answer = "\n".join(lines) if lines else "No clause-grounded findings produced."
        return {"spec": check_spec, "retrieved": docs, "code": code, "exec": exec_res, "answer": answer}
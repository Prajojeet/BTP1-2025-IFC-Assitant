
# ui/streamlit_app.py
import sys, os, pathlib, base64
import streamlit as st
import streamlit.components.v1 as components

# --- make project root importable (robust even if run from /ui) ---
ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Try import from your package (rename 'btpapp' to your actual package if different)
try:
    from btpapp.orchestrator import Agent
except Exception:
    from app.orchestrator import Agent  # fallback if older name

# --------------------------
# Session state (persistent)
# --------------------------
defaults = {
    "ifc_b64": None,
    "ifc_name": None,
    "show_viewer": False,
    "last_query": "",
    "last_exec": None,
    "last_table": None,
    "last_logs": "",
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# --------------------------
# Basic page layout / title
# --------------------------
st.set_page_config(page_title="IFC Assistant", layout="wide")
st.title("🧱 IFC Assistant — LLM + IS Codes + 3D Viewer")

# --------------------------
# Sidebar: model loader
# --------------------------
with st.sidebar:
    st.header("IFC File")
    up = st.file_uploader("Upload IFC file", type=["ifc"])

    temp_ifc_path = None
    if up:
        import tempfile
        from pathlib import Path

        raw_bytes = up.read()
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".ifc")
        tmp.write(raw_bytes); tmp.flush(); tmp.close()
        temp_ifc_path = str(Path(tmp.name))

        # keep for viewer
        st.session_state.ifc_b64 = base64.b64encode(raw_bytes).decode("utf-8")
        st.session_state.ifc_name = up.name

        st.success(f"Uploaded: {up.name}")

    st.divider()
    st.caption("Tip: Try queries like “List beams longer than 6 m with name, storey, length.”")

# --------------------------
# Agent (LLM orchestrator)
# --------------------------
# Path to your IS JSON knowledge (adjust if you have a different path/file)
IS_JSON = str(ROOT / "data" / "is_code_knowledge.json")
agent = Agent(is_json_path=IS_JSON)

# --------------------------
# Query box + actions
# --------------------------
query = st.text_input("Query", value=st.session_state.last_query or "")
col_run, col_clear = st.columns([1,1])
with col_run:
    run_clicked = st.button("Run Query", type="primary", disabled=not (query and (temp_ifc_path or st.session_state.get('uploaded_model_path'))))
with col_clear:
    if st.button("Clear Results"):
        st.session_state.last_query = ""
        st.session_state.last_exec = None
        st.session_state.last_table = None
        st.session_state.last_logs = ""
        st.rerun()

# persist last uploaded model path for subsequent reruns
if temp_ifc_path:
    st.session_state.uploaded_model_path = temp_ifc_path

# Execute query
if run_clicked:
    if not st.session_state.get("uploaded_model_path"):
        st.error("Please upload an IFC file first.")
    else:
        st.session_state.last_query = query
        qres = agent.query_ifc(query, st.session_state.uploaded_model_path)
        st.session_state.last_exec  = qres.get("exec")
        st.session_state.last_table = (qres.get("exec") or {}).get("data")
        st.session_state.last_logs  = (qres.get("exec") or {}).get("logs") or ""
        # Optional: show generated code in an expander
        with st.expander("Generated Python Code"):
            st.code(qres.get("code") or "", language="python")

# --------------------------
# Results area
# --------------------------
st.subheader("Execution Logs")
st.code(st.session_state.last_logs or "<no logs>", language="text")

st.subheader("Result")
st.write(st.session_state.last_table)

# --------------------------
# IS code relevance (optional button)
# --------------------------
with st.expander("🔎 IS Code Relevance Check"):
    hint = st.text_input("Add a hint (optional)", value="")
    check = st.button("Run IS Relevance", disabled=not st.session_state.last_exec)
    if check:
        chk = agent.is_relevance(st.session_state.last_exec, user_hint=hint)
        st.markdown("**Findings:**")
        st.write(chk.get("answer"))
        with st.expander("Checker Python Code"):
            st.code(chk.get("code") or "", language="python")
        with st.expander("Retrieved Clauses"):
            st.write(chk.get("retrieved"))
# --------------------------
# 3D Viewer (Sortdesk iframe)
# --------------------------
st.markdown("### 👁️ 3D Viewer (Sortdesk)")

def _open_viewer():
    st.session_state.show_viewer = True

def _close_viewer():
    st.session_state.show_viewer = False

c1, c2 = st.columns([1, 1])
with c1:
    # No dependency on uploaded file — this only opens the Sortdesk page
    st.button("Open 3D Viewer", on_click=_open_viewer)
with c2:
    st.button("Close Viewer", on_click=_close_viewer, disabled=not st.session_state.show_viewer)

if st.session_state.show_viewer:
    components.iframe("https://viewer.sortdesk.com/", height=720, scrolling=True)


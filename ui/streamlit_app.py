from __future__ import annotations

import requests
import streamlit as st

BACKEND_URL = "http://localhost:8000"

st.set_page_config(page_title="Agentic AI Dispatch Demo", layout="wide")
st.title("Agentic AI Dispatch Demo")

if "job_id" not in st.session_state:
    st.session_state.job_id = ""

slip_path = st.text_input("Server-side slip path", value="./data/slips/slip_001.txt")
mode = st.radio("Execution mode", options=["dry_run", "commit"], horizontal=True)

col1, col2, col3 = st.columns(3)

with col1:
    if st.button("Extract", use_container_width=True):
        try:
            resp = requests.post(f"{BACKEND_URL}/extract", json={"doc_path": slip_path}, timeout=60)
            st.session_state.extract_resp = resp.json()
            if resp.ok:
                st.session_state.job_id = st.session_state.extract_resp["job_id"]
            else:
                st.error(st.session_state.extract_resp)
        except Exception as exc:
            st.error(f"Extract call failed: {exc}")

with col2:
    if st.button("Plan", use_container_width=True):
        if not st.session_state.job_id:
            st.warning("Run Extract first to get job_id.")
        else:
            try:
                resp = requests.post(
                    f"{BACKEND_URL}/plan", json={"job_id": st.session_state.job_id}, timeout=60
                )
                st.session_state.plan_resp = resp.json()
                if not resp.ok:
                    st.error(st.session_state.plan_resp)
            except Exception as exc:
                st.error(f"Plan call failed: {exc}")

with col3:
    if st.button("Execute", use_container_width=True):
        if not st.session_state.job_id:
            st.warning("Run Extract first to get job_id.")
        else:
            try:
                resp = requests.post(
                    f"{BACKEND_URL}/execute",
                    json={"job_id": st.session_state.job_id, "mode": mode},
                    timeout=60,
                )
                st.session_state.exec_resp = resp.json()
                if not resp.ok:
                    st.error(st.session_state.exec_resp)
            except Exception as exc:
                st.error(f"Execute call failed: {exc}")

st.subheader("Session")
st.write({"job_id": st.session_state.job_id})

if "extract_resp" in st.session_state:
    st.subheader("Extract Output")
    st.json(st.session_state.extract_resp)

if "plan_resp" in st.session_state:
    st.subheader("Plan Output")
    st.json(st.session_state.plan_resp)

if "exec_resp" in st.session_state:
    st.subheader("Execute Output")
    st.json(st.session_state.exec_resp)

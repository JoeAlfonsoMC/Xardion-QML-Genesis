"""Read-only browser demo of the experimental, non-monetary XARDION ledger."""
import contextlib
import io
import json
import re
import subprocess
import streamlit as st
from qml import Ledger, demo, encode

st.set_page_config(page_title="XARDION | LIDENSOFT", page_icon="🔐")
st.title("XARDION | QML Genesis")
st.caption("LIDENSOFT SAPI · Experimental local ledger · No monetary value")
st.warning("Research prototype only. Four simulated replicas in one process; not a public network, financial product or audited quantum-resistant system.")
try:
    version = subprocess.run(["openssl", "version"], capture_output=True, text=True, check=True, timeout=5).stdout.strip()
    st.code(version)
except (OSError, subprocess.SubprocessError):
    st.error("OpenSSL is unavailable.")
    st.stop()
if st.button("Generate fresh experimental ledger", type="primary"):
    try:
        with st.spinner("Generating temporary keys and signing two blocks…"):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                data = demo()
            summary = json.loads(output.getvalue())
        st.session_state["demo_export"] = data
        st.session_state["demo_summary"] = summary
        st.session_state.pop("trusted_genesis", None)
        st.session_state.pop("verify_result", None)
    except Exception as exc:
        st.error("Demo failed: " + type(exc).__name__ + ". Check OpenSSL 3.5+ and ML-DSA-65 support.")
if "demo_export" in st.session_state:
    data = st.session_state["demo_export"]
    summary = st.session_state["demo_summary"]
    ledger = Ledger(data["genesis"])
    st.subheader("Demo results")
    a,b,c = st.columns(3)
    a.metric("Blocks", summary["height"])
    b.metric("Test supply", f'{summary["total_supply"]:,}')
    c.metric("Votes / block", summary["votes_per_block"])
    st.json(summary["balances"])
    st.write("Generated genesis ID (not an independent trust anchor):")
    st.code(ledger.genesis_id)
    st.download_button("Download public ledger JSON", encode(data)+b"\n", "xardion-demo.json", "application/json")
    st.subheader("Replay verification")
    st.caption("Pin the genesis ID through an independent authenticated channel. Matching an ID copied from this page demonstrates replay only, not independent provenance.")
    trusted = st.text_input("Independently trusted genesis ID", key="trusted_genesis", max_chars=128)
    if st.button("Verify exported ledger"):
        try:
            replay = Ledger(data["genesis"])
            if not re.fullmatch(r"[0-9a-f]{128}", trusted) or trusted != replay.genesis_id:
                raise ValueError("Untrusted genesis")
            for cert in data["certificates"]:
                replay.commit(cert)
            st.success(f"Replay verified: {replay.height} blocks; {sum(replay.balances.values()):,} test units conserved.")
            st.code(replay.tip)
        except Exception:
            st.error("Verification failed: genesis mismatch or invalid certificate.")
st.markdown("[Source and test suite](https://github.com/JoeAlfonsoMC/Xardion-QML-Genesis)")

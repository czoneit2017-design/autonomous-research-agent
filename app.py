from __future__ import annotations

from pathlib import Path

import streamlit as st
from openai import OpenAI

from agent import ResearchAgent
from config import Settings

st.set_page_config(page_title="Autonomous Research Agent", page_icon="🤖", layout="wide")

settings = Settings()
st.write("Loaded key:", settings.openai_api_key[:8] if settings.openai_api_key else "NONE")

def api_test_status(api_key: str, model: str):
    if not api_key:
        return False, "API key not found in .env"

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=model,
            input="Say hello in one short sentence."
        )
        return True, response.output_text.strip()
    except Exception as e:
        return False, str(e)


st.title("🤖 Autonomous Research Agent")
st.caption("Agentic AI demo: Plan → Act → Observe → Reflect → Report")

ok, msg = api_test_status(settings.openai_api_key, settings.openai_model)

if ok:
    st.success(f"API Status: Connected ✅  |  Model: {settings.openai_model}")
else:
    st.error("API Status: Not Connected ❌")

with st.sidebar:
    st.header("Configuration")
    st.write(f"Model: `{settings.openai_model}`")
    st.write(f"Output folder: `{settings.output_dir}`")
    st.markdown(
        "Edit `.env` and set:\n\n"
        "`OPENAI_API_KEY=your_key_here`\n"
        "`OPENAI_MODEL=gpt-4o`"
    )
    st.divider()
    st.subheader("API Key Test")
    if st.button("Test API Key", use_container_width=True):
        ok2, msg2 = api_test_status(settings.openai_api_key, settings.openai_model)
        if ok2:
            st.success("API Key is working ✅")
            st.write(msg2)
        else:
            st.error("API Key failed ❌")
            st.code(msg2)

default_topic = "Generate a report about the impact of AI on education using web sources and PDFs."

topic = st.text_area(
    "Research Topic",
    value=default_topic,
    height=110,
    help="Enter the topic you want the agent to research.",
)

run_button = st.button("Run Agent", type="primary", use_container_width=True)

if run_button:
    if not topic.strip():
        st.error("Please enter a research topic.")
        st.stop()

    try:
        agent = ResearchAgent(settings)
    except Exception as exc:
        st.error(str(exc))
        st.stop()

    with st.spinner("Running the research agent..."):
        try:
            result = agent.run(topic.strip())
        except Exception as exc:
            st.exception(exc)
            st.stop()

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
        ["Final Report", "ReAct Steps", "Plan", "Sources", "Evidence", "Reflection"]
    )

    with tab1:
        st.subheader("Structured Report")
        st.markdown(result["report"])

        st.subheader("Saved Files")
        saved_files = result.get("saved_files", {})
        for label, path_str in saved_files.items():
            path = Path(path_str)
            if path.exists():
                with open(path, "rb") as f:
                    st.download_button(
                        label=f"Download {label.upper()}",
                        data=f.read(),
                        file_name=path.name,
                        mime="text/plain",
                    )
            st.code(path_str)

    with tab2:
        st.subheader("ReAct Demo Trace")
        for idx, step in enumerate(result.get("react_steps", []), start=1):
            st.markdown(f"**{idx}. {step['phase']}**")
            st.write(step["content"])

    with tab3:
        st.subheader("Generated Plan")
        st.json(result["plan"])
        plan = result["plan"]
        if plan.get("plan"):
            st.markdown("### Research Plan")
            for item in plan["plan"]:
                st.write(f"- {item}")

    with tab4:
        st.subheader("Source Candidates")
        sources = result.get("sources", [])
        if not sources:
            st.info("No sources collected.")
        for idx, source in enumerate(sources, start=1):
            with st.expander(f"{idx}. {source.get('title', 'Untitled')}"):
                st.write(f"**URL:** {source.get('url', '')}")
                st.write(f"**PDF:** {source.get('is_pdf', False)}")
                st.write(source.get("snippet", ""))

    with tab5:
        st.subheader("Evidence Used")
        evidence = result.get("evidence", [])
        if not evidence:
            st.warning("No evidence items were collected.")
        for idx, item in enumerate(evidence, start=1):
            with st.expander(f"{idx}. [{item.get('type', 'unknown')}] {item.get('title', 'Untitled')}"):
                st.write(f"**URL:** {item.get('url', '')}")
                st.text(item.get("content", "")[:5000])

    with tab6:
        st.subheader("Reflection Result")
        st.json(result["reflection"])

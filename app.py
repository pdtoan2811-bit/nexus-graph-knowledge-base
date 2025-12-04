import streamlit as st
import pandas as pd
import uuid
import os
from src.ingestion import process_upload
from src.ai_core import AICore, configure_genai
from src.graph_ops import GraphManager
from src.ui_graph import render_graph

st.set_page_config(page_title="Nexus", layout="wide")

if "history" not in st.session_state: st.session_state.history = []
if "context_nodes" not in st.session_state: st.session_state.context_nodes = []
if "api_key" not in st.session_state: st.session_state.api_key = None
if "fullscreen_graph" not in st.session_state: st.session_state.fullscreen_graph = False

@st.cache_resource
def get_managers():
    return GraphManager(), AICore()

gm, ai = get_managers()

st.title("Nexus: Cognitive Knowledge Graph")

# --- SIDEBAR ---
with st.sidebar:
    st.header("Settings")
    api_key_input = st.text_input("Google API Key", type="password", value=st.session_state.api_key if st.session_state.api_key else "")
    if api_key_input:
        st.session_state.api_key = api_key_input
        os.environ["GOOGLE_API_KEY"] = api_key_input
        configure_genai()

    st.divider()
    st.header("Knowledge Base")
    uploaded_file = st.file_uploader("Upload SRS Document (PDF/TXT)", type=["pdf", "txt", "md"])
    if uploaded_file:
        if st.button("Ingest Document"):
            if not st.session_state.api_key and not st.secrets.get("GOOGLE_API_KEY"):
                 st.error("Please provide an API Key first.")
            else:
                with st.spinner("Processing..."):
                    try:
                        doc_data = process_upload(uploaded_file)
                        if doc_data["content"]:
                            structure = ai.extract_structure(doc_data["content"])
                            gm.add_document(doc_data["id"], doc_data["filename"], doc_data["upload_date"], doc_data["file_type"], doc_data["content"])
                            topic_map = {} 
                            for entity in structure.get("entities", []):
                                tid = str(uuid.uuid4())
                                gm.add_topic(tid, entity["name"], entity.get("description", ""), entity.get("type", "Concept"))
                                gm.link_document_topic(doc_data["id"], tid)
                                topic_map[entity["name"]] = tid
                            for rel in structure.get("relationships", []):
                                src = topic_map.get(rel["source"])
                                tgt = topic_map.get(rel["target"])
                                if src and tgt: gm.link_topics(src, tgt)
                            st.success(f"Ingested {doc_data['filename']}")
                    except Exception as e:
                        st.error(f"Ingestion failed: {e}")

    # Node Actions
    if st.session_state.context_nodes:
        st.divider()
        st.header("Node Management")
        
        # Multi-selection Actions
        if len(st.session_state.context_nodes) == 2:
            st.subheader("Link Nodes")
            if st.button("Connect Nodes", type="primary"):
                try:
                    gm.create_manual_link(st.session_state.context_nodes[0], st.session_state.context_nodes[1])
                    st.success("Connected!")
                    st.rerun()
                except Exception as e: st.error(f"Failed: {e}")

        # Single-selection Actions
        if len(st.session_state.context_nodes) == 1:
            nid = st.session_state.context_nodes[0]
            st.subheader("Edit Node")
            current_name = gm.get_node_name(nid)
            new_name = st.text_input("Name", value=current_name)
            new_color = st.color_picker("Color", value="#34A853")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Update"):
                    gm.update_node(nid, new_name, new_color)
                    st.rerun()
            with col2:
                if st.button("Delete Node", type="primary"):
                    gm.delete_node(nid)
                    st.session_state.context_nodes = []
                    st.rerun()
            
            # View Content
            st.divider()
            with st.expander("View Node Content", expanded=True):
                content = gm.get_document_content(nid)
                if content:
                    st.markdown(content[:3000] + ("..." if len(content)>3000 else ""))
                else:
                    desc = gm.get_topic_details(nid)
                    st.markdown(desc if desc else "No content available.")

    st.divider()
    if st.button("Clear Selection"):
        st.session_state.context_nodes = []
        st.rerun()

# --- LAYOUT ---
# Toggle Fullscreen
if st.button("Toggle Graph Fullscreen" if not st.session_state.fullscreen_graph else "Exit Fullscreen"):
    st.session_state.fullscreen_graph = not st.session_state.fullscreen_graph
    st.rerun()

if st.session_state.fullscreen_graph:
    st.subheader("Knowledge Graph (Fullscreen)")
    nodes, edges = gm.get_graph_data()
    if not nodes.empty:
        sel = render_graph(nodes, edges)
        if sel:
            sel_nodes = [n['id'] if isinstance(n, dict) else n for n in sel.get('nodes', [])]
            sel_nodes = [n['data']['id'] if isinstance(n, dict) and 'data' in n else n for n in sel.get('nodes', [])]
            # Normalize parsing
            final_sel = []
            for n in sel.get('nodes', []):
                if isinstance(n, str): final_sel.append(n)
                elif isinstance(n, dict) and 'data' in n: final_sel.append(n['data']['id'])
                elif isinstance(n, dict) and 'id' in n: final_sel.append(n['id'])
            
            if final_sel != st.session_state.context_nodes:
                st.session_state.context_nodes = final_sel
                st.rerun()
else:
    col_graph, col_chat = st.columns([3, 2])
    
    with col_graph:
        st.subheader("Knowledge Graph")
        nodes, edges = gm.get_graph_data()
        if not nodes.empty:
            sel = render_graph(nodes, edges)
            if sel:
                final_sel = []
                for n in sel.get('nodes', []):
                    if isinstance(n, str): final_sel.append(n)
                    elif isinstance(n, dict) and 'data' in n: final_sel.append(n['data']['id'])
                    elif isinstance(n, dict) and 'id' in n: final_sel.append(n['id'])
                
                if final_sel != st.session_state.context_nodes:
                    st.session_state.context_nodes = final_sel
                    st.rerun()
        else:
            st.info("Graph empty.")

    with col_chat:
        st.subheader("Empathic Chat")
        chat_container = st.container(height=500)
        
        with chat_container:
            for msg in st.session_state.history:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
        
        if prompt := st.chat_input("Ask Nexus..."):
            if not st.session_state.api_key and not st.secrets.get("GOOGLE_API_KEY"):
                st.error("API Key missing.")
            else:
                st.session_state.history.append({"role": "user", "content": prompt})
                with chat_container:
                    with st.chat_message("user"): st.markdown(prompt)
                
                # Context
                ctx = []
                for nid in st.session_state.context_nodes:
                    c = gm.get_document_content(nid)
                    if c: ctx.append(f"Doc: {c[:2000]}")
                    else: 
                        t = gm.get_topic_details(nid)
                        if t: ctx.append(f"Topic: {t}")
                
                with chat_container:
                    with st.chat_message("assistant"):
                        with st.spinner("Thinking..."):
                            resp = ai.chat_with_empathy(prompt, st.session_state.history, ctx)
                            st.markdown(resp)
                            # Save Answer Option
                            st.session_state.last_answer = resp
                
                st.session_state.history.append({"role": "assistant", "content": resp})
                st.rerun()

        # Save Answer UI
        if "last_answer" in st.session_state and st.session_state.last_answer:
            if st.button("Save Last Answer as Note"):
                try:
                    note_id = gm.add_note(st.session_state.last_answer, st.session_state.context_nodes)
                    st.success("Saved as Note!")
                    del st.session_state.last_answer
                    st.rerun()
                except Exception as e:
                    st.error(f"Save failed: {e}")

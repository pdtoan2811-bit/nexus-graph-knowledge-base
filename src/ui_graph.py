import streamlit as st
from st_cytoscape import cytoscape

def render_graph(nodes_df, edges_df):
    elements = []
    
    if not nodes_df.empty:
        for _, row in nodes_df.iterrows():
            # Determine color
            color = row['color'] if pd.notna(row['color']) else None
            if not color:
                if row['type'] == 'Document': color = "#4285F4"
                elif row['type'] == 'Topic': color = "#34A853"
                elif row['type'] == 'Note': color = "#F06292"
                else: color = "#999"
            
            elements.append({
                "data": {
                    "id": row["id"],
                    "label": row["label"],
                    "type": row["type"],
                    "color": color
                }
            })

    if not edges_df.empty:
        src_col = "a.id" if "a.id" in edges_df.columns else edges_df.columns[0]
        tgt_col = "b.id" if "b.id" in edges_df.columns else edges_df.columns[1]

        for _, row in edges_df.iterrows():
            elements.append({
                "data": {
                    "source": row[src_col],
                    "target": row[tgt_col]
                }
            })

    stylesheet = [
        {
            "selector": "node",
            "style": {
                "label": "data(label)",
                "width": 20,
                "height": 20,
                "background-color": "data(color)",
                "color": "#fff",
                "text-valign": "center",
                "text-halign": "center",
                "font-size": "10px"
            }
        },
        {
            "selector": "edge",
            "style": {
                "width": 1,
                "line-color": "#ccc",
                "target-arrow-shape": "none",
                "curve-style": "bezier"
            }
        },
        {
            "selector": ":selected",
            "style": {
                "background-color": "#F4B400",
                "border-width": 2,
                "border-color": "#fff"
            }
        }
    ]

    layout = {"name": "cose", "animate": False}

    return cytoscape(
        elements,
        stylesheet,
        layout=layout,
        key="nexus_graph",
        height="100%" if st.session_state.get("fullscreen_graph") else "600px",
        selection_type="multiple",
        user_zooming_enabled=True,
        user_panning_enabled=True
    )

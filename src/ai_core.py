import google.generativeai as genai
import os
import json
import streamlit as st
import time

def configure_genai():
    # Priority: 1. Session State (Manual Input), 2. Environment Var, 3. Secrets
    api_key = None
    
    if "api_key" in st.session_state and st.session_state.api_key:
        api_key = st.session_state.api_key
    elif os.getenv("GOOGLE_API_KEY"):
        api_key = os.getenv("GOOGLE_API_KEY")
    elif "GOOGLE_API_KEY" in st.secrets:
        api_key = st.secrets["GOOGLE_API_KEY"]
    
    if api_key:
        try:
            genai.configure(api_key=api_key)
            return True
        except Exception as e:
            print(f"Failed to configure GenAI: {e}")
            return False
    return False

class AICore:
    def __init__(self):
        if not configure_genai():
            # Only show warning if no key found anywhere
            pass
        
        # Using 2.5 Flash as strictly requested by user
        self.model_structural = genai.GenerativeModel('gemini-2.5-flash')
        
        # Using 2.5 Flash for chat
        self.model_interaction = genai.GenerativeModel('gemini-2.5-flash') 

    def extract_structure(self, text):
        prompt = """
        You are a Technical Analyst. Extract all technical entities (Modules, APIs, Rules, Concepts) from this text. 
        Output STRICT VALID JSON format with the following structure:
        {
            "entities": [
                {"name": "Entity Name", "type": "Module|API|Rule|Concept", "description": "Short summary"}
            ],
            "relationships": [
                {"source": "Entity Name", "target": "Entity Name", "type": "DEPENDS_ON|CALLS|RELATED_TO"}
            ]
        }
        Do not include markdown formatting (like ```json). Just the raw JSON string.
        """
        
        # Retry logic
        for _ in range(3):
            try:
                response = self.model_structural.generate_content([prompt, text], generation_config={"response_mime_type": "application/json"})
                return json.loads(response.text)
            except Exception as e:
                time.sleep(1)
                continue
        
        return {"entities": [], "relationships": []}

    def chat_with_empathy(self, query, history, context_nodes_content):
        # context_nodes_content is a list of strings (content of selected nodes)
        system_prompt = """
        You are Nexus, a Senior Architect helping a developer navigate a difficult, unempathic legacy codebase.
        * Be patient and insightful.
        * When answering, explicitly mention which document or node your info comes from.
        * If the user selected specific nodes in the graph, prioritize that context.
        * Suggest connections the user might have missed.
        """
        
        context_str = "\n---\n".join(context_nodes_content)
        
        full_prompt = f"SYSTEM: {system_prompt}\n\nACTIVE CONTEXT (from Graph Selection):\n{context_str}\n\nUSER QUERY: {query}"
        
        try:
            response = self.model_interaction.generate_content(full_prompt)
            return response.text
        except Exception as e:
            return f"Error communicating with AI: {str(e)}"

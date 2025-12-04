# Nexus Implementation Plan

Based on "Building a Local AI Knowledge Graph - SRS document.txt", this document outlines the step-by-step implementation plan for Nexus, a local, AI-driven application designed to transform static technical documentation into a dynamic, queryable Knowledge Graph (KG).

## Phase 1: Project Setup & "The Brain" (KuzuDB)

**Goal:** Initialize the environment and the graph storage.

### 1. Directory Structure

```text
nexus/
├── .cursorrules           # AI Instructions
├── .streamlit/
│   └── secrets.toml       # API Keys
├── data/
│   └── raw/               # PDF/Document storage
├── kuzu_db/               # Graph Database files (auto-generated)
├── src/
│   ├── ingestion.py       # PDF -> Text -> Chunks
│   ├── graph_ops.py       # KuzuDB CRUD operations
│   ├── ai_core.py         # Gemini 1.5 & 2.5 interfaces
│   └── ui_graph.py        # Cytoscape logic
└── app.py                 # Main Streamlit Entry
```

### 2. Dependencies

Install the following Python packages:
- `streamlit`
- `kuzu`
- `llama-index`
- `google-genai`
- `st-cytoscape`
- `pandas`
- `python-dotenv` (recommended for environment variables)

---

## Phase 2: The Ingestion Pipeline (Gemini 1.5 Pro)

**Goal:** Turn PDFs into Graph Nodes.

### Step 1: Document Parsing
- **File:** `src/ingestion.py`
- **Action:** Implement functions to read files (PDF, Markdown, etc.).
- **Tools:** Use `LlamaParse` or `PyMuPDF` to read files and extract text while preserving structure.

### Step 2: Structure Extraction
- **File:** `src/ai_core.py`
- **Function:** `extract_structure(text)`
- **Model:** `gemini-1.5-pro`
- **Task:** Extract technical entities (Modules, Rules, APIs) and output as JSON.

### Step 3: Graph Persistence
- **File:** `src/graph_ops.py`
- **Action:**
    - Initialize KuzuDB database at `./kuzu_db`.
    - Create `Document` and `Topic` node tables.
    - Implement `add_document_and_topics` to insert data and link Topics to Documents.

---

## Phase 3: The Interactive Graph (UI/UX)

**Goal:** "Select nodes -> Add to Chat."

### Step 1: Graph Rendering
- **File:** `src/ui_graph.py`
- **Function:** `render_graph()`
- **Action:**
    - Query KuzuDB for all nodes and edges.
    - Convert data to Cytoscape JSON format.
    - Render using `st-cytoscape`.

### Step 2: Selection Logic
- **File:** `app.py` / `src/ui_graph.py`
- **Logic:**
    - Capture selection events from `st_cytoscape`.
    - Store selected node IDs in `st.session_state['context_nodes']`.
    - Display a "Context Active" indicator in the sidebar.

### Step 3: Edit Mode
- **Action:** Add controls to toggle between panning/zooming and box selection/edge drawing.

---

## Phase 4: The Empathic Chat (Gemini 2.5 Pro)

**Goal:** The actual conversation.

### Step 1: Chat Logic
- **File:** `src/ai_core.py`
- **Function:** `chat_with_empathy(query, history, context_nodes)`

### Step 2: Retrieval Logic
- **Action:**
    - If `context_nodes` are present, fetch their full text content from KuzuDB immediately.
    - Perform standard RAG search/vector search for other relevant info if needed.

### Step 3: Generation Logic
- **Model:** `gemini-2.5-pro`
- **Prompt:** Combine System Persona + Context (from graph selection) + User Query.
- **Persona:** "Empathetic Senior Architect" who acknowledges complexity and specific documents.

---

## Appendix: .cursorrules Configuration

To facilitate development with Cursor, create a `.cursorrules` file with the following content:

```markdown
# .cursorrules - Nexus Project

## Project Identity
Name: Nexus
Type: Local Knowledge Graph RAG
Stack: Streamlit, KuzuDB, Google Gemini (Dual Model), LlamaIndex.

## Architecture Constraints
1. **Dual Model Strategy:**
   * Use `gemini-1.5-pro` ONLY for heavy lifting: Ingestion, Entity Extraction, Link Prediction.
   * Use `gemini-2.5-pro` ONLY for user interaction: Chat generation, Empathy injection, Final reasoning.

2. **Graph Interaction:**
   * The Graph is the primary navigation tool.
   * Use `st-cytoscape` for rendering.
   * Selected nodes in the graph MUST be injected into the `st.session_state` and used as context for the next chat message.

## Coding Standards
* **KuzuDB:** Always use parameterized Cypher queries. Do not concatenate strings for queries.
* **Streamlit:** Use `st.session_state` to manage the list of "Selected Context Nodes" across re-runs.
* **Error Handling:** Wrap all Gemini API calls in retry logic (exponential backoff).

## Empathy Persona (System Prompt for Gemini 2.5 Pro)
"You are Nexus, a Senior Architect helping a developer navigate a difficult, unempathic legacy codebase.
* Be patient and insightful.
* When answering, explicitly mention which document or node your info comes from.
* If the user selected specific nodes in the graph, prioritize that context.
* Suggest connections the user might have missed."
```


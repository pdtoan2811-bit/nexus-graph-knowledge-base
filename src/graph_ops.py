import kuzu
import pandas as pd
import time
import uuid

class GraphManager:
    def __init__(self, db_path="./kuzu_db"):
        self.db_path = db_path
        self.conn = None
        self.db = None
        
        # Attempt to initialize with retries for lock issues
        max_retries = 3
        for attempt in range(max_retries):
            try:
                self.db = kuzu.Database(db_path)
                self.conn = kuzu.Connection(self.db)
                self._ensure_schema()
                break
            except RuntimeError as e:
                if "lock" in str(e).lower() and attempt < max_retries - 1:
                    print(f"Database locked, retrying in 1s... ({attempt+1}/{max_retries})")
                    time.sleep(1)
                else:
                    print(f"Critical DB Error: {e}")
                    if "lock" in str(e).lower():
                        raise e
                    break

    def _ensure_schema(self):
        if not self.conn:
            return

        existing_tables = {}
        try:
            tables_result = self.conn.execute("CALL show_tables() RETURN *")
            while tables_result.has_next():
                row = tables_result.get_next()
                if len(row) >= 2:
                    existing_tables[row[0]] = row[1]
        except Exception as e:
            print(f"Warning: Could not fetch existing tables: {e}")
            self._fallback_init_schema()
            return

        if "Document" not in existing_tables:
            self.conn.execute("CREATE NODE TABLE Document(id STRING, filename STRING, upload_date STRING, file_type STRING, content STRING, color STRING, PRIMARY KEY (id))")
        
        if "Topic" not in existing_tables:
            self.conn.execute("CREATE NODE TABLE Topic(id STRING, name STRING, description STRING, type STRING, color STRING, PRIMARY KEY (id))")
            
        # Add Note node for saving AI answers
        if "Note" not in existing_tables:
            self.conn.execute("CREATE NODE TABLE Note(id STRING, content STRING, created_at STRING, color STRING, PRIMARY KEY (id))")

        link_tables = ["LINK_DD", "LINK_DT", "LINK_TD", "LINK_TT", "LINK_DN", "LINK_TN", "LINK_NN"]
        # DD: Doc-Doc, DT: Doc-Topic, DN: Doc-Note, etc.
        # We lazily create them or ensure them here. 
        # For simplicity in this update, we rely on lazy creation in create_manual_link/create_note
        # But creating schema upfront is better practice.
        
        # Legacy checks
        if "LINKS_TO" not in existing_tables:
            try: self.conn.execute("CREATE REL TABLE LINKS_TO(FROM Document, TO Topic)")
            except: pass
        if "RELATED_TO" not in existing_tables:
            try: self.conn.execute("CREATE REL TABLE RELATED_TO(FROM Topic, TO Topic)")
            except: pass

    def _fallback_init_schema(self):
        try: self.conn.execute("CREATE NODE TABLE Document(id STRING, filename STRING, upload_date STRING, file_type STRING, content STRING, color STRING, PRIMARY KEY (id))")
        except: pass
        try: self.conn.execute("CREATE NODE TABLE Topic(id STRING, name STRING, description STRING, type STRING, color STRING, PRIMARY KEY (id))")
        except: pass
        try: self.conn.execute("CREATE NODE TABLE Note(id STRING, content STRING, created_at STRING, color STRING, PRIMARY KEY (id))")
        except: pass

    # --- CRUD ---

    def add_document(self, doc_id, filename, upload_date, file_type, content):
        self.conn.execute(
            "MERGE (d:Document {id: $id, filename: $filename, upload_date: $upload_date, file_type: $file_type, content: $content})",
            {"id": doc_id, "filename": filename, "upload_date": upload_date, "file_type": file_type, "content": content}
        )

    def add_topic(self, topic_id, name, description, topic_type):
        self.conn.execute(
            "MERGE (t:Topic {id: $id, name: $name, description: $description, type: $type})",
            {"id": topic_id, "name": name, "description": description, "type": topic_type}
        )
        
    def add_note(self, content, context_node_ids=[]):
        note_id = str(uuid.uuid4())
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self.conn.execute(
            "CREATE (n:Note {id: $id, content: $content, created_at: $time, color: '#F06292'})",
            {"id": note_id, "content": content, "time": timestamp}
        )
        
        # Link to context
        for nid in context_node_ids:
            try:
                self.create_manual_link(nid, note_id)
            except: pass
        return note_id

    def delete_node(self, node_id):
        # Check type
        label = self._get_node_label(node_id)
        if label:
            self.conn.execute(f"MATCH (n:{label} {{id: $id}}) DETACH DELETE n", {"id": node_id})

    def update_node(self, node_id, new_name=None, new_color=None):
        label = self._get_node_label(node_id)
        if not label: return

        if new_name:
            # Check if property exists (Document uses filename, Topic uses name)
            prop = "filename" if label == "Document" else "name"
            # Note uses content, usually we don't rename notes this way, but let's support name for consistency if we add title later.
            if label == "Note": return # Notes are content-based
            
            self.conn.execute(f"MATCH (n:{label} {{id: $id}}) SET n.{prop} = $val", {"id": node_id, "val": new_name})
            
        if new_color:
            # We need to ensure 'color' column exists. In _ensure_schema we added it for new tables.
            # For existing tables without 'color' column, this might fail unless we ALTER table.
            # Kuzu ALTER TABLE ADD property support check?
            # Assuming we can SET it if schema allows.
            try:
                self.conn.execute(f"MATCH (n:{label} {{id: $id}}) SET n.color = $val", {"id": node_id, "val": new_color})
            except:
                # Attempt migration for color
                try:
                    self.conn.execute(f"ALTER TABLE {label} ADD color STRING DEFAULT NULL")
                    self.conn.execute(f"MATCH (n:{label} {{id: $id}}) SET n.color = $val", {"id": node_id, "val": new_color})
                except: pass

    def link_document_topic(self, doc_id, topic_id):
        self.conn.execute(
            "MATCH (d:Document {id: $doc_id}), (t:Topic {id: $topic_id}) MERGE (d)-[:LINKS_TO]->(t)",
            {"doc_id": doc_id, "topic_id": topic_id}
        )
        
    def link_topics(self, topic_a_id, topic_b_id):
         self.conn.execute(
            "MATCH (a:Topic {id: $a_id}), (b:Topic {id: $b_id}) MERGE (a)-[:RELATED_TO]->(b)",
            {"a_id": topic_a_id, "b_id": topic_b_id}
        )

    def create_manual_link(self, source_id, target_id):
        src_label = self._get_node_label(source_id)
        tgt_label = self._get_node_label(target_id)
        
        if not src_label or not tgt_label: return

        # Dynamic Table Name: LINK_SrcFirstLetter_TgtFirstLetter (e.g. LINK_DT)
        # D=Document, T=Topic, N=Note
        s_char = src_label[0]
        t_char = tgt_label[0]
        table_name = f"LINK_{s_char}{t_char}"

        try:
            query = f"MATCH (a:{src_label} {{id: $src_id}}), (b:{tgt_label} {{id: $tgt_id}}) MERGE (a)-[:{table_name}]->(b)"
            self.conn.execute(query, {"src_id": source_id, "tgt_id": target_id})
        except Exception as e:
            try:
                self.conn.execute(f"CREATE REL TABLE {table_name}(FROM {src_label} TO {tgt_label})")
                self.conn.execute(query, {"src_id": source_id, "tgt_id": target_id})
            except:
                raise e

    def _get_node_label(self, node_id):
        for label in ["Document", "Topic", "Note"]:
            try:
                if self.conn.execute(f"MATCH (n:{label} {{id: $id}}) RETURN count(*)", {"id": node_id}).get_next()[0] > 0:
                    return label
            except: pass
        return None

    def get_document_content(self, doc_id):
        # Try fetching content from Document or Note
        label = self._get_node_label(doc_id)
        if label == "Document":
            res = self.conn.execute("MATCH (d:Document {id: $id}) RETURN d.content", {"id": doc_id})
            if res.has_next(): return res.get_next()[0]
        elif label == "Note":
            res = self.conn.execute("MATCH (n:Note {id: $id}) RETURN n.content", {"id": doc_id})
            if res.has_next(): return res.get_next()[0]
        return ""

    def get_topic_details(self, topic_id):
        try:
            result = self.conn.execute("MATCH (t:Topic {id: $id}) RETURN t.description", {"id": topic_id})
            if result.has_next():
                return result.get_next()[0]
        except:
            pass
        return ""

    def get_node_name(self, node_id):
        label = self._get_node_label(node_id)
        if label == "Document":
            res = self.conn.execute("MATCH (d:Document {id: $id}) RETURN d.filename", {"id": node_id})
            if res.has_next(): return res.get_next()[0]
        elif label == "Topic":
            res = self.conn.execute("MATCH (t:Topic {id: $id}) RETURN t.name", {"id": node_id})
            if res.has_next(): return res.get_next()[0]
        elif label == "Note":
            return "AI Note"
        return "Unknown Node"

    def get_graph_data(self):
        # Fetch nodes
        nodes = []
        try:
            df = self.conn.execute("MATCH (d:Document) RETURN d.id, d.filename, d.file_type, d.color").get_as_df()
            df['type'] = 'Document'
            df.rename(columns={'d.id': 'id', 'd.filename': 'label', 'd.file_type': 'info', 'd.color': 'color'}, inplace=True)
            nodes.append(df)
        except: pass
        
        try:
            df = self.conn.execute("MATCH (t:Topic) RETURN t.id, t.name, t.type, t.color").get_as_df()
            df['type'] = 'Topic'
            df.rename(columns={'t.id': 'id', 't.name': 'label', 't.type': 'info', 't.color': 'color'}, inplace=True)
            nodes.append(df)
        except: pass

        try:
            df = self.conn.execute("MATCH (n:Note) RETURN n.id, n.content, n.created_at, n.color").get_as_df()
            df['type'] = 'Note'
            df['label'] = 'AI Note' # Placeholder title
            df.rename(columns={'n.id': 'id', 'n.content': 'info', 'n.created_at': 'meta', 'n.color': 'color'}, inplace=True)
            nodes.append(df)
        except: pass

        all_nodes = pd.concat(nodes, ignore_index=True) if nodes else pd.DataFrame()

        # Fetch edges
        edges = []
        # Get all rel tables
        rel_tables = ["LINKS_TO", "RELATED_TO", "LINK_DD", "LINK_DT", "LINK_TD", "LINK_TT", "LINK_DN", "LINK_TN", "LINK_NN", "LINK_ND", "LINK_NT"]
        for r in rel_tables:
            try:
                df = self.conn.execute(f"MATCH (a)-[:{r}]->(b) RETURN a.id, b.id").get_as_df()
                if not df.empty: edges.append(df)
            except: pass
            
        all_edges = pd.concat(edges, ignore_index=True).drop_duplicates() if edges else pd.DataFrame(columns=["a.id", "b.id"])
            
        return all_nodes, all_edges

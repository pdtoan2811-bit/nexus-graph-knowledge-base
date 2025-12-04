import kuzu
import os

DB_PATH = "./kuzu_db"

def repair():
    print(f"--- Nexus Database Repair Tool ---")
    print(f"Target Database: {DB_PATH}")
    
    if not os.path.exists(DB_PATH):
        print("❌ Database folder does not exist. Run the app once to create it.")
        return

    try:
        db = kuzu.Database(DB_PATH)
        conn = kuzu.Connection(db)
        print("✅ Connection successful.")
    except Exception as e:
        print(f"❌ Could not connect to DB: {e}")
        return

    # 1. List Tables
    print("\n--- Existing Tables ---")
    existing_tables = []
    try:
        # Try standard show_tables
        results = conn.execute("CALL show_tables() RETURN *")
        while results.has_next():
            row = results.get_next()
            print(f"Found table: {row}")
            if len(row) > 0:
                existing_tables.append(row[1]) # Index 1 is table name in newer Kuzu versions, but usually name is index 1
                # Based on user screenshot: [0, 'Document', 'NODE'...] -> Name is Index 1
    except Exception as e:
        print(f"⚠️ Could not list tables: {e}")

    # 2. Repair Schema
    print("\n--- Repairing Schema ---")
    
    # CONNECTED_TO
    # Based on KuzuDB docs, correct syntax for multiple FROM/TO is simpler or requires specific format.
    # But actually, Kuzu only supports ONE pair of src/dst types per Rel Table in older versions, 
    # OR we use FROM src TO dst syntax repeatedly? 
    # Wait, KuzuDB documentation says: CREATE REL TABLE Follows(FROM User TO User, FROM User TO City)
    # The error says "extraneous input ',' expecting SP"
    # This might be a syntax parser issue or Kuzu version difference.
    
    # WORKAROUND: Create separate tables if multi-type fails, OR try minimal syntax.
    # Let's try creating specific link tables which is safer.
    
    # We will create specific link tables for the "Universal" link:
    # LINK_DOC_DOC, LINK_DOC_TOPIC, LINK_TOPIC_DOC, LINK_TOPIC_TOPIC
    # And update GraphManager to query all of them.
    
    print("Strategy: Creating specific relationship tables to avoid syntax errors.")
    
    rel_tables = {
        "LINK_DD": "FROM Document TO Document",
        "LINK_DT": "FROM Document TO Topic",
        "LINK_TD": "FROM Topic TO Document",
        "LINK_TT": "FROM Topic TO Topic"
    }

    for table_name, definition in rel_tables.items():
        try:
            conn.execute(f"CREATE REL TABLE {table_name}({definition})")
            print(f"✅ Created '{table_name}'")
        except Exception as e:
             if "exists" in str(e).lower():
                 print(f"OK: '{table_name}' exists.")
             else:
                 print(f"⚠️ Failed '{table_name}': {e}")

    print("\n--- Repair Complete ---")
    print("Please restart the Nexus app (run_nexus.bat).")

if __name__ == "__main__":
    repair()

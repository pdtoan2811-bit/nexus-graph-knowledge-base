import os
from datetime import datetime
import uuid
import pymupdf
import streamlit as st

def read_pdf(file_path):
    try:
        doc = pymupdf.open(file_path)
        text = ""
        for page in doc:
            text += page.get_text()
        return text
    except Exception as e:
        st.error(f"Error reading PDF: {e}")
        return ""

def process_upload(uploaded_file, save_dir="./data/raw"):
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)
        
    file_path = os.path.join(save_dir, uploaded_file.name)
    
    # Save file
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    
    # Extract text
    text = ""
    if uploaded_file.name.lower().endswith(".pdf"):
        text = read_pdf(file_path)
    else:
        # Fallback for txt, md
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
        except:
            st.error("Unsupported file encoding or format.")

    doc_id = str(uuid.uuid4())
    
    return {
        "id": doc_id,
        "filename": uploaded_file.name,
        "upload_date": datetime.now().isoformat(),
        "file_type": uploaded_file.name.split('.')[-1],
        "content": text
    }

"""RAG service: Document processing and embedding."""
import os
import re
from typing import List, Optional

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from ai_engine.db.vector_store import get_documents_store, save_documents_store


def split_by_german_legal_structure(documents: List[Document]) -> List[Document]:
    """
    Hybrid Splitter for German Law:
    Step 1: Split by legal hierarchy (§ → Abs. → Nr.)
    Step 2: Apply RecursiveCharacterTextSplitter on large sections
    """
    # Legal structure patterns (German law hierarchy)
    # § 433, Abs. 1, Nr. 2
    legal_patterns = [
        r'\n\n§\s*\d+[a-z]?',  # § 433, § 433a
        r'\n§\s*\d+[a-z]?',  # § 433
        r'\n\nAbs\.\s*\d+[a-z]?',  # Abs. 1, Abs. 1a
        r'\nAbs\.\s*\d+[a-z]?',  # Abs. 1
        r'\n\nNr\.\s*\d+[a-z]?',  # Nr. 1
        r'\nNr\.\s*\d+[a-z]?',  # Nr. 1
        r'\n\nArt\.\s*\d+[a-z]?',  # Art. 1 (EU law)
        r'\nArt\.\s*\d+[a-z]?',  # Art. 1
    ]

    # Combine patterns into one regex
    combined_pattern = '|'.join(f'({p})' for p in legal_patterns)
    splitter_regex = re.compile(combined_pattern, re.IGNORECASE)

    # Step 2: Recursive splitter for large chunks
    recursive_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1500,
        chunk_overlap=100,
        separators=[
            "\n\n",  # Paragraph breaks
            "\n",  # Line breaks
            ". ",  # Sentences
            " ",  # Words
            ""
        ],
        length_function=len,
    )

    final_chunks = []

    for doc in documents:
        text = doc.page_content
        metadata = doc.metadata.copy()

        # Step 1: Split by legal structure
        splits = splitter_regex.split(text)

        # Clean up splits (remove None and empty strings)
        splits = [s for s in splits if s and s.strip()]

        if len(splits) <= 1:
            # No legal structure found, use whole text
            splits = [text]

        # Step 2: Process each legal unit
        for i, section in enumerate(splits):
            section = section.strip()
            if not section:
                continue

            # Detect legal unit type for metadata
            unit_type = "text"
            unit_num = ""
            if re.match(r'^§\s*\d+', section, re.IGNORECASE):
                unit_type = "paragraph"  # §
                unit_num = re.match(r'^§\s*(\d+[a-z]?)', section, re.IGNORECASE).group(1)
            elif re.match(r'^Abs\.\s*\d+', section, re.IGNORECASE):
                unit_type = "absatz"  # Abs.
                unit_num = re.match(r'^Abs\.\s*(\d+[a-z]?)', section, re.IGNORECASE).group(1)
            elif re.match(r'^Nr\.\s*\d+', section, re.IGNORECASE):
                unit_type = "nummer"  # Nr.
                unit_num = re.match(r'^Nr\.\s*(\d+[a-z]?)', section, re.IGNORECASE).group(1)
            elif re.match(r'^Art\.\s*\d+', section, re.IGNORECASE):
                unit_type = "article"  # Art.
                unit_num = re.match(r'^Art\.\s*(\d+[a-z]?)', section, re.IGNORECASE).group(1)

            # If section is too large, apply recursive splitter
            if len(section) > 2000:
                sub_docs = recursive_splitter.split_documents([
                    Document(page_content=section, metadata=metadata)
                ])
                for sub_doc in sub_docs:
                    sub_doc.metadata.update({
                        "legal_unit": unit_type,
                        "unit_number": unit_num,
                        "chunk_index": i
                    })
                    final_chunks.append(sub_doc)
            else:
                # Keep as-is (optimal legal unit)
                final_chunks.append(Document(
                    page_content=section,
                    metadata={
                        **metadata,
                        "legal_unit": unit_type,
                        "unit_number": unit_num,
                        "chunk_index": i
                    }
                ))

    return final_chunks


def load_and_embed_file(file_path: str, file_id: Optional[str] = None) -> dict:
    """
    Load a file, split into chunks, embed, and save to vector store.

    Args:
        file_path: Path to the file (txt, pdf, etc.)
        file_id: Optional file ID from database

    Returns:
        dict with status and chunk count
    """
    # Read file content
    if file_path.endswith('.pdf'):
        try:
            from langchain_community.document_loaders import PyPDFLoader
            loader = PyPDFLoader(file_path)
            documents = loader.load()
            for doc in documents:
                doc.metadata["source"] = os.path.basename(file_path)
        except Exception as e:
            return {"error": f"PDF processing failed: {str(e)}"}
    else:
        # Text files
        with open(file_path, 'r', encoding='utf-8') as f:
            text = f.read()
        documents = [Document(page_content=text, metadata={"source": os.path.basename(file_path)})]

    # Add file_id to metadata if provided
    if file_id:
        for doc in documents:
            doc.metadata["file_id"] = file_id

    # Hybrid Split: Legal structure (§ → Abs. → Nr.) then RecursiveTextSplitter
    chunks = split_by_german_legal_structure(documents)

    # Get vector store and add documents
    vector_store = get_documents_store()
    vector_store.add_documents(chunks)

    # Save index
    save_documents_store(vector_store)

    return {
        "status": "success",
        "chunks_added": len(chunks),
        "file_path": file_path,
        "file_id": file_id,
    }

from langchain_core.tools import BaseTool, tool

from ai_engine.services.ai_service import retrieve_context_docs


@tool()
def search_german_legal_documents(query: str) -> str:
    """
    Searches a vector store of German legal documents for information relevant to a legal query.
    Input should be a concise, specific legal question or keyword.
    Use this tool ONLY if the user's question clearly requires specific German legal context
    that is not provided in the current conversation history or uploaded file content.
    Returns a formatted string of relevant legal documents or "No relevant German legal documents found."
    """
    try:
        docs = retrieve_context_docs(query)
    except Exception:
        return "Legal document search is temporarily unavailable (vector store offline). Answer based on your general knowledge."

    if not docs:
        return "No relevant German legal documents found."
    formatted_docs = []
    for i, doc in enumerate(docs, 1):
        source = doc.metadata.get('source', 'Unknown')
        legal_unit = doc.metadata.get('legal_unit', 'N/A')
        content = doc.page_content.strip()
        formatted_docs.append(f"--- Legal Document {i} [{legal_unit}] (Source: {source}) ---\n{content}")
    return "\n\n".join(formatted_docs)


search_german_legal_documents: BaseTool

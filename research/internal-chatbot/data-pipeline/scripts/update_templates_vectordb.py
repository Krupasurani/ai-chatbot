#!/usr/bin/env python3
"""
Update vector database with templates.json data.
"""

import os
import sys
import json
from pathlib import Path
from typing import List

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent.parent / "backend"))

from langchain.schema import Document
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from app.core.vector_store import VectorStore
from utils.chunker import DocumentChunker


def load_templates(file_path: str) -> List[Document]:
    """
    Load templates from JSON file and convert to documents.
    
    Args:
        file_path: Path to templates.json
        
    Returns:
        List of documents
    """
    print(f"Loading templates from {file_path}...")
    
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    # Handle both wrapper object and direct array
    if isinstance(data, dict) and "templates" in data:
        templates = data["templates"]
    elif isinstance(data, list):
        templates = data
    else:
        raise ValueError("Invalid templates.json format")
    
    documents = []
    for template in templates:
        # Create a comprehensive text representation of the template
        content_parts = [
            f"Template: {template.get('displayName', template.get('templateName', 'Unknown'))}",
            f"ID: {template.get('id', 'N/A')}",
            f"Platform: {template.get('platformType', template.get('platform', 'N/A'))}",
            f"Technology: {template.get('tech', template.get('technology', 'N/A'))}",
            f"Build Technology: {template.get('buildTech', 'N/A')}",
            f"Category: {template.get('category', 'N/A')}",
            f"Description: {template.get('description', 'N/A')}",
        ]
        
        # Add prerequisites
        prereqs = template.get('preRequisites', template.get('prerequisites', []))
        if prereqs:
            content_parts.append(f"Prerequisites: {', '.join(prereqs)}")
        
        # Add output components
        outputs = template.get('outputComponents', [])
        if outputs:
            content_parts.append(f"Output Components: {', '.join(outputs)}")
        
        # Add tags
        tags = template.get('tags', [])
        if tags:
            content_parts.append(f"Tags: {', '.join(tags)}")
        
        content = "\n".join(content_parts)
        
        doc = Document(
            page_content=content,
            metadata={
                "source": "templates.json",
                "template_id": template.get('id'),
                "template_name": template.get('templateName'),
                "display_name": template.get('displayName', template.get('templateName')),
                "platform": template.get('platformType', template.get('platform')),
                "technology": template.get('tech', template.get('technology')),
                "category": template.get('category'),
                "type": "template"
            }
        )
        documents.append(doc)
    
    print(f"Loaded {len(documents)} templates")
    return documents


def chunk_documents(
    documents: List[Document],
    chunk_size: int = 800,
    chunk_overlap: int = 200
) -> List[Document]:
    """
    Chunk documents into smaller pieces.
    
    Args:
        documents: List of documents to chunk
        chunk_size: Size of each chunk in tokens
        chunk_overlap: Overlap between chunks
        
    Returns:
        List of chunked documents
    """
    print(f"Chunking documents (size={chunk_size}, overlap={chunk_overlap})...")
    
    chunker = DocumentChunker(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )
    
    chunked = []
    for doc in documents:
        chunks = chunker.chunk_text(doc.page_content)
        
        for i, chunk in enumerate(chunks):
            chunked_doc = Document(
                page_content=chunk,
                metadata={
                    **doc.metadata,
                    "chunk_index": i,
                    "total_chunks": len(chunks)
                }
            )
            chunked.append(chunked_doc)
    
    print(f"Created {len(chunked)} chunks from {len(documents)} documents")
    return chunked


def update_vector_store(documents: List[Document], reset: bool = True):
    """
    Update vector store with documents.
    
    Args:
        documents: List of documents to load
        reset: Whether to reset the vector store first
    """
    print("Initializing vector store...")
    vector_store = VectorStore()
    
    if reset:
        print("Resetting vector store...")
        try:
            vector_store.delete_collection()
            print("Vector store reset complete")
            # Reinitialize
            vector_store = VectorStore()
        except Exception as e:
            print(f"Note: {str(e)}")
    
    print(f"Loading {len(documents)} documents into vector store...")
    
    batch_size = 100
    total_loaded = 0
    
    for i in range(0, len(documents), batch_size):
        batch = documents[i:i + batch_size]
        
        try:
            ids = vector_store.add_documents(batch)
            total_loaded += len(ids)
            print(f"Loaded batch {i // batch_size + 1}: {len(ids)} documents (Total: {total_loaded})")
        except Exception as e:
            print(f"Error loading batch: {str(e)}")
            continue
    
    print(f"\nSuccessfully loaded {total_loaded} documents into vector store")


def main():
    # Path to templates.json
    templates_path = Path(__file__).parent.parent.parent / "backend" / "data" / "templates.json"
    
    if not templates_path.exists():
        print(f"Error: templates.json not found at {templates_path}")
        return
    
    # Load templates
    documents = load_templates(str(templates_path))
    
    if not documents:
        print("No templates found. Exiting.")
        return
    
    # Chunk documents
    chunked_docs = chunk_documents(documents, chunk_size=800, chunk_overlap=200)
    
    # Update vector store
    update_vector_store(chunked_docs, reset=True)
    
    print("\nVector database update complete!")
    print(f"Total templates: {len(documents)}")
    print(f"Total chunks: {len(chunked_docs)}")


if __name__ == "__main__":
    main()

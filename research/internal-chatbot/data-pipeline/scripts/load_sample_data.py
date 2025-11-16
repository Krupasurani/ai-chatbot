#!/usr/bin/env python3
"""
Load sample data (org structure, policies, etc.) into ChromaDB vector store.
"""

import os
import sys
from pathlib import Path
from typing import List

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent.parent / "backend"))

from langchain.schema import Document
from langchain_community.document_loaders import TextLoader, DirectoryLoader
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from app.core.vector_store import VectorStore
from utils.chunker import DocumentChunker


def load_sample_documents(sample_data_dir: str) -> List[Document]:
    """
    Load all text documents from sample_data directory.
    
    Args:
        sample_data_dir: Path to sample_data directory
        
    Returns:
        List of loaded documents
    """
    print(f"Loading documents from {sample_data_dir}...")
    
    documents = []
    
    # Load text files (.txt, .md)
    for ext in ['txt', 'md']:
        try:
            loader = DirectoryLoader(
                sample_data_dir,
                glob=f"**/*.{ext}",
                loader_cls=TextLoader,
                show_progress=True
            )
            docs = loader.load()
            documents.extend(docs)
            print(f"Loaded {len(docs)} .{ext} files")
        except Exception as e:
            print(f"Error loading .{ext} files: {str(e)}")
    
    print(f"Total documents loaded: {len(documents)}")
    return documents


def chunk_documents(documents: List[Document], chunk_size: int = 800, chunk_overlap: int = 200) -> List[Document]:
    """
    Chunk documents into smaller pieces.
    
    Args:
        documents: List of documents to chunk
        chunk_size: Size of each chunk
        chunk_overlap: Overlap between chunks
        
    Returns:
        List of chunked documents
    """
    print(f"Chunking documents (size={chunk_size}, overlap={chunk_overlap})...")
    
    chunker = DocumentChunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    
    chunked = []
    for doc in documents:
        chunks = chunker.chunk_text(doc.page_content)
        
        for i, chunk in enumerate(chunks):
            # Preserve source file metadata
            source = doc.metadata.get('source', 'unknown')
            file_name = os.path.basename(source)
            
            chunked_doc = Document(
                page_content=chunk,
                metadata={
                    **doc.metadata,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "file_name": file_name,
                    "doc_type": "sample_data"
                }
            )
            chunked.append(chunked_doc)
    
    print(f"Created {len(chunked)} chunks from {len(documents)} documents")
    return chunked


def load_to_vector_store(documents: List[Document], reset: bool = False, batch_size: int = 100):
    """
    Load documents into vector store.
    
    Args:
        documents: List of documents to load
        reset: Whether to reset the collection first
        batch_size: Number of documents to process at once
    """
    print(f"Initializing vector store...")
    vector_store = VectorStore()
    
    if reset:
        print("Resetting vector store...")
        vector_store.delete_collection()
        # Reinitialize after deletion
        vector_store = VectorStore()
    
    print(f"Loading {len(documents)} documents in batches of {batch_size}...")
    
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
    # Path to sample_data directory
    sample_data_dir = Path(__file__).parent.parent / "sample_data"
    
    if not sample_data_dir.exists():
        print(f"Error: sample_data directory not found at {sample_data_dir}")
        return
    
    print("="*60)
    print("Loading Sample Data into Vector Store")
    print("="*60)
    print()
    
    # Load documents
    documents = load_sample_documents(str(sample_data_dir))
    
    if not documents:
        print("No documents found. Exiting.")
        return
    
    # Chunk documents
    chunked_docs = chunk_documents(documents, chunk_size=800, chunk_overlap=200)
    
    # Load into vector store (append to existing data, don't reset)
    # Set reset=True if you want to clear existing templates
    load_to_vector_store(chunked_docs, reset=False, batch_size=100)
    
    print("\n" + "="*60)
    print("Sample data loading complete!")
    print(f"Total documents: {len(documents)}")
    print(f"Total chunks: {len(chunked_docs)}")
    print("="*60)
    
    # Show what was loaded
    print("\nLoaded files:")
    sources = set()
    for doc in documents:
        source = doc.metadata.get('source', 'unknown')
        sources.add(os.path.basename(source))
    
    for source in sorted(sources):
        print(f"  - {source}")


if __name__ == "__main__":
    main()

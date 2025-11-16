#!/usr/bin/env python3
"""
Simple script to load org_structure.txt and other sample data into vector DB.
"""

import sys
from pathlib import Path
from langchain.schema import Document
from langchain_community.document_loaders import TextLoader, DirectoryLoader

# Import from app
from app.core.vector_store import VectorStore
from app.config import settings

def main():
    # Path to sample data
    sample_data_dir = Path(__file__).parent.parent / "data-pipeline" / "sample_data"
    
    print("="*60)
    print("Loading Sample Data into Vector Store")
    print("="*60)
    print(f"Source: {sample_data_dir}")
    print()
    
    if not sample_data_dir.exists():
        print(f"Error: Directory not found: {sample_data_dir}")
        return
    
    # Load all text files
    documents = []
    for txt_file in sample_data_dir.glob("*.txt"):
        try:
            loader = TextLoader(str(txt_file))
            docs = loader.load()
            documents.extend(docs)
            print(f"✓ Loaded: {txt_file.name} ({len(docs)} doc)")
        except Exception as e:
            print(f"✗ Error loading {txt_file.name}: {e}")
    
    if not documents:
        print("\nNo documents found!")
        return
    
    print(f"\nTotal documents loaded: {len(documents)}")
    print("\nAdding to vector store...")
    
    # Initialize vector store
    vector_store = VectorStore()
    
    # Add documents
    try:
        ids = vector_store.add_documents(documents)
        print(f"✓ Successfully added {len(ids)} documents")
        
        # Show new total
        total = vector_store.get_collection_count()
        print(f"\nTotal documents in vector store: {total}")
        
    except Exception as e:
        print(f"✗ Error: {e}")
        return
    
    print("\n" + "="*60)
    print("Done!")
    print("="*60)


if __name__ == "__main__":
    main()

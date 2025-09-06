#!/usr/bin/env python
# reindex.py - Script to delete and recreate vector database from documents in tempfolder

import os
import sys
import shutil
import json
from pathlib import Path
import time
import hashlib
from datetime import datetime

# Import required libraries
from custom_loaders import PyPDFLoader  # Use our custom loader that avoids pwd module
from langchain.text_splitter import CharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import CohereEmbeddings
import streamlit as st
import toml

# Constants
CHROMA_DB_DIR = "./chroma_db"
PROCESSED_FILES_TRACKER = "./.processed_pdfs.json"
TEMPFOLDER_DIR = "./tempfolder"

def load_cohere_api_key():
    """Load Cohere API key from secrets.toml file"""
    try:
        secrets = toml.load("secrets.toml")
        return secrets["cohere_apikey"], secrets.get("user_agent", "Cohere-AI-Client")
    except Exception as e:
        print(f"Error loading Cohere API key: {str(e)}")
        print("Please ensure you have a valid secrets.toml file with a cohere_apikey entry.")
        sys.exit(1)

def get_file_hash(file_path):
    """Calculate MD5 hash of a file to detect changes"""
    with open(file_path, "rb") as f:
        file_hash = hashlib.md5(f.read()).hexdigest()
    return file_hash

def delete_existing_database():
    """Delete the existing ChromaDB database and processed files tracker"""
    print(f"Checking for existing database at {CHROMA_DB_DIR}...")
    
    # Delete ChromaDB directory if it exists
    if os.path.exists(CHROMA_DB_DIR):
        print(f"Deleting existing database at {CHROMA_DB_DIR}")
        try:
            shutil.rmtree(CHROMA_DB_DIR)
            print("Database deleted successfully.")
        except Exception as e:
            print(f"Error deleting database: {str(e)}")
            return False
    else:
        print("No existing database found.")
    
    # Delete processed files tracker if it exists
    if os.path.exists(PROCESSED_FILES_TRACKER):
        print(f"Deleting processed files tracker at {PROCESSED_FILES_TRACKER}")
        try:
            os.remove(PROCESSED_FILES_TRACKER)
            print("Processed files tracker deleted successfully.")
        except Exception as e:
            print(f"Error deleting processed files tracker: {str(e)}")
    
    return True

def create_new_database():
    """Create a new ChromaDB database from PDF files in tempfolder"""
    print(f"Creating new database from documents in {TEMPFOLDER_DIR}")
    
    # Check if tempfolder directory exists
    if not os.path.exists(TEMPFOLDER_DIR):
        print(f"Error: {TEMPFOLDER_DIR} directory not found. Creating it...")
        os.makedirs(TEMPFOLDER_DIR)
        print(f"{TEMPFOLDER_DIR} directory created. Please add PDF files to this directory and run this script again.")
        return False
    
    # Get all PDF files in tempfolder
    pdf_files = list(Path(TEMPFOLDER_DIR).glob("*.pdf"))
    
    if not pdf_files:
        print(f"No PDF files found in {TEMPFOLDER_DIR}. Please add PDF files and run this script again.")
        return False
    
    print(f"Found {len(pdf_files)} PDF files to process.")
    
    # Load Cohere API key
    cohere_api_key, user_agent = load_cohere_api_key()
    
    # Initialize text splitter
    text_splitter = CharacterTextSplitter(
        chunk_size=300,
        chunk_overlap=50,
        separator="\n",
        is_separator_regex=False,
        length_function=len,
        keep_separator=True
    )
    
    # Initialize Cohere embeddings
    embeddings = CohereEmbeddings(
        model="large",
        cohere_api_key=cohere_api_key,
        user_agent=user_agent
    )
    
    # Process PDF files and create new database
    all_texts = []
    processed_files = {}
    
    for pdf_file in pdf_files:
        file_path = str(pdf_file)
        file_name = os.path.basename(file_path)
        
        print(f"Processing {file_name}...")
        
        try:
            # Calculate file hash
            current_hash = get_file_hash(file_path)
            
            # Load PDF
            loader = PyPDFLoader(file_path)  # Changed from OnlinePDFLoader
            documents = loader.load()
            
            # Split documents into chunks
            for doc in documents:
                try:
                    doc_texts = text_splitter.split_documents([doc])
                    all_texts.extend(doc_texts)
                except Exception as e:
                    print(f"Error splitting document {file_name}: {str(e)}")
            
            # Update processed files record
            processed_files[file_path] = {
                "hash": current_hash,
                "last_processed": datetime.now().isoformat()
            }
            
            print(f"Successfully processed {file_name}")
            
        except Exception as e:
            print(f"Error processing {file_name}: {str(e)}")
    
    if not all_texts:
        print("No text extracted from PDF files. Database creation failed.")
        return False
    
    print(f"Creating ChromaDB with {len(all_texts)} text chunks...")
    
    try:
        # Create ChromaDB from documents
        db = Chroma.from_documents(
            all_texts, 
            embeddings,
            persist_directory=CHROMA_DB_DIR
        )
        
        # Persist database to disk
        db.persist()
        
        # Save processed files record
        with open(PROCESSED_FILES_TRACKER, "w") as f:
            json.dump(processed_files, f)
        
        print(f"Successfully created new database at {CHROMA_DB_DIR}")
        print(f"Processed {len(pdf_files)} PDF files with {len(all_texts)} text chunks.")
        
        return True
    
    except Exception as e:
        print(f"Error creating database: {str(e)}")
        return False

def main():
    """Main function to delete and recreate the database"""
    print("=" * 50)
    print("REINDEX - Delete and recreate vector database")
    print("=" * 50)
    
    # Delete existing database
    if not delete_existing_database():
        print("Failed to delete existing database. Exiting.")
        sys.exit(1)
    
    print("\nCreating new database...")
    
    # Create new database
    if create_new_database():
        print("\nReindexing completed successfully!")
        print(f"New database created at {CHROMA_DB_DIR}")
        print("You can now run the application with the new database.")
    else:
        print("\nReindexing failed. Please check the error messages above.")

if __name__ == "__main__":
    start_time = time.time()
    main()
    end_time = time.time()
    print(f"\nTotal execution time: {end_time - start_time:.2f} seconds")

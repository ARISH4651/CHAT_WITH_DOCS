"""
Upload Documents to Firebase Script
Use this to migrate existing PDFs to Firebase Storage and Firestore
"""

import os
import sys
from rag_utility_firebase import process_document_to_firebase, list_documents_in_firebase, initialize_firebase

def upload_documents():
    """Upload all PDFs in the current directory to Firebase"""
    
    print("=" * 60)
    print("📤 Firebase Document Upload Utility")
    print("=" * 60)
    
    # Initialize Firebase
    try:
        initialize_firebase()
        print("✅ Firebase connection established\n")
    except Exception as e:
        print(f"❌ Failed to connect to Firebase: {e}")
        return
    
    # Find all PDF files in current directory
    current_dir = os.path.dirname(os.path.abspath(__file__))
    pdf_files = [f for f in os.listdir(current_dir) if f.endswith('.pdf')]
    
    if not pdf_files:
        print("⚠️  No PDF files found in current directory")
        print(f"Directory: {current_dir}")
        return
    
    print(f"Found {len(pdf_files)} PDF file(s):\n")
    for idx, pdf in enumerate(pdf_files, 1):
        print(f"  {idx}. {pdf}")
    
    print("\n" + "=" * 60)
    response = input("\n🤔 Upload all these files to Firebase? (yes/no): ").strip().lower()
    
    if response not in ['yes', 'y']:
        print("❌ Upload cancelled")
        return
    
    print("\n" + "=" * 60)
    print("Starting upload and processing...\n")
    
    # Process each PDF
    success_count = 0
    failed_files = []
    
    for idx, pdf_file in enumerate(pdf_files, 1):
        print(f"\n[{idx}/{len(pdf_files)}] Processing: {pdf_file}")
        print("-" * 60)
        
        try:
            chunk_count = process_document_to_firebase(pdf_file)
            print(f"✅ Success! Processed {chunk_count} chunks")
            success_count += 1
        except Exception as e:
            print(f"❌ Failed: {e}")
            failed_files.append(pdf_file)
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 Upload Summary")
    print("=" * 60)
    print(f"✅ Successfully processed: {success_count}/{len(pdf_files)}")
    
    if failed_files:
        print(f"❌ Failed files: {len(failed_files)}")
        for failed in failed_files:
            print(f"   - {failed}")
    
    # List all documents in Firebase
    print("\n" + "=" * 60)
    print("📚 Documents in Firebase:")
    print("=" * 60)
    
    documents = list_documents_in_firebase()
    if documents:
        for doc in documents:
            print(f"  📄 {doc['filename']}")
            print(f"     Chunks: {doc['chunk_count']}")
            print(f"     Path: {doc['storage_path']}\n")
    else:
        print("  No documents found")
    
    print("\n✨ Process complete!")


if __name__ == "__main__":
    upload_documents()

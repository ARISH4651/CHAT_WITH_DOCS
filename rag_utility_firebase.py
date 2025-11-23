import os
import json
import tempfile
import time
import logging
from typing import List, Dict, Optional

from langchain_community.document_loaders import UnstructuredPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from langchain.prompts import PromptTemplate
from langchain.schema import Document

import firebase_admin
from firebase_admin import credentials, firestore, storage

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

working_dir = os.path.dirname(os.path.abspath(__file__))
config_data = json.load(open(f"{working_dir}/config.json"))
GROQ_API_KEY = config_data["GROQ_API_KEY"]
os.environ["GROQ_API_KEY"] = GROQ_API_KEY

# Lazy loading for models
_embedding = None
_llm = None
_firebase_initialized = False
_firestore_db = None
_storage_bucket = None


def get_embedding():
    """Get or create embedding model instance"""
    global _embedding
    if _embedding is None:
        _embedding = HuggingFaceEmbeddings()
    return _embedding


def get_llm():
    """Get or create LLM instance"""
    global _llm
    if _llm is None:
        _llm = ChatGroq(
            model="llama-3.1-8b-instant",
            temperature=0.3,
            max_tokens=500,
            timeout=20
        )
    return _llm


def initialize_firebase():
    """Initialize Firebase Admin SDK"""
    global _firebase_initialized, _firestore_db, _storage_bucket
    
    if _firebase_initialized:
        return _firestore_db, _storage_bucket
    
    try:
        # Try to load from secrets.toml first (for Streamlit)
        import toml
        secrets_path = os.path.join(working_dir, '.streamlit', 'secrets.toml')
        
        if os.path.exists(secrets_path):
            secrets = toml.load(secrets_path)
            firebase_creds = secrets.get('firebase', {})
        else:
            # Fallback: load from environment or config
            raise FileNotFoundError("Firebase credentials not found in secrets.toml")
        
        # Initialize Firebase if not already initialized
        if not firebase_admin._apps:
            cred = credentials.Certificate(firebase_creds)
            firebase_admin.initialize_app(cred, {
                'storageBucket': f"{firebase_creds.get('project_id', '')}.appspot.com"
            })
        
        _firestore_db = firestore.client()
        _storage_bucket = storage.bucket()
        _firebase_initialized = True
        
        logger.info("✅ Firebase initialized successfully")
        return _firestore_db, _storage_bucket
        
    except Exception as e:
        logger.error(f"❌ Firebase initialization failed: {e}")
        raise


def process_document_to_firebase(file_name: str, storage_path: str = "knowledge_base"):
    """
    Process a document and store chunks with embeddings in Firestore
    
    Args:
        file_name: Local PDF file name
        storage_path: Firebase Storage folder path
    """
    db, bucket = initialize_firebase()
    
    start_total = time.time()
    logger.info(f"[TIMER] Starting processing for {file_name}")
    
    # Load and process document
    start_load = time.time()
    file_path = f"{working_dir}/{file_name}"
    
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    
    loader = UnstructuredPDFLoader(file_path)
    documents = loader.load()
    logger.info(f"[TIMER] Document load time: {time.time() - start_load:.2f}s")
    
    # Split into chunks
    start_split = time.time()
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=2000,
        chunk_overlap=200
    )
    chunks = text_splitter.split_documents(documents)
    logger.info(f"[TIMER] Text splitting time: {time.time() - start_split:.2f}s - {len(chunks)} chunks created")
    
    # Generate embeddings and store in Firestore
    start_embed = time.time()
    embedding_model = get_embedding()
    
    # Upload PDF to Firebase Storage first
    storage_blob_path = f"{storage_path}/{file_name}"
    blob = bucket.blob(storage_blob_path)
    blob.upload_from_filename(file_path)
    logger.info(f"✅ Uploaded {file_name} to Firebase Storage")
    
    # Store chunks with embeddings in Firestore
    collection_ref = db.collection('document_chunks')
    batch = db.batch()
    batch_count = 0
    
    for idx, chunk in enumerate(chunks):
        # Generate embedding
        embedding_vector = embedding_model.embed_query(chunk.page_content)
        
        # Create document data
        doc_data = {
            'source_file': file_name,
            'storage_path': storage_blob_path,
            'chunk_index': idx,
            'content': chunk.page_content,
            'embedding': embedding_vector,
            'metadata': {
                k: str(v) if v is not None else ""
                for k, v in (chunk.metadata or {}).items()
                if isinstance(k, str) and k
            },
            'timestamp': firestore.SERVER_TIMESTAMP
        }
        
        # Add to batch
        doc_ref = collection_ref.document(f"{file_name}_{idx}")
        batch.set(doc_ref, doc_data)
        batch_count += 1
        
        # Commit batch every 500 documents (Firestore limit)
        if batch_count >= 500:
            batch.commit()
            logger.info(f"Committed batch of {batch_count} chunks")
            batch = db.batch()
            batch_count = 0
    
    # Commit remaining documents
    if batch_count > 0:
        batch.commit()
        logger.info(f"Committed final batch of {batch_count} chunks")
    
    logger.info(f"[TIMER] Embedding and storage time: {time.time() - start_embed:.2f}s")
    logger.info(f"[TIMER] Total processing time for {file_name}: {time.time() - start_total:.2f}s")
    logger.info(f"✅ Stored {len(chunks)} chunks in Firestore")
    
    return len(chunks)


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """Calculate cosine similarity between two vectors"""
    import numpy as np
    vec1 = np.array(vec1)
    vec2 = np.array(vec2)
    return np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))


def retrieve_relevant_chunks(question: str, top_k: int = 3) -> List[Document]:
    """
    Retrieve relevant document chunks from Firestore based on question
    
    Args:
        question: User question
        top_k: Number of top chunks to retrieve
        
    Returns:
        List of relevant Document objects
    """
    db, _ = initialize_firebase()
    
    # Generate question embedding
    embedding_model = get_embedding()
    question_embedding = embedding_model.embed_query(question)
    
    # Retrieve all chunks from Firestore
    collection_ref = db.collection('document_chunks')
    docs = collection_ref.stream()
    
    # Calculate similarity scores
    chunks_with_scores = []
    for doc in docs:
        doc_data = doc.to_dict()
        chunk_embedding = doc_data.get('embedding', [])
        
        if chunk_embedding:
            score = cosine_similarity(question_embedding, chunk_embedding)
            chunks_with_scores.append((score, doc_data))
    
    # Sort by similarity score and get top_k
    chunks_with_scores.sort(key=lambda x: x[0], reverse=True)
    top_chunks = chunks_with_scores[:top_k]
    
    logger.info(f"Retrieved {len(top_chunks)} relevant chunks from Firestore")
    if top_chunks:
        logger.info(f"Top similarity score: {top_chunks[0][0]:.4f}")
    
    # Convert to Document objects
    documents = []
    for score, chunk_data in top_chunks:
        doc = Document(
            page_content=chunk_data.get('content', ''),
            metadata={
                'source': chunk_data.get('source_file', ''),
                'chunk_index': chunk_data.get('chunk_index', 0),
                'similarity_score': score,
                **chunk_data.get('metadata', {})
            }
        )
        documents.append(doc)
    
    return documents


def answer_question(user_question: str) -> str:
    """
    Answer a question using Firebase-stored documents and RAG
    
    Args:
        user_question: User's question
        
    Returns:
        Generated answer
    """
    try:
        start_time = time.time()
        
        # Retrieve relevant chunks from Firebase
        logger.info(f"Processing question: {user_question}")
        retrieved_docs = retrieve_relevant_chunks(user_question, top_k=3)
        
        if not retrieved_docs:
            logger.warning("No documents retrieved from Firestore!")
            return "I apologize, but I couldn't find relevant information in the knowledge base. Please ensure documents have been uploaded to Firebase."
        
        logger.info(f"Retrieved {len(retrieved_docs)} documents in {time.time() - start_time:.2f}s")
        
        # Prepare context from retrieved documents
        context = "\n\n".join([doc.page_content for doc in retrieved_docs])
        
        # Create optimized prompt
        prompt_template = """You are an expert resume and ATS (Applicant Tracking System) advisor. 
Use the following context to answer the question accurately and concisely.
If the answer is not in the context, use your general knowledge about resume best practices.

Context: {context}

Question: {question}

Provide a clear, actionable answer in 2-3 paragraphs:"""
        
        prompt = PromptTemplate(
            template=prompt_template,
            input_variables=["context", "question"]
        )
        
        # Generate answer using LLM
        llm = get_llm()
        formatted_prompt = prompt.format(context=context, question=user_question)
        
        response = llm.invoke(formatted_prompt)
        answer = response.content if hasattr(response, 'content') else str(response)
        
        # Ensure valid answer
        if not answer or answer.strip() == "":
            answer = "I apologize, but I couldn't generate a proper answer. Please try rephrasing your question."
        
        logger.info(f"Generated answer in {time.time() - start_time:.2f}s (length: {len(answer)} chars)")
        
        return answer
        
    except Exception as e:
        logger.error(f"ERROR in answer_question: {str(e)}")
        import traceback
        traceback.print_exc()
        return f"I encountered an error while processing your question: {str(e)}. Please try again."


def list_documents_in_firebase() -> List[Dict]:
    """
    List all documents stored in Firebase
    
    Returns:
        List of document information
    """
    try:
        db, bucket = initialize_firebase()
        
        # Get unique source files from Firestore
        collection_ref = db.collection('document_chunks')
        docs = collection_ref.stream()
        
        source_files = {}
        for doc in docs:
            doc_data = doc.to_dict()
            source_file = doc_data.get('source_file')
            
            if source_file not in source_files:
                source_files[source_file] = {
                    'filename': source_file,
                    'chunk_count': 0,
                    'storage_path': doc_data.get('storage_path', '')
                }
            
            source_files[source_file]['chunk_count'] += 1
        
        return list(source_files.values())
        
    except Exception as e:
        logger.error(f"Error listing documents: {e}")
        return []


def delete_document_from_firebase(file_name: str) -> bool:
    """
    Delete a document and its chunks from Firebase
    
    Args:
        file_name: Name of the file to delete
        
    Returns:
        True if successful
    """
    try:
        db, bucket = initialize_firebase()
        
        # Delete chunks from Firestore
        collection_ref = db.collection('document_chunks')
        docs = collection_ref.where('source_file', '==', file_name).stream()
        
        batch = db.batch()
        count = 0
        for doc in docs:
            batch.delete(doc.reference)
            count += 1
        
        batch.commit()
        logger.info(f"Deleted {count} chunks from Firestore")
        
        # Delete file from Storage
        try:
            blob = bucket.blob(f"knowledge_base/{file_name}")
            blob.delete()
            logger.info(f"Deleted {file_name} from Firebase Storage")
        except Exception as e:
            logger.warning(f"Could not delete from Storage: {e}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error deleting document: {e}")
        return False

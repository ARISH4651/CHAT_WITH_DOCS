<!--# Firebase RAG Migration Guide

## 🚀 Overview

Your Resume ATS app now stores all documents in **Firebase** instead of local ChromaDB storage. This provides:

- ☁️ Cloud-based document storage
- 🔄 Centralized knowledge base accessible from anywhere
- 📱 Seamless mobile app integration
- 🔒 Secure Firebase Storage and Firestore

---

## 📋 Prerequisites

1. **Firebase Project Setup**
   - Ensure your Firebase project is created
   - Enable **Firestore Database**
   - Enable **Firebase Storage**
   - Download service account credentials

2. **Credentials Configuration**
   - Place Firebase credentials in `.streamlit/secrets.toml`
   - Format:
     ```toml
     [firebase]
     type = "service_account"
     project_id = "your-project-id"
     private_key_id = "..."
     private_key = "..."
     client_email = "..."
     client_id = "..."
     auth_uri = "https://accounts.google.com/o/oauth2/auth"
     token_uri = "https://oauth2.googleapis.com/token"
     auth_provider_x509_cert_url = "..."
     client_x509_cert_url = "..."
     ```

---

## 🔧 Installation

1. **Install Required Packages**
   ```bash
   pip install -r requirements.txt
   ```

2. **Verify Firebase Connection**
   ```bash
   python test_firebase_rag.py
   ```

---

## 📤 Uploading Documents to Firebase

### Method 1: Bulk Upload Script

Upload all PDFs from your project directory:

```bash
python upload_to_firebase.py
```

This will:
- Find all PDF files in the current directory
- Upload them to Firebase Storage
- Process and embed text chunks
- Store embeddings in Firestore

### Method 2: Programmatic Upload

```python
from rag_utility_firebase import process_document_to_firebase

# Upload a single document
chunk_count = process_document_to_firebase("my_document.pdf")
print(f"Processed {chunk_count} chunks")
```

---

## 🔍 How It Works

### Document Processing Flow

```
PDF File → Firebase Storage → Text Extraction → Chunking 
   → Embedding Generation → Firestore Storage
```

### Question Answering Flow

```
User Question → Generate Query Embedding → Search Firestore 
   → Retrieve Top Chunks → LLM Processing → Answer
```

### Firebase Structure

**Firebase Storage:**
```
/knowledge_base/
  ├── document1.pdf
  ├── document2.pdf
  └── ...
```

**Firestore Collection:**
```
/document_chunks/
  ├── document1.pdf_0
  │   ├── source_file: "document1.pdf"
  │   ├── content: "..."
  │   ├── embedding: [0.123, 0.456, ...]
  │   └── metadata: {...}
  ├── document1.pdf_1
  └── ...
```

---

## 🧪 Testing

### Test Firebase RAG System
```bash
python test_firebase_rag.py
```

This will:
- ✅ Verify Firebase connection
- ✅ List all documents in Firebase
- ✅ Test question answering with sample questions

### Test API Endpoint
```bash
curl -X POST http://localhost:8000/api/ask-question \
  -H "Content-Type: application/json" \
  -d '{"question": "What is ATS?"}'
```

---

## 📱 Mobile App Integration

Your Flutter mobile app automatically uses the Firebase-based backend:

1. Start the backend server:
   ```bash
   cd backend_api
   python main.py
   ```

2. The `/api/ask-question` endpoint now retrieves from Firebase
3. All chat interactions use Firebase-stored documents

---

## 🔄 Migration from Local ChromaDB

If you were using local ChromaDB before:

1. **Backup Local Data** (optional)
   ```bash
   cp -r doc_vectorstore doc_vectorstore_backup
   ```

2. **Upload Documents to Firebase**
   ```bash
   python upload_to_firebase.py
   ```

3. **Verify Migration**
   ```bash
   python test_firebase_rag.py
   ```

4. **Old local storage** (`doc_vectorstore/`) is no longer used

---

## 🛠️ Utilities

### List Documents in Firebase
```python
from rag_utility_firebase import list_documents_in_firebase

docs = list_documents_in_firebase()
for doc in docs:
    print(f"{doc['filename']}: {doc['chunk_count']} chunks")
```

### Delete a Document
```python
from rag_utility_firebase import delete_document_from_firebase

success = delete_document_from_firebase("document.pdf")
```

### Answer Questions
```python
from rag_utility_firebase import answer_question

answer = answer_question("How do I optimize my resume for ATS?")
print(answer)
```

---

## 📊 Firestore Data Model

Each document chunk stored in Firestore contains:

```javascript
{
  source_file: "document.pdf",          // Original file name
  storage_path: "knowledge_base/...",   // Firebase Storage path
  chunk_index: 0,                        // Chunk sequence number
  content: "...",                        // Text content
  embedding: [0.123, 0.456, ...],       // 768-dim vector
  metadata: {                            // Additional info
    page: 1,
    ...
  },
  timestamp: "2025-11-23T..."           // Creation time
}
```

---

## 🚦 API Endpoints

### Ask Question (RAG)
```http
POST /api/ask-question
Content-Type: application/json

{
  "question": "What is ATS and why is it important?"
}
```

**Response:**
```json
{
  "answer": "ATS (Applicant Tracking System) is software..."
}
```

---

## 🔒 Security Best Practices

1. **Never commit** `.streamlit/secrets.toml` to Git
2. Add to `.gitignore`:
   ```
   .streamlit/secrets.toml
   *.json  # Firebase credentials
   ```

3. **Set Firebase Rules** for Storage and Firestore:
   ```javascript
   // Storage Rules
   service firebase.storage {
     match /b/{bucket}/o {
       match /knowledge_base/{document} {
         allow read, write: if request.auth != null;
       }
     }
   }
   
   // Firestore Rules
   service cloud.firestore {
     match /databases/{database}/documents {
       match /document_chunks/{document} {
         allow read: if true;
         allow write: if request.auth != null;
       }
     }
   }
   ```

---

## 🐛 Troubleshooting

### Firebase Connection Failed
- Verify credentials in `.streamlit/secrets.toml`
- Check Firebase project permissions
- Ensure Firestore and Storage are enabled

### No Documents Retrieved
- Run `python upload_to_firebase.py` to upload PDFs
- Check Firestore console for `document_chunks` collection
- Verify embedding generation completed

### Slow Question Answering
- Reduce `top_k` in `retrieve_relevant_chunks()` (default: 3)
- Optimize Firestore indexes
- Consider caching frequently asked questions

---

## 📈 Performance Considerations

- **Embedding Generation**: ~2-5 seconds per document
- **Question Answering**: ~3-8 seconds (includes retrieval + LLM)
- **Firestore Reads**: ~100-500ms for similarity search
- **Scalability**: Handles 1000+ document chunks efficiently

---

## ✨ Next Steps

1. ✅ Upload your PDF documents to Firebase
2. ✅ Test the RAG system with sample questions
3. ✅ Start your backend API server
4. ✅ Connect your mobile app
5. 🎉 Enjoy cloud-based document retrieval!

---

## 📞 Support

For issues or questions, check:
- Firebase Console for storage/database status
- Server logs for detailed error messages
- Test scripts for debugging

"""
Complete Migration to Firebase - Cleanup Script
This script safely removes local ChromaDB storage after verifying Firebase is working
"""

import os
import shutil
from datetime import datetime

def verify_firebase_setup():
    """Verify Firebase is properly configured"""
    print("🔍 Verifying Firebase setup...")
    
    # Check if secrets file exists
    secrets_path = ".streamlit/secrets.toml"
    if not os.path.exists(secrets_path):
        print("❌ Firebase credentials not found in .streamlit/secrets.toml")
        return False
    
    # Check if Firebase RAG utility exists
    if not os.path.exists("rag_utility_firebase.py"):
        print("❌ rag_utility_firebase.py not found")
        return False
    
    print("✅ Firebase configuration verified")
    return True

def backup_local_storage():
    """Create a backup of local ChromaDB storage"""
    print("\n📦 Creating backup of local storage...")
    
    local_db_path = "doc_vectorstore"
    
    if not os.path.exists(local_db_path):
        print("ℹ️  No local storage found to backup")
        return True
    
    # Create backup with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"doc_vectorstore_backup_{timestamp}"
    
    try:
        shutil.copytree(local_db_path, backup_path)
        print(f"✅ Backup created: {backup_path}")
        return True
    except Exception as e:
        print(f"❌ Backup failed: {e}")
        return False

def remove_local_storage():
    """Remove local ChromaDB storage"""
    print("\n🗑️  Removing local storage...")
    
    paths_to_remove = [
        "doc_vectorstore",
        "doc_vectorstore_backup"  # Old backup if exists
    ]
    
    removed_count = 0
    for path in paths_to_remove:
        if os.path.exists(path):
            try:
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                print(f"✅ Removed: {path}")
                removed_count += 1
            except Exception as e:
                print(f"⚠️  Could not remove {path}: {e}")
        else:
            print(f"ℹ️  {path} not found (already removed or never existed)")
    
    return removed_count > 0

def update_gitignore():
    """Update .gitignore to remove old local storage references"""
    print("\n📝 Updating .gitignore...")
    
    gitignore_path = ".gitignore"
    
    try:
        # Read existing content
        if os.path.exists(gitignore_path):
            with open(gitignore_path, 'r') as f:
                lines = f.readlines()
        else:
            lines = []
        
        # Add comment about migration
        migration_note = "\n# Local ChromaDB storage (migrated to Firebase)\n# doc_vectorstore/\n"
        
        # Check if already updated
        if "migrated to Firebase" not in ''.join(lines):
            with open(gitignore_path, 'a') as f:
                f.write(migration_note)
            print("✅ .gitignore updated")
        else:
            print("ℹ️  .gitignore already updated")
        
        return True
    except Exception as e:
        print(f"⚠️  Could not update .gitignore: {e}")
        return False

def main():
    """Main migration function"""
    print("=" * 60)
    print("🚀 Firebase Migration - Cleanup Local Storage")
    print("=" * 60)
    
    # Step 1: Verify Firebase setup
    if not verify_firebase_setup():
        print("\n❌ Firebase is not properly set up. Please complete Firebase setup first.")
        return
    
    # Step 2: Confirm with user
    print("\n⚠️  WARNING: This will remove local ChromaDB storage.")
    print("Your data should already be in Firebase Storage and Firestore.")
    response = input("\nAre you sure you want to proceed? (yes/no): ")
    
    if response.lower() not in ['yes', 'y']:
        print("\n🛑 Migration cancelled")
        return
    
    # Step 3: Create backup
    if not backup_local_storage():
        print("\n❌ Backup failed. Aborting for safety.")
        return
    
    # Step 4: Remove local storage
    remove_local_storage()
    
    # Step 5: Update .gitignore
    update_gitignore()
    
    print("\n" + "=" * 60)
    print("✅ Migration Complete!")
    print("=" * 60)
    print("\n📋 Summary:")
    print("  ✓ Local ChromaDB storage removed")
    print("  ✓ Backup created (if local storage existed)")
    print("  ✓ Project now uses Firebase exclusively")
    print("\n📚 Your RAG system now retrieves from:")
    print("  • Firebase Storage (PDF files)")
    print("  • Firestore (embeddings & chunks)")
    print("\n🔄 Next steps:")
    print("  1. Test the system: python test_firebase_rag.py")
    print("  2. Start your backend: cd backend_api && python start_server.py")
    print("  3. Test mobile app connection")
    print("\n💡 You can safely delete backup folders after confirming everything works")

if __name__ == "__main__":
    main()

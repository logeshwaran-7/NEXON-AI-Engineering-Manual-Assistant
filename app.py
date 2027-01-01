
import os
import re
import uuid
import json
import sqlite3
from pathlib import Path

import chromadb
import fitz
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from google import genai
from werkzeug.utils import secure_filename


# ==========================================
# 1. ENVIRONMENT SETTINGS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-2")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing from your .env file.")

client = genai.Client(api_key=API_KEY)


# ==========================================
# 2. FLASK APPLICATION
# ==========================================

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

UPLOAD_FOLDER = BASE_DIR / "uploads"
DB_FOLDER = BASE_DIR / "chroma_db"
SQLITE_PATH = BASE_DIR / "projects.db"

UPLOAD_FOLDER.mkdir(exist_ok=True)
DB_FOLDER.mkdir(exist_ok=True)

app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)


# ==========================================
# 3. SQLITE PROJECT AND CHAT DATABASE
# ==========================================

def get_db():
    connection = sqlite3.connect(SQLITE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():

    with get_db() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                sources TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            )
        """)

        connection.execute("""
            INSERT OR IGNORE INTO projects (id, name)
            VALUES ('default', 'My First Engineering Project')
        """)


initialize_database()


# ==========================================
# 4. CHROMADB
# ==========================================

chroma_client = chromadb.PersistentClient(
    path=str(DB_FOLDER)
)

collection = chroma_client.get_or_create_collection(
    name="engineering_manuals"
)


def migrate_existing_documents():

    """Assign old documents to the default project without deleting them."""

    total = collection.count()

    if total == 0:
        return

    existing = collection.get(
        limit=total,
        include=["metadatas"]
    )

    ids_to_update = []
    metadata_to_update = []

    for record_id, metadata in zip(
        existing["ids"],
        existing["metadatas"]
    ):

        if not metadata.get("project_id"):

            updated_metadata = dict(metadata)
            updated_metadata["project_id"] = "default"

            ids_to_update.append(record_id)
            metadata_to_update.append(updated_metadata)

    for start in range(0, len(ids_to_update), 500):

        collection.update(
            ids=ids_to_update[start:start + 500],
            metadatas=metadata_to_update[start:start + 500]
        )

    if ids_to_update:
        print(
            f"Migrated {len(ids_to_update)} existing document chunks "
            "to the default project."
        )


migrate_existing_documents()


# ==========================================
# 5. CREATE EMBEDDINGS
# ==========================================

def create_embedding(text):

    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text
    )

    return response.embeddings[0].values


# ==========================================
# 6. SPLIT TEXT
# ==========================================

def split_text(text, chunk_size=1200, overlap=200):

    chunks = []
    start = 0

    while start < len(text):

        end = start + chunk_size
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


# ==========================================
# 7. EXTRACT PDF PAGES
# ==========================================

def extract_pdf_pages(pdf_path):

    pages = []

    with fitz.open(pdf_path) as pdf:

        for page_number, page in enumerate(pdf, start=1):

            text = page.get_text("text").strip()

            if text:
                pages.append({
                    "page": page_number,
                    "text": text
                })

    return pages


# ==========================================
# 8. QUESTION KEYWORD EXTRACTION
# ==========================================

STOP_WORDS = {
    "what", "which", "who", "where", "when", "why",
    "how", "is", "are", "was", "were", "the", "a",
    "an", "of", "for", "in", "on", "and", "or",
    "to", "from", "with", "this", "that", "these",
    "those", "does", "do", "did", "can", "could",
    "would", "should", "please", "tell", "me",
    "check", "whether", "there", "their", "them",
    "about", "based", "according"
}


def extract_keywords(text):

    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    return {
        word for word in words
        if len(word) > 2 and word not in STOP_WORDS
    }


def calculate_keyword_matches(question, passage):

    question_keywords = extract_keywords(question)

    passage_words = set(
        re.findall(r"[a-zA-Z0-9]+", passage.lower())
    )

    matches = question_keywords.intersection(passage_words)

    return len(matches), len(question_keywords)


# ==========================================
# 9. PROJECT API
# ==========================================

@app.route("/api/projects", methods=["GET"])
def get_projects():

    with get_db() as connection:

        projects = connection.execute("""
            SELECT id, name, created_at
            FROM projects
            ORDER BY created_at ASC
        """).fetchall()

    return jsonify({
        "projects": [dict(project) for project in projects]
    })


@app.route("/api/projects", methods=["POST"])
def create_project():

    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()

    if not name:
        return jsonify({
            "error": "Please enter a project name."
        }), 400

    if len(name) > 100:
        return jsonify({
            "error": "Project name must be 100 characters or fewer."
        }), 400

    project_id = str(uuid.uuid4())

    with get_db() as connection:

        connection.execute("""
            INSERT INTO projects (id, name)
            VALUES (?, ?)
        """, (project_id, name))

    return jsonify({
        "message": "Project created successfully.",
        "project": {
            "id": project_id,
            "name": name
        }
    }), 201


def project_exists(project_id):

    with get_db() as connection:

        result = connection.execute("""
            SELECT id
            FROM projects
            WHERE id = ?
        """, (project_id,)).fetchone()

    return result is not None


# ==========================================
# 10. PROJECT CHAT HISTORY
# ==========================================

@app.route("/api/projects/<project_id>/history", methods=["GET"])
def get_project_history(project_id):

    if not project_exists(project_id):
        return jsonify({
            "error": "Project not found."
        }), 404

    with get_db() as connection:

        history = connection.execute("""
            SELECT id, question, answer, sources, created_at
            FROM chat_history
            WHERE project_id = ?
            ORDER BY id ASC
        """, (project_id,)).fetchall()

    messages = []

    for item in history:

        try:
            sources = json.loads(item["sources"] or "[]")
        except (json.JSONDecodeError, TypeError):
            sources = []

        messages.append({
            "id": item["id"],
            "question": item["question"],
            "answer": item["answer"],
            "sources": sources,
            "created_at": item["created_at"]
        })

    return jsonify({
        "history": messages
    })


def save_chat(project_id, question, answer, sources):

    with get_db() as connection:

        connection.execute("""
            INSERT INTO chat_history
            (project_id, question, answer, sources)
            VALUES (?, ?, ?, ?)
        """, (
            project_id,
            question,
            answer,
            json.dumps(sources)
        ))


# ==========================================
# 11. HOME PAGE
# ==========================================

@app.route("/")
def home():

    return render_template("index.html")


# ==========================================
# 12. UPLOAD PDF
# ==========================================

@app.route("/upload", methods=["POST"])
def upload_pdf():

    if "file" not in request.files:
        return jsonify({
            "error": "No file was selected."
        }), 400

    file = request.files["file"]

    if not file.filename:
        return jsonify({
            "error": "Please select a PDF file."
        }), 400

    if not file.filename.lower().endswith(".pdf"):
        return jsonify({
            "error": "Only PDF files are supported."
        }), 400

    project_id = request.form.get("project_id", "default")

    if not project_exists(project_id):
        return jsonify({
            "error": "Selected project was not found."
        }), 404

    filename = secure_filename(file.filename)

    if not filename:
        return jsonify({
            "error": "Invalid PDF filename."
        }), 400

    saved_name = f"{uuid.uuid4().hex}_{filename}"
    pdf_path = UPLOAD_FOLDER / saved_name

    try:

        file.save(str(pdf_path))

        pages = extract_pdf_pages(pdf_path)

        if not pages:

            pdf_path.unlink(missing_ok=True)

            return jsonify({
                "error": (
                    "No readable text found. "
                    "This PDF may be scanned."
                )
            }), 400

        existing = collection.get(
            where={
                "$and": [
                    {"filename": filename},
                    {"project_id": project_id}
                ]
            },
            include=["documents", "metadatas"]
        )

        existing_chunks = set()

        for document, metadata in zip(
            existing["documents"],
            existing["metadatas"]
        ):

            existing_chunks.add((
                metadata["page"],
                document
            ))

        added_chunks = 0
        skipped_chunks = 0

        for page_data in pages:

            chunks = split_text(page_data["text"])

            for chunk in chunks:

                identity = (
                    page_data["page"],
                    chunk
                )

                if identity in existing_chunks:
                    skipped_chunks += 1
                    continue

                embedding = create_embedding(chunk)

                collection.add(
                    ids=[str(uuid.uuid4())],
                    embeddings=[embedding],
                    documents=[chunk],
                    metadatas=[{
                        "filename": filename,
                        "page": page_data["page"],
                        "project_id": project_id
                    }]
                )

                existing_chunks.add(identity)
                added_chunks += 1

        return jsonify({
            "message": "PDF uploaded and processed successfully.",
            "filename": filename,
            "pages_processed": len(pages),
            "chunks_created": added_chunks,
            "duplicate_chunks_skipped": skipped_chunks
        })

    except Exception as error:

        pdf_path.unlink(missing_ok=True)

        print("\n--- UPLOAD ERROR ---")
        print(str(error))

        return jsonify({
            "error": f"PDF processing failed: {str(error)}"
        }), 500


# ==========================================
# 13. ASK QUESTION WITH PROJECT FILTER
# ==========================================


# ==========================================
# 13. ASK QUESTION WITH IMPROVED SOURCE ACCURACY
# ==========================================

@app.route("/ask", methods=["POST"])
def ask_question():

    data = request.get_json(silent=True) or {}

    question = data.get("question", "").strip()
    project_id = data.get("project_id", "default")

    if not question:
        return jsonify({
            "error": "Please enter a question."
        }), 400

    if not project_exists(project_id):
        return jsonify({
            "error": "Selected project was not found."
        }), 404

    try:

        # Count documents belonging to this project.
        project_documents = collection.get(
            where={"project_id": project_id},
            include=["metadatas"]
        )

        project_count = len(project_documents["ids"])

        if project_count == 0:

            answer = (
                "No engineering manuals have been uploaded "
                "to this project yet."
            )

            save_chat(project_id, question, answer, [])

            return jsonify({
                "answer": answer,
                "sources": []
            })

        # Create question embedding.
        query_embedding = create_embedding(question)

        # Retrieve more candidates before filtering.
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(30, project_count),
            where={"project_id": project_id},
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )

        documents = results["documents"][0] or []
        metadatas = results["metadatas"][0] or []
        distances = results["distances"][0] or []

        # Remove duplicate passages.
        unique_passages = []
        seen = set()

        for document, metadata, distance in zip(
            documents,
            metadatas,
            distances
        ):

            if not document or not metadata:
                continue

            identity = (
                metadata.get("filename"),
                metadata.get("page"),
                document.strip()
            )

            if identity in seen:
                continue

            seen.add(identity)

            unique_passages.append({
                "document": document.strip(),
                "filename": metadata.get("filename", "Unknown PDF"),
                "page": metadata.get("page", "Unknown"),
                "distance": float(distance)
            })

        # Score passages using relevance and keyword matching.
        matched_passages = []

        question_keywords = extract_keywords(question)

        for item in unique_passages:

            if item["distance"] >= 0.75:
                continue

            match_count, total_keywords = calculate_keyword_matches(
                question,
                item["document"]
            )

            if total_keywords == 0:
                continue

            required_matches = min(2, total_keywords)

            if match_count < required_matches:
                continue

            # Higher keyword matches and lower distance are better.
            item["keyword_matches"] = match_count

            item["relevance_score"] = (
                match_count / total_keywords
            ) - item["distance"]

            matched_passages.append(item)

        # Sort strongest evidence first.
        matched_passages.sort(
            key=lambda item: (
                -item["relevance_score"],
                item["distance"]
            )
        )

        # Keep only the strongest relevant passages.
        matched_passages = matched_passages[:4]

        if not matched_passages:

            answer = (
                "Not found in the uploaded manuals for this project. "
                "Please verify with the engineering team."
            )

            save_chat(project_id, question, answer, [])

            return jsonify({
                "answer": answer,
                "sources": []
            })

        # Build evidence context.
        context_parts = []

        for index, item in enumerate(matched_passages, start=1):

            context_parts.append(
                f"""
EVIDENCE {index}

PDF: {item['filename']}
PAGE: {item['page']}

EXACT DOCUMENT PASSAGE:
{item['document']}
"""
            )

        context = "\n".join(context_parts)

        # Ask Gemini to answer only from retrieved evidence.
        prompt = f"""
You are NEXON AI, an engineering manual assistant.

Your job is to provide accurate answers using ONLY
the supplied PDF evidence.

STRICT EVIDENCE RULES:

1. Never invent engineering requirements or values.

2. Every factual engineering statement must be supported
   by an exact passage in the supplied evidence.

3. Include the correct PDF filename and page number
   beside each supporting statement.

4. Include short, exact quotations from the evidence.
   Do not rewrite quotations and present them as exact quotes.

5. When identifying a conflict:
   - Show the first requirement and its page.
   - Show the second requirement and its page.
   - Explain why the requirements conflict.
   - Do not select a governing requirement automatically.
   - Recommend human engineering verification or an RFI.

6. Do not treat a test instruction, demonstration note,
   example, or explanatory reference as an approved
   engineering requirement.

7. Do not cite pages that do not support the answer.

8. Do not cite a page merely because it was retrieved.
   A page must contain relevant supporting evidence.

9. If the supplied evidence does not establish the answer,
   clearly say:
   "Not found in the uploaded manuals."

10. Separate document statements from your interpretation.

11. Keep the answer clear and concise.

SUPPLIED PDF EVIDENCE:

{context}

USER QUESTION:

{question}

Prepare an evidence-based answer.
"""

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        answer = response.text or "No answer was generated."

        # Build source references from the retrieved evidence.
        # The AI answer is restricted to this evidence.
        sources = []
        source_keys = set()

        for item in matched_passages:

            source_key = (
                item["filename"],
                item["page"]
            )

            if source_key not in source_keys:

                source_keys.add(source_key)

                sources.append({
                    "filename": item["filename"],
                    "page": item["page"]
                })

        save_chat(
            project_id,
            question,
            answer,
            sources
        )

        return jsonify({
            "answer": answer,
            "sources": sources
        })

    except Exception as error:

        print("\n--- QUESTION ERROR ---")
        print(str(error))

        return jsonify({
            "error": f"Question processing failed: {str(error)}"
        }), 500



# ==========================================
# 14. START APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(debug=True)

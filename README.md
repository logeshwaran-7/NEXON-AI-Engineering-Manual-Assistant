# NEXON AI – Smart Engineering Manual Assistant

## Project Overview

NEXON AI is an AI-powered engineering manual assistant developed to help engineering teams search, understand, and verify information from PDF-based engineering manuals.

The application uses Generative AI and Retrieval-Augmented Generation (RAG) to provide answers based on uploaded engineering documents, with supporting document names, page numbers, and relevant text passages.

It also includes an Engineering Rule Conflict Detector to identify potentially conflicting requirements and generate Requests for Information (RFIs) for further engineering clarification.

**Project developed for:** AI & Automation Developer Assessment – Nexont Engineering Pvt. Ltd.

## Key Features

1. **PDF Upload and Processing**
   - Upload multiple engineering PDF manuals.
   - Extract text and page information from PDF documents.
   - Store document information for retrieval.

2. **AI-Powered Manual Question Answering**
   - Ask questions about uploaded engineering manuals.
   - Retrieve relevant information using semantic search.
   - Display document names, page references, and supporting text.
   - Indicate when requested information is not found instead of guessing.

3. **Engineering Rule Conflict Detector**
   - Identify potentially conflicting engineering requirements.
   - Display both statements with their document and page references.
   - Recommend human engineering verification when requirements conflict.

4. **RFI Generator**
   - Generate a Request for Information based on identified conflicts.
   - Copy or download the generated RFI.

5. **Multiple PDF Support**
   - Retrieve information from different uploaded PDF documents.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Flask | Web application framework |
| HTML | Web page structure |
| CSS | User interface styling |
| JavaScript | Frontend interactions |
| Google Gemini API | Generative AI |
| ChromaDB | Vector database |
| PyMuPDF | PDF text extraction |
| SQLite | Project and chat history storage |
| python-dotenv | Environment variable management |

## Project Structure

```text
Client_Manual_AI_Assistant/
│
├── app.py
├── requirements.txt
├── .env
├── .gitignore
├── projects.db
│
├── templates/
│   └── index.html
│
├── static/
│   ├── style.css
│   └── script.js
│
├── uploads/
├── chroma_db/
└── venv/
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd Client_Manual_AI_Assistant
```

### 2. Create a Virtual Environment

```bash
py -3.14 -m venv venv
```

### 3. Activate the Virtual Environment

For Windows PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure the Gemini API Key

Create a `.env` file in the project root directory.

Add your own API key and model configuration:

```env
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
GEMINI_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=gemini-embedding-2
```

Replace `YOUR_GEMINI_API_KEY` with your own Google Gemini API key.

**Important:** Never upload your actual API key or `.env` file to GitHub.

### 6. Run the Application

```bash
python app.py
```

Open your browser and visit:

```text
http://127.0.0.1:5000
```

## How to Use

1. Open the NEXON AI web application.
2. Upload one or more engineering PDF manuals.
3. Wait for document processing to complete.
4. Enter an engineering-related question.
5. Review the AI-generated answer and supporting document references.
6. Use the Engineering Rule Conflict Detector to identify potentially conflicting requirements.
7. Generate, copy, or download an RFI for further clarification.

## Sample Testing

The application was tested using fictional engineering demonstration manuals.

Example tests include:

| Test Case | Expected Behaviour |
|---|---|
| Retrieve building dimensions | Return 24 m × 18 m with the correct page reference |
| Check bolt diameter | Indicate that the diameter is not specified |
| Detect steel grade conflict | Identify S275 and S355 statements |
| Upload multiple PDFs | Retrieve information from both documents |
| Generate RFI | Create an RFI describing the identified conflict |

## Unique Feature – Engineering Rule Conflict Detector

A key additional feature of this project is the Engineering Rule Conflict Detector.

For example, if one manual specifies Grade S275 steel and another statement specifies Grade S355 for the same members, the application identifies both statements and presents their supporting document references.

The system does not automatically select a governing requirement. It recommends that the engineering team verify the discrepancy and issue an RFI when necessary.

## Important Note

This application is a demonstration and decision-support tool. AI-generated information and detected conflicts must be reviewed by qualified engineering personnel. It must not independently approve engineering designs or be used as the sole basis for fabrication, procurement, or construction.

## Author

**Developed as an AI & Automation Developer Assessment Project**

Project: NEXON AI – Smart Engineering Manual Assistant

Organization: Nexont Engineering Pvt. Ltd.
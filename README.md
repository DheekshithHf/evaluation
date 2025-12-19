# Code Evaluation System

An automated code review system that analyzes GitHub repositories using AI agents and provides detailed evaluation reports.

## 🚀 Quick Start

### Prerequisites
- Python 3.13+
- Node.js 18+
- AWS Account (for Bedrock API access)

---

## 📦 Backend Setup (Django)

### 1. Install Dependencies
```bash
cd eval
pip install -r ../requirements.txt
```

### 2. Configure Environment Variables
Create a `.env` file in `eval/ai_engine_v3/` directory:

```env
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
AWS_REGION_NAME=us-east-1
```

### 3. Run Database Migrations
```bash
python manage.py migrate
```

### 4. Create Admin User (Optional)
```bash
python manage.py createsuperuser
```

### 5. Start Django Server
```bash
python manage.py runserver
```

Backend will run at: **http://localhost:8000**

---

## 🎨 Frontend Setup (React + Vite)

### 1. Install Dependencies
```bash
cd codeeval-frontend
npm install
```

### 2. Start Development Server
```bash
npm run dev
```

Frontend will run at: **http://localhost:5173**

---

## 📖 Usage

1. Open frontend at `http://localhost:3000`
2. Enter a GitHub repository URL
3. Click "Start Review"
4. Wait for the AI agents to analyze the code
5. View the detailed evaluation report

## 🔄 Switching Between Frontend and Backend Review Modes

To change the assignment context and role for frontend or backend reviews, update the comments in `views.py` as follows:

### Assignment Context in `run_analysis_pipeline`
- **Backend review:**  
  Uncomment:
  ```python
  assignment_file = current_dir / 'config' / 'assignment' / 'gmail.md'
  ```
  Frontend review:
    Comment out the backend line and uncomment:
    ```python
        assignment_file = current_dir / 'config' / 'assignment' / 'chartify.md'
    ```
Role in api_review
Backend review:
    Uncomment:
    ```python
        role = 'senior_backend'
    ```
Frontend review:
    Comment out the backend line and uncomment:
    ```python
        # role = 'junior_frontend'
    ```

---

## Input 

Example repo URLS :

-  https://github.com/KeeerthanaMG/Gmail_processing_backend.git
-  https://github.com/Deeks010/Happyfox
-  https://github.com/ramya-git812/HappyFoxAssessment
-  https://github.com/Vishaal19fl/happyfox-assignment-chartify

## 🔧 Project Structure

```
evaluation/
├── eval/                          # Django Backend
│   ├── ai_engine_v3/             # AI Review Engine
│   │   ├── agents/               # Specialist Agents
│   │   ├── constants.py          # Configuration
│   │   ├── orchestrator.py       # Task Orchestration
│   │   └── runner_workflow.py   # Main Workflow
│   ├── review_core/              # Django App
│   │   ├── models.py            # Database Models
│   │   ├── views.py             # API Endpoints
│   │   └── urls.py              # URL Routes
│   └── manage.py                # Django CLI
│
├── codeeval-frontend/            # React Frontend
│   ├── components/              # UI Components
│   ├── services/                # API Services
│   └── App.tsx                  # Main App
│
└── requirements.txt             # Python Dependencies
```

---

## 🌐 API Endpoints

- **POST** `/api/review/` - Submit a repository for review
- **GET** `/api/review/<id>/` - Get review status and results

---

## 🔍 Viewing Past Reviews

Once a review is complete, you can view the report directly in the frontend by visiting either of these URLs:

- `http://localhost:3000/?review_id=<ID>`
- `http://localhost:3000/review/<ID>`

Replace `<ID>` with the review ID you want to view. This will display the full report UI for that review.

---

## 🛠️ Technologies Used

**Backend:**
- Django 5.2.8
- LlamaIndex (AI Framework)
- AWS Bedrock (Claude LLM)
- GitPython

**Frontend:**
- React 19
- TypeScript
- Tailwind CSS
- Vite

---

## 📝 License

MIT License

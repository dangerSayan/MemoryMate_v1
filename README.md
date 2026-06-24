<div align="center">

# 🧠 MemoryMate v1

**A dementia-care support platform connecting patients and families**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Gemini API](https://img.shields.io/badge/Google%20Gemini-API-4285F4?style=flat&logo=google&logoColor=white)](https://ai.google.dev/)
[![License](https://img.shields.io/badge/License-Student%20Project-lightgrey?style=flat)]()

</div>

---

## About

**MemoryMate** is a dementia-care support web application designed to help patients manage their daily activities with confidence, while giving family members an easy way to stay connected and provide support.

The platform offers dedicated dashboards for patients and family members, with features such as reminders, photo memories, face recognition, emergency alerts, real-time chat, secure patient–family linking, and an AI-powered chatbot.

> ⚠️ **Status:** This is a student project and working prototype. See [Security Notes](#security-notes) before any production use.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Architecture](#project-architecture)
- [Database Schema](#database-schema)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [PostgreSQL Setup](#postgresql-setup)
- [Running the Application](#running-the-application)
- [Application Routes](#application-routes)
- [Face Recognition Setup](#face-recognition-setup)
- [Screenshots](#screenshots)
- [Security Notes](#security-notes)
- [Roadmap](#roadmap)
- [Acknowledgements](#acknowledgements)
- [Author](#author)

---

## Features

### 👤 Patient Features

| Feature              | Description                                           |
| -------------------- | ----------------------------------------------------- |
| Registration & Login | Secure patient account creation and access            |
| Personal Dashboard   | Centralized view of daily activities                  |
| Daily Reminders      | Medicine and task reminders with completion tracking  |
| Alert Sounds         | Audio cues for active reminders                       |
| Photo Memories       | Upload and store personal photo memories              |
| Photo Labeling       | Tag photos with family member names and relationships |
| Face Recognition     | Identify familiar people from saved photo memories    |
| Emergency Alert      | One-tap alert button for urgent situations            |
| AI Chatbot           | Simple, supportive conversational companion           |
| Real-Time Chat       | Live messaging with linked family members             |

### 👨‍👩‍👧 Family Member Features

| Feature                 | Description                                       |
| ----------------------- | ------------------------------------------------- |
| Registration & Login    | Secure family account creation and access         |
| Family Dashboard        | Centralized view of linked patient activity       |
| Secure Patient Linking  | Connect to a patient via a generated linking code |
| Patient Info View       | View key details of linked patients               |
| Reminder Visibility     | Monitor patient reminders and completion status   |
| Photo Memory Access     | View patient-uploaded photo memories              |
| Emergency Notifications | Receive and acknowledge patient emergency alerts  |
| Real-Time Chat          | Live messaging with linked patients               |

---

## Tech Stack

**Backend**

- Python
- FastAPI
- SQLAlchemy
- PostgreSQL
- WebSockets
- Jinja2 Templates

**Frontend**

- HTML
- CSS
- JavaScript

**AI & Computer Vision**

- Google Gemini API
- `face_recognition`
- `dlib`
- Pillow

---

## Project Architecture

```text
memory_mate/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .env.example
│
├── templates/
│   ├── about.html
│   ├── base.html
│   ├── chat.html
│   ├── contact.html
│   ├── dashboard_family.html
│   ├── dashboard_patient.html
│   ├── family_link.html
│   ├── home.html
│   ├── login.html
│   ├── patient_link.html
│   ├── photo_memory.html
│   ├── reminders.html
│   └── signup.html
│
├── static/
│   ├── uploads/
│   │   └── .gitkeep
│   ├── alert.mp3
│   ├── reminder_alert.js
│   └── siren.mp3
│
└── images/
```

---

## Database Schema

MemoryMate uses **PostgreSQL** with **SQLAlchemy** as the ORM. Tables are created automatically on first run.

| Table                  | Description                                 |
| ---------------------- | ------------------------------------------- |
| `users`                | Patient account information                 |
| `family`               | Family member account information           |
| `patient_family_links` | Patient–family linking records              |
| `reminders`            | Patient reminders and completion status     |
| `photo_memory`         | Stored photo memories and face encodings    |
| `emergency_alerts`     | Emergency alerts and acknowledgement status |
| `messages`             | Real-time chat message history              |

---

## Getting Started

### Prerequisites

- Python 3.10+
- PostgreSQL
- A Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/MemoryMate.git
cd MemoryMate
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

### 3. Activate the Virtual Environment

**Windows**

```bash
venv\Scripts\activate
```

**macOS / Linux**

```bash
source venv/bin/activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Environment Variables

Create a `.env` file in the project root. Use `.env.example` as a reference template.

```env
GOOGLE_API_KEY=your_google_gemini_api_key
DATABASE_URL=postgresql+psycopg2://postgres:your_postgres_password@localhost:5432/new_dementia_db
SECRET_KEY=replace_with_a_long_random_secret_key
PORT=8000
```

> 🔒 **Important:** Never commit your `.env` file to GitHub. It contains private API keys, database credentials, and secret keys.

---

## PostgreSQL Setup

1. Install **PostgreSQL** and **pgAdmin**.
2. Create a database named:

   ```text
   new_dementia_db
   ```

3. Update the `DATABASE_URL` value inside your `.env` file, for example:

   ```env
   DATABASE_URL=postgresql+psycopg2://postgres:your_password@localhost:5432/new_dementia_db
   ```

4. Start the application — required tables are created automatically by SQLAlchemy on first run.

---

## Running the Application

Start the FastAPI server:

```bash
python -m uvicorn app:app --reload
```

Then open your browser at:

```text
http://127.0.0.1:8000
```

---

## Application Routes

| Route           | Purpose                               |
| --------------- | ------------------------------------- |
| `/`             | Home page                             |
| `/signup`       | Patient or family member registration |
| `/login`        | User login                            |
| `/dashboard`    | Role-based dashboard                  |
| `/reminders`    | Reminder management                   |
| `/photo_memory` | Photo memory management               |
| `/chat`         | Real-time patient–family chat         |
| `/patient_link` | Patient linking page                  |
| `/family_link`  | Family linking page                   |
| `/about`        | About page                            |
| `/contact`      | Contact page                          |
| `/health`       | Health check API                      |
| `/docs`         | FastAPI Swagger documentation         |

---

## Face Recognition Setup

MemoryMate uses the `face_recognition` library to identify familiar people from saved photo memories. This library depends on `dlib`.

**On Windows**, installing `dlib` may require:

- CMake
- Microsoft Visual C++ Build Tools
- A compatible prebuilt `dlib` wheel for your Python version

If installation fails, install a compatible `dlib` wheel first, then run:

```bash
pip install face-recognition
```

---

## Screenshots

> Add screenshots to the `images/` folder and update the file names below as needed.

| Page                            | Preview                                              |
| ------------------------------- | ---------------------------------------------------- |
| Home Page                       | `![Home Page](images/home.png)`                      |
| Patient Dashboard               | `![Patient Dashboard](images/patient-dashboard.png)` |
| Reminder Management             | `![Reminders](images/reminders.png)`                 |
| Photo Memory & Face Recognition | `![Photo Memory](images/photo-memory.png)`           |
| Family Dashboard                | `![Family Dashboard](images/family-dashboard.png)`   |
| Real-Time Chat                  | `![Chat](images/chat.png)`                           |

---

## Security Notes

This project is a **student project and prototype**. Before any production deployment, the following improvements are strongly recommended:

- [ ] Password hashing using bcrypt
- [ ] Stronger session security
- [ ] CSRF protection for forms
- [ ] Improved input validation
- [ ] Rate limiting
- [ ] Secure cloud image storage
- [ ] Proper database migrations using Alembic
- [ ] Secure WebSocket authentication
- [ ] External emergency notifications (email, SMS, or push)

---

## Roadmap

- [ ] Email notifications for family members
- [ ] SMS emergency alerts
- [ ] Push notifications for reminders
- [ ] Video calling between patient and family members
- [ ] Multi-language support
- [ ] Voice-based reminders
- [ ] Medication dosage tracking
- [ ] Doctor or caregiver dashboard
- [ ] Cloud deployment (Docker, Render, Railway, or AWS)
- [ ] Improved face recognition accuracy
- [ ] Mobile application version

---

## Acknowledgements

- Face recognition is powered by the open-source [`face_recognition`](https://github.com/ageitgey/face_recognition) Python library.
- AI chatbot functionality is powered by the **Google Gemini API**.
- Backend development built with **FastAPI**.
- Persistent data storage powered by **PostgreSQL**.

---

## Author

**Sayan Bose**
B.Tech Computer Science Engineering Student

[![GitHub](https://img.shields.io/badge/GitHub-dangerSayan-181717?style=flat&logo=github&logoColor=white)](https://github.com/dangerSayan)

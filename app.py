

# app.py
import os
import secrets
from typing import Optional
import io
import uuid
from pathlib import Path
import pickle


import face_recognition
from sqlalchemy import PickleType

import google.generativeai as genai




from fastapi import FastAPI, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from datetime import datetime, timedelta

from sqlalchemy import create_engine, Column, Integer, String, Boolean
from sqlalchemy.orm import sessionmaker, declarative_base, Session as DBSession

from email_validator import validate_email, EmailNotValidError
from dotenv import load_dotenv

# -----------------------------
# Load .env and Config
# -----------------------------
load_dotenv()

genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./memorymate.db")
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_urlsafe(32)
APP_PORT = int(os.getenv("PORT", 8000))

# where uploads will be stored (inside your project)
UPLOAD_DIR = Path("static/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# -----------------------------
# SQLAlchemy setup
# -----------------------------
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

# -----------------------------
# Models
# -----------------------------
# Removed unused 'Link' class to avoid confusion.

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(256), unique=True, index=True, nullable=False)
    name = Column(String(128), nullable=False)
    password = Column(String(256), nullable=False)
    is_active = Column(Boolean, default=True)


class Family(Base):
    __tablename__ = "family"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    email = Column(String, unique=True, index=True)
    password = Column(String)
    relation = Column(String)  # e.g. 'Father', 'Daughter', 'Caregiver'
    is_active = Column(Boolean, default=True)

class PatientFamilyLink(Base):
    __tablename__ = "patient_family_links"
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer)
    family_id = Column(Integer, nullable=True)
    code = Column(String(10), unique=True, index=True)
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())
    is_used = Column(Boolean, default=False)

class Reminder(Base):
    __tablename__ = "reminders"
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, nullable=False)
    title = Column(String, nullable=False)
    time = Column(String, nullable=False)  # e.g. "09:00 AM" or "14:30"
    date = Column(String, nullable=False)  # "2025-10-31"
    notes = Column(String, nullable=True)
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())
    is_triggered = Column(Boolean, default=False) # Represents: is_completed


class PhotoMemory(Base):
    __tablename__ = "photo_memory"
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, nullable=False)
    filename = Column(String, nullable=False) # stored path under static/uploads/
    label = Column(String, nullable=True) # human-friendly name/relationship
    encoding = Column(PickleType, nullable=True) # face encoding (python object via PickleType)
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())


class EmergencyAlert(Base):
    __tablename__ = "emergency_alerts"
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, nullable=False)
    triggered_at = Column(String, default=lambda: datetime.utcnow().isoformat())
    is_acknowledged = Column(Boolean, default=False)
    acknowledged_by_family_id = Column(Integer, nullable=True)
    acknowledged_at = Column(String, nullable=True)

from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text
from datetime import datetime


class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id"))
    receiver_id = Column(Integer, ForeignKey("users.id"))
    content = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)




# Create DB tables
Base.metadata.create_all(bind=engine)

# -----------------------------
# FastAPI setup
# -----------------------------
app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, session_cookie="memorymate_session")

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")


# -----------------------------
# Utility
# -----------------------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# -----------------------------
# Routes
# -----------------------------

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    user = request.session.get("user")
    if user:
        return RedirectResponse(url="/dashboard")
    return templates.TemplateResponse("home.html", {"request": request})


# ---- SIGNUP ----
@app.get("/signup", response_class=HTMLResponse)
def signup_get(request: Request):
    return templates.TemplateResponse("signup.html", {"request": request, "errors": None, "form": {}})


@app.post("/signup", response_class=HTMLResponse)
def signup_post(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    role: str = Form(...),
    relation: str = Form(None),
    db: DBSession = Depends(get_db),
):
    errors = {}

    # --- Validation ---
    if not name.strip():
        errors["name"] = "Name is required."
    try:
        v = validate_email(email)
        email = v.email
    except EmailNotValidError:
        errors["email"] = "Enter a valid email."

    if len(password) < 6:
        errors["password"] = "Password must be at least 6 characters."
    if password != confirm_password:
        errors["confirm_password"] = "Passwords do not match."

    if role == "patient":
        exists = db.query(User).filter(User.email == email).first()
    else:
        exists = db.query(Family).filter(Family.email == email).first()

    if exists:
        errors["email"] = "An account with this email already exists."

    if errors:
        return templates.TemplateResponse(
            "signup.html",
            {"request": request, "errors": errors, "form": {"name": name, "email": email}},
        )

    # --- Create user ---
    if role == "patient":
        user = User(name=name.strip(), email=email, password=password)
        db.add(user)
    else:
        user = Family(name=name.strip(), email=email, password=password, relation=relation)
        db.add(user)

    db.commit()
    db.refresh(user)

    # --- Save session ---
    request.session["user"] = {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": role,
    }

    return RedirectResponse(url="/dashboard", status_code=303)


# ---- LOGIN ----
@app.get("/login", response_class=HTMLResponse)
def login_get(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "msg": None})


@app.post("/login", response_class=HTMLResponse)
def login_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    db: DBSession = Depends(get_db),
):
    # Select table based on role
    if role == "patient":
        user = db.query(User).filter(User.email == email).first()
    else:
        user = db.query(Family).filter(Family.email == email).first()

    if not user:
        return templates.TemplateResponse(
            "login.html", {"request": request, "msg": "No account found with that email."}
        )

    if user.password != password:
        return templates.TemplateResponse(
            "login.html", {"request": request, "msg": "Incorrect password."}
        )

    if not user.is_active:
        return templates.TemplateResponse(
            "login.html", {"request": request, "msg": "Account is not active."}
        )

    # Store session
    request.session["user"] = {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": role,
    }

    return RedirectResponse(url="/dashboard", status_code=303)


# ---- DASHBOARD ----
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login")

    if user["role"] == "patient":
        existing = db.query(PatientFamilyLink).filter_by(patient_id=user["id"], is_used=False).first()
        link_code = existing.code if existing else None
        return templates.TemplateResponse(
            "dashboard_patient.html",
            {"request": request, "user": user, "link_code": link_code}
        )

    elif user["role"] == "family":
        # Get all linked patients
        links = db.query(PatientFamilyLink).filter_by(family_id=user["id"]).all()
        linked_patients = []
        for link in links:
            patient = db.query(User).filter_by(id=link.patient_id).first()
            if patient:
                linked_patients.append(patient)

        return templates.TemplateResponse(
            "dashboard_family.html",
            {"request": request, "user": user, "linked_patients": linked_patients}
        )

    else:
        return RedirectResponse(url="/login")


import random
import string

@app.post("/generate_link")
def generate_link(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user or user["role"] != "patient":
        return JSONResponse({"error": "Not authorized"}, status_code=403)

    code = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))

    # Remove old unused code
    db.query(PatientFamilyLink).filter_by(patient_id=user["id"], is_used=False).delete()

    # Create new link
    new_link = PatientFamilyLink(patient_id=user["id"], code=code)
    db.add(new_link)
    db.commit()

    return JSONResponse({"code": code})



@app.post("/link-patient", response_class=HTMLResponse)
def link_patient(request: Request, code: str = Form(...), db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user or user["role"] != "family":
        return RedirectResponse(url="/login")

    link = db.query(PatientFamilyLink).filter_by(code=code, is_used=False).first()
    if not link:
        # Note: This is an incomplete response for dashboard_family.html, 
        # as it relies on linked_patients being passed. Redirecting is safer.
        return RedirectResponse(url="/dashboard", status_code=303)

    # Check if patient is already linked (to prevent duplicate entries if user tries to relink)
    already_linked = db.query(PatientFamilyLink).filter_by(
        patient_id=link.patient_id, family_id=user["id"], is_used=True
    ).first()
    if already_linked:
         return RedirectResponse(url="/dashboard", status_code=303)


    # Link family to patient
    link.family_id = user["id"]
    link.is_used = True
    db.commit()

    return RedirectResponse(url="/dashboard", status_code=303)



# ---- ABOUT ----
@app.get("/about", response_class=HTMLResponse)
def about(request: Request):
    user = request.session.get("user")
    return templates.TemplateResponse("about.html", {"request": request, "user": user})


# ---- CONTACT ----
@app.get("/contact", response_class=HTMLResponse)
def contact(request: Request):
    user = request.session.get("user")
    return templates.TemplateResponse("contact.html", {"request": request, "user": user})


# ---- LOGOUT ----
@app.post("/logout")
def logout(request: Request):
    request.session.pop("user", None)
    return RedirectResponse(url="/login", status_code=303)

# ---- HEALTH ----
@app.get("/health")
def health():
    return {"status": "ok"}

# -----------------------------
# Linking UI Routes
# -----------------------------

@app.get("/patient_link", response_class=HTMLResponse)
def patient_link(request: Request):
    user = request.session.get("user")
    if not user or user["role"] != "patient":
        return RedirectResponse(url="/login")
    return templates.TemplateResponse("patient_link.html", {"request": request})


@app.get("/family_link", response_class=HTMLResponse)
def family_link(request: Request):
    user = request.session.get("user")
    if not user or user["role"] != "family":
        return RedirectResponse(url="/login")
    return templates.TemplateResponse("family_link.html", {"request": request})

# -----------------------------
# Reminder Management
# -----------------------------

@app.get("/reminders", response_class=HTMLResponse)
def get_reminders(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login")

    # Get patient ID(s)
    patient_ids = []
    if user["role"] == "patient":
        patient_ids.append(user["id"])
    else:
        links = db.query(PatientFamilyLink).filter_by(family_id=user["id"]).all()
        patient_ids = [l.patient_id for l in links]
    
    if not patient_ids:
        return templates.TemplateResponse(
            "reminders.html",
            {
                "request": request,
                "user": user,
                "upcoming": [],
                "pending": [],
                "completed": []
            }
        )

    all_reminders = db.query(Reminder).filter(Reminder.patient_id.in_(patient_ids)).all()

    now = datetime.now()
    upcoming, pending, completed = [], [], [] # Renamed missed to pending for clarity

    for r in all_reminders:
        # Try to parse time in both 24h (%H:%M) and 12h (%I:%M %p) formats
        dt_str = f"{r.date} {r.time}"
        reminder_datetime = None
        
        try:
            reminder_datetime = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
        except ValueError:
            try:
                reminder_datetime = datetime.strptime(dt_str, "%Y-%m-%d %I:%M %p")
            except ValueError:
                # Skip if time format is unrecognizable
                continue 

        # Logic separation:
        if r.is_triggered: # Completed
            completed.append(r)
        elif reminder_datetime > now: # Future
            upcoming.append(r)
        else: # Past time, not completed
            pending.append(r) # The new 'missed/incomplete' category

    upcoming.sort(key=lambda r: reminder_datetime) # Sort by time ascending
    pending.sort(key=lambda r: reminder_datetime, reverse=True) # Sort newest pending first
    completed.sort(key=lambda r: r.created_at, reverse=True) # Sort newest completed first

    return templates.TemplateResponse(
        "reminders.html",
        {
            "request": request,
            "user": user,
            "upcoming": upcoming,
            "pending": pending, # Passed as 'pending' for the template
            "completed": completed
        }
    )


@app.post("/add_reminder")
def add_reminder(
    request: Request, # <-- FIXED: Added 'request: Request'
    title: str = Form(...),
    time: str = Form(...),
    date: str = Form(...),
    notes: str = Form(None),
    db: DBSession = Depends(get_db),
):
    user = request.session.get("user")
    if not user or user["role"] != "patient":
        return RedirectResponse(url="/login")

    reminder = Reminder(
        patient_id=user["id"],
        title=title,
        time=time,
        date=date,
        notes=notes or "",
    )
    db.add(reminder)
    db.commit()
    return RedirectResponse(url="/reminders", status_code=303)


@app.get("/api/reminders_due")
def reminders_due(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user or user["role"] != "patient":
        return JSONResponse([])

    # 1. Get current time, formatted to the minute, in 24-hour time for comparison.
    now = datetime.now()
    current_date = now.strftime("%Y-%m-%d")
    current_time_str = now.strftime("%H:%M") # e.g., "18:01"

    reminders = (
        db.query(Reminder)
        .filter(
            Reminder.patient_id == user["id"],
            Reminder.date == current_date,
            Reminder.is_triggered == False # Only check uncompleted reminders
        )
        .all()
    )

    due_reminders = []
    for r in reminders:
        try:
            # Normalize the stored time to H:M 24-hour format for comparison
            try:
                # Assuming time is stored in 24-hour format like "14:30"
                stored_time_24h = datetime.strptime(r.time, "%H:%M").strftime("%H:%M")
            except ValueError:
                # Assuming time is stored in 12-hour format like "02:30 PM"
                stored_time_24h = datetime.strptime(r.time, "%I:%M %p").strftime("%H:%M")
        except ValueError:
            continue # Skip if time format is bad

        # 2. Check for EXACT match to the minute (Better synchronization)
        if stored_time_24h == current_time_str:
            due_reminders.append({
                "id": r.id,
                "title": r.title,
                "time": r.time,
                "notes": r.notes or ""
            })
            # 3. DO NOT mark as triggered here. Patient must mark it manually.

    # No commit needed as we are not changing the DB status
    return JSONResponse(due_reminders)


@app.post("/delete_reminder/{reminder_id}")
def delete_reminder(reminder_id: int, request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login")

    # Start with a query for the reminder by ID
    reminder_query = db.query(Reminder).filter_by(id=reminder_id)
    reminder = reminder_query.first()
    
    if not reminder:
        return RedirectResponse(url="/reminders", status_code=303)

    can_delete = False
    
    # Check if Patient owns it
    if user["role"] == "patient" and reminder.patient_id == user["id"]:
        can_delete = True
    
    # Check if Family member is linked to the Patient
    elif user["role"] == "family":
        is_linked = db.query(PatientFamilyLink).filter_by(
            family_id=user["id"], 
            patient_id=reminder.patient_id,
            is_used=True
        ).first()
        if is_linked:
            can_delete = True

    if can_delete:
        reminder_query.delete(synchronize_session=False)
        db.commit()

    return RedirectResponse(url="/reminders", status_code=303)


@app.post("/complete_reminder/{reminder_id}")
def complete_reminder(reminder_id: int, request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    # Only the patient can mark a reminder as done (for compliance)
    if not user or user["role"] != "patient":
        return RedirectResponse(url="/login") 

    reminder = db.query(Reminder).filter_by(id=reminder_id, patient_id=user["id"]).first()
    if reminder:
        reminder.is_triggered = True  # ✅ mark as done/completed
        db.commit()

    return RedirectResponse(url="/reminders", status_code=303)


from fastapi import Body
import google.generativeai as genai

@app.post("/api/chat")
def chatbot_api(request: Request, data: dict = Body(...)):
    user = request.session.get("user")
    if not user:
        return JSONResponse({"reply": "Please log in to chat."})

    message = data.get("message", "").strip()
    if not message:
        return JSONResponse({"reply": "I didn’t catch that. Could you say that again?"})

    try:
        # 🧠 Use Gemini model
        model = genai.GenerativeModel("gemini-2.5-flash")
        prompt = f"You are MemoryMate, a friendly assistant for dementia patients. Be kind, supportive, and simple in tone. The user says: {message}"
        response = model.generate_content(prompt)
        reply = response.text.strip() if response.text else "I'm here to help you!"
    except Exception as e:
        print("Gemini API Error:", e)
        reply = "Sorry, I’m having trouble connecting to my brain right now."

    return JSONResponse({"reply": reply})



from fastapi import UploadFile, File, Request, Depends, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session as DBSession # Assuming this type hint
from pathlib import Path # Assuming this module is used
import uuid # Assuming this module is used
import face_recognition # Assuming this module is used

# NOTE: The function definitions and decorators (like @app.get, @app.post,
# DBSession, get_db, templates, PhotoMemory, etc.) require imports 
# and definitions that are outside this snippet to be fully functional.

@app.get("/photo_memory", response_class=HTMLResponse)
def photo_memory_page(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login")

    # Patients see their own photos; family sees photos of linked patients
    patient_ids = []
    if user["role"] == "patient":
        patient_ids = [user["id"]]
    else:
        links = db.query(PatientFamilyLink).filter_by(family_id=user["id"], is_used=True).all()
        patient_ids = [l.patient_id for l in links]

    photos = []
    if patient_ids:
        photos = db.query(PhotoMemory).filter(PhotoMemory.patient_id.in_(patient_ids)).order_by(PhotoMemory.created_at.desc()).all()

    return templates.TemplateResponse("photo_memory.html", {"request": request, "user": user, "photos": photos})


@app.post("/photo_memory/upload")
async def upload_photo_memory(
    request: Request,
    file: UploadFile = File(...),
    label: str = Form(None),
    db: DBSession = Depends(get_db)
):
    user = request.session.get("user")
    # Only patients can upload memories for themselves
    if not user or user["role"] != "patient":
        return RedirectResponse(url="/login", status_code=303)

    contents = await file.read()
    
    # Generate a unique filename
    ext = Path(file.filename).suffix or ".jpg"
    filename = f"{user['id']}_{uuid.uuid4().hex}{ext}"
    dest_path = UPLOAD_DIR / filename # UPLOAD_DIR is defined globally

    # Save file
    with open(dest_path, "wb") as f:
        f.write(contents)

    # Try to compute face encoding
    encoding = None
    try:
        # face_recognition expects a file path
        img = face_recognition.load_image_file(str(dest_path)) 
        encs = face_recognition.face_encodings(img)
        # Store encoding as a picklable object (list or numpy array)
        encoding = encs[0] if len(encs) > 0 else None
    except Exception as e:
        # Fail gracefully if encoding fails
        print(f"Error computing face encoding: {e}") 
        encoding = None

    photo = PhotoMemory(
        patient_id=user["id"],
        # Use the string representation of the Path object, which is relative to the project root.
        # e.g., "static/uploads/1_32b830a9ca9b465b8f0d40778b9e4934.jpg"
        filename=str(dest_path), 
        label=(label or ""),
        encoding=encoding,
    )
    db.add(photo)
    db.commit()

    return RedirectResponse(url="/photo_memory", status_code=303)


@app.post('/photo_memory/delete/{photo_id}')
def delete_photo(photo_id: int, request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get('user')
    if not user:
        return RedirectResponse('/login')

    photo = db.query(PhotoMemory).filter_by(id=photo_id).first()
    if not photo:
        return RedirectResponse('/photo_memory')

    # check permission: patient owner or linked family
    can_delete = False
    if user['role'] == 'patient' and photo.patient_id == user['id']:
        can_delete = True
    elif user['role'] == 'family':
        linked = db.query(PatientFamilyLink).filter_by(patient_id=photo.patient_id, family_id=user['id'], is_used=True).first()
        if linked:
            can_delete = True

    if can_delete:
        # remove file
        try:
            p = Path(photo.filename)
            if p.exists():
                p.unlink()
        except Exception:
            pass
        db.delete(photo)
        db.commit()

    return RedirectResponse('/photo_memory', status_code=303)


@app.get("/api/memories")
def get_memories(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user:
        return JSONResponse([], status_code=200)

    # Get patient ids
    patient_ids = []
    if user["role"] == "patient":
        patient_ids = [user["id"]]
    else:
        links = db.query(PatientFamilyLink).filter_by(family_id=user["id"], is_used=True).all()
        patient_ids = [l.patient_id for l in links]

    if not patient_ids:
        return JSONResponse([], status_code=200)

    photos = (
        db.query(PhotoMemory)
        .filter(PhotoMemory.patient_id.in_(patient_ids))
        .order_by(PhotoMemory.created_at.desc())
        .all()
    )

    # Build API-friendly response
    memories = [
        {
            "id": p.id,
            "label": p.label or "",
            "filename": p.filename.replace("\\", "/"),
            "created_at": p.created_at,
        }
        for p in photos
    ]

    return JSONResponse(memories)


# FIX: Add the missing /api/scan_face endpoint for face recognition

import base64
from PIL import Image

@app.post("/api/scan_face")
async def scan_face_api(request: Request, data: dict = Body(...), db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user or user["role"] != "patient":
        return JSONResponse({"match": None, "error": "Not authenticated as patient"}, status_code=403)

    image_data_url = data.get("image")
    if not image_data_url:
        return JSONResponse({"match": None, "error": "No image data provided"}, status_code=400)

    # 1. Decode the Base64 image
    try:
        # Remove the "data:image/jpeg;base64," prefix
        header, encoded = image_data_url.split(",", 1)
        image_bytes = base64.b64decode(encoded)
        image_file = io.BytesIO(image_bytes)
    except Exception:
        return JSONResponse({"match": None, "error": "Invalid image format"}, status_code=400)

    # 2. Compute the face encoding for the new face
    new_face_encoding = None
    try:
        # face_recognition can load from a file-like object
        img = face_recognition.load_image_file(image_file)
        encodings = face_recognition.face_encodings(img)
        if len(encodings) == 0:
            return JSONResponse({"match": None, "error": "No face detected in the scan."}, status_code=200)
        new_face_encoding = encodings[0]
    except Exception as e:
        print(f"Face encoding error on scan: {e}")
        return JSONResponse({"match": None, "error": "Failed to process face encoding."}, status_code=500)

    # 3. Retrieve all saved face encodings and labels for this patient
    saved_memories = db.query(PhotoMemory).filter_by(patient_id=user["id"]).all()

    known_encodings = [m.encoding for m in saved_memories if m.encoding is not None]
    known_labels = [m.label for m in saved_memories if m.encoding is not None]

    if not known_encodings:
        return JSONResponse({"match": None, "error": "No face memories saved yet."}, status_code=200)

    # 4. Compare the new face encoding against all known encodings
    # tolerance=0.6 is the default recommended by face_recognition library
    matches = face_recognition.compare_faces(known_encodings, new_face_encoding, tolerance=0.6)

    matched_name = None
    for i, is_match in enumerate(matches):
        if is_match:
            matched_name = known_labels[i]
            break # Found the first match, return it

    # 5. Return the result
    if matched_name:
        return JSONResponse({"match": matched_name})
    else:
        return JSONResponse({"match": None, "error": "Face not recognized in memories database."})
    


# app.py (Modified Route)

# ... (rest of the file content before the new route)

# -----------------------------
# API: Emergency Alert (Modified)
# -----------------------------
@app.post("/api/emergency_alert")
def emergency_alert(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user or user["role"] != "patient":
        return JSONResponse({"success": False, "message": "Not authorized."}, status_code=403)

    patient_id = user["id"]
    patient_name = user["name"]

    # 1. Create a new, unacknowledged alert record
    new_alert = EmergencyAlert(patient_id=patient_id)
    db.add(new_alert)
    db.commit()
    db.refresh(new_alert)

    # 2. Find all family members linked to this patient for logging/external notification
    linked_family_ids = (
        db.query(PatientFamilyLink.family_id)
        .filter(PatientFamilyLink.patient_id == patient_id, PatientFamilyLink.is_used == True)
        .all()
    )
    linked_family_ids = [fid[0] for fid in linked_family_ids if fid[0] is not None]

    if not linked_family_ids:
        # The alert is still recorded, but no one was actively notified externally.
        print(f"🚨 ALERT RECORDED: Patient {patient_name} (ID: {patient_id}) triggered alert (ID: {new_alert.id}). NO LINKED FAMILY.")
        return JSONResponse({"success": True, "message": "Alert recorded, but no linked family found to notify externally."}, status_code=200)

    # 3. Get family member details and simulate Alerting
    family_members = (
        db.query(Family)
        .filter(Family.id.in_(linked_family_ids))
        .all()
    )

    alert_message = f"🚨 URGENT: Patient {patient_name} (ID: {patient_id}) has triggered an Emergency Alert (ID: {new_alert.id})!"
    alerted_count = 0
    for member in family_members:
        # SIMULATION: Log the external alert
        print(f"--- 📞 ALERT SENT TO {member.name} ({member.relation}) at {member.email} ---")
        print(f"    Message: {alert_message}")
        alerted_count += 1

    return JSONResponse(
        {
            "success": True, 
            "message": f"Emergency alert sent and recorded (Alert ID: {new_alert.id}).",
            "alerted_count": alerted_count
        }
    )


# -----------------------------
# API: Family Alert Check (NEW)
# -----------------------------
@app.get("/api/alerts_pending")
def alerts_pending(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user or user["role"] != "family":
        return JSONResponse({"alerts": []})
    
    family_id = user["id"]

    # 1. Find all patients linked to this family member
    linked_patient_ids = (
        db.query(PatientFamilyLink.patient_id)
        .filter(PatientFamilyLink.family_id == family_id, PatientFamilyLink.is_used == True)
        .all()
    )
    linked_patient_ids = [pid[0] for pid in linked_patient_ids]

    if not linked_patient_ids:
        return JSONResponse({"alerts": []})

    # 2. Find unacknowledged alerts for those patients
    pending_alerts = (
        db.query(EmergencyAlert, User)
        .join(User, EmergencyAlert.patient_id == User.id)
        .filter(
            EmergencyAlert.patient_id.in_(linked_patient_ids),
            EmergencyAlert.is_acknowledged == False
        )
        .all()
    )

    alerts_data = [
        {
            "alert_id": alert.id,
            "patient_name": patient.name,
            "patient_id": patient.id,
            "triggered_at": alert.triggered_at,
        }
        for alert, patient in pending_alerts
    ]
    
    return JSONResponse({"alerts": alerts_data})


# -----------------------------
# API: Acknowledge Alert (NEW)
# -----------------------------
@app.post("/api/acknowledge_alert/{alert_id}")
def acknowledge_alert(alert_id: int, request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user or user["role"] != "family":
        return JSONResponse({"success": False, "message": "Not authorized."}, status_code=403)
    
    family_id = user["id"]
    now_utc = datetime.utcnow().isoformat()

    alert = db.query(EmergencyAlert).filter(EmergencyAlert.id == alert_id).first()

    if not alert:
        return JSONResponse({"success": False, "message": "Alert not found."}, status_code=404)
    
    if alert.is_acknowledged:
        return JSONResponse({"success": False, "message": "Alert already acknowledged."}, status_code=200)

    # Logic: Only acknowledge if the family member is linked to the patient
    is_linked = db.query(PatientFamilyLink).filter_by(
        patient_id=alert.patient_id, family_id=family_id, is_used=True
    ).first()
    
    if not is_linked:
        return JSONResponse({"success": False, "message": "You are not authorized to acknowledge this patient's alert."}, status_code=403)


    # Acknowledge the alert
    alert.is_acknowledged = True
    alert.acknowledged_by_family_id = family_id
    alert.acknowledged_at = now_utc
    db.commit()

    return JSONResponse({"success": True, "message": f"Alert {alert_id} acknowledged."})



# ---- WEBSOCKET CHAT ----
from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List

# Store connected clients: {user_id: WebSocket}
active_connections: Dict[int, WebSocket] = {}

@app.websocket("/ws/chat/{user_id}")
async def websocket_chat(websocket: WebSocket, user_id: int):
    await websocket.accept()
    active_connections[user_id] = websocket
    print(f"User {user_id} connected to chat")

    try:
        while True:
            data = await websocket.receive_json()
            sender_id = data.get("sender_id")
            receiver_id = data.get("receiver_id")
            content = data.get("content")

            if not sender_id or not receiver_id or not content:
                continue

            # Save message in DB
            db = SessionLocal()
            new_msg = Message(sender_id=sender_id, receiver_id=receiver_id, content=content)
            db.add(new_msg)
            db.commit()
            db.close()

            # Send confirmation back to sender
            await websocket.send_json({
                "sender_id": sender_id,
                "receiver_id": receiver_id,
                "content": content,
                "timestamp": datetime.utcnow().isoformat(),
                "from_self": True
            })

            # Forward message if receiver is connected
            receiver_ws = active_connections.get(receiver_id)
            if receiver_ws:
                await receiver_ws.send_json({
                    "sender_id": sender_id,
                    "receiver_id": receiver_id,
                    "content": content,
                    "timestamp": datetime.utcnow().isoformat(),
                    "from_self": False
                })

    except WebSocketDisconnect:
        print(f"User {user_id} disconnected")
        active_connections.pop(user_id, None)
    except Exception as e:
        print(f"Error in chat: {e}")
        active_connections.pop(user_id, None)
        await websocket.close()


# ---- CHAT PAGE ----
@app.get("/chat", response_class=HTMLResponse)
def chat_page(request: Request, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login")

    # Patients see their linked family members; family sees their linked patients
    if user["role"] == "patient":
        links = db.query(PatientFamilyLink).filter_by(patient_id=user["id"], is_used=True).all()
        linked_users = []
        for link in links:
            fam = db.query(Family).filter_by(id=link.family_id).first()
            if fam:
                linked_users.append({"id": fam.id, "name": fam.name, "role": "family"})
    else:
        links = db.query(PatientFamilyLink).filter_by(family_id=user["id"], is_used=True).all()
        linked_users = []
        for link in links:
            pat = db.query(User).filter_by(id=link.patient_id).first()
            if pat:
                linked_users.append({"id": pat.id, "name": pat.name, "role": "patient"})

    return templates.TemplateResponse(
        "chat.html",
        {"request": request, "user": user, "linked_users": linked_users}
    )


# ---- GET CHAT HISTORY ----
@app.get("/api/chat/history/{partner_id}")
def get_chat_history(request: Request, partner_id: int, db: DBSession = Depends(get_db)):
    user = request.session.get("user")
    if not user:
        return JSONResponse([], status_code=403)

    user_id = user["id"]

    messages = (
        db.query(Message)
        .filter(
            ((Message.sender_id == user_id) & (Message.receiver_id == partner_id)) |
            ((Message.sender_id == partner_id) & (Message.receiver_id == user_id))
        )
        .order_by(Message.timestamp.asc())
        .all()
    )

    chat_data = [
        {
            "id": msg.id,
            "sender_id": msg.sender_id,
            "receiver_id": msg.receiver_id,
            "content": msg.content,
            "timestamp": msg.timestamp.isoformat()
        }
        for msg in messages
    ]

    return JSONResponse(chat_data)


from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List

# --------------------------
# Connection Manager
# --------------------------
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, WebSocket] = {}

    async def connect(self, user_id: int, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket
        print(f"✅ User {user_id} connected")

    def disconnect(self, user_id: int):
        self.active_connections.pop(user_id, None)
        print(f"❌ User {user_id} disconnected")

    async def send_to_user(self, user_id: int, data: dict):
        ws = self.active_connections.get(user_id)
        if ws:
            await ws.send_json(data)

manager = ConnectionManager()



# --------------------------------------------------
# WebSocket Chat System (Final)
# --------------------------------------------------
from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict
from datetime import datetime

active_connections: Dict[int, WebSocket] = {}

@app.websocket("/ws/chat/{user_id}")
async def websocket_chat(websocket: WebSocket, user_id: int):
    await websocket.accept()
    active_connections[user_id] = websocket
    print(f"User {user_id} connected")

    try:
        while True:
            data = await websocket.receive_json()

            msg_type = data.get("type", "message")  # default type
            sender_id = data.get("sender_id")
            receiver_id = data.get("receiver_id")

            if msg_type == "typing":
                # Forward typing event to receiver if connected
                receiver_ws = active_connections.get(receiver_id)
                if receiver_ws:
                    await receiver_ws.send_json({
                        "type": "typing",
                        "sender_id": sender_id,
                        "sender_name": data.get("sender_name"),
                        "receiver_id": receiver_id
                    })
                continue  # don’t store typing in DB

            # Handle normal chat message
            content = data.get("content")
            if not (sender_id and receiver_id and content):
                continue

            # Save in DB
            with SessionLocal() as db:
                msg = Message(sender_id=sender_id, receiver_id=receiver_id, content=content)
                db.add(msg)
                db.commit()

            timestamp = datetime.utcnow().isoformat()

            # Send confirmation to sender
            await websocket.send_json({
                "type": "message",
                "sender_id": sender_id,
                "receiver_id": receiver_id,
                "content": content,
                "timestamp": timestamp,
                "from_self": True
            })

            # Send to receiver if connected
            receiver_ws = active_connections.get(receiver_id)
            if receiver_ws:
                await receiver_ws.send_json({
                    "type": "message",
                    "sender_id": sender_id,
                    "receiver_id": receiver_id,
                    "content": content,
                    "timestamp": timestamp,
                    "from_self": False
                })

    except WebSocketDisconnect:
        print(f"User {user_id} disconnected")
        active_connections.pop(user_id, None)
    except Exception as e:
        print(f"Chat error: {e}")
        active_connections.pop(user_id, None)
        await websocket.close()





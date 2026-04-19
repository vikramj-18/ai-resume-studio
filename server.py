from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

from authlib.integrations.starlette_client import OAuth
from starlette.middleware.sessions import SessionMiddleware

import sqlite3, pdfkit, shutil, os, pdfplumber, io

app = FastAPI()

# ---------------- SESSION ----------------
app.add_middleware(SessionMiddleware, secret_key="supersecretkey")

# ---------------- FOLDERS ----------------
templates = Jinja2Templates(directory="ui_views")
app.mount("/assets", StaticFiles(directory="assets"), name="assets")

# ---------------- GOOGLE LOGIN ----------------
oauth = OAuth()
oauth.register(
    name='google',
    client_id='YOUR_CLIENT_ID',  # 🔴 replace
    client_secret='YOUR_CLIENT_SECRET',  # 🔴 replace
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'}
)

# ---------------- DATABASE ----------------
conn = sqlite3.connect("app_data.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT,
    email TEXT
)
""")
conn.commit()

# ---------------- FUNCTIONS ----------------

def extract_text(file):
    try:
        pdf = pdfplumber.open(io.BytesIO(file.file.read()))
        return "".join([p.extract_text() or "" for p in pdf.pages])
    except:
        return ""

def analyze_resume(resume, job):
    resume = resume.lower()
    job_words = job.lower().split()
    if not job_words:
        return 0
    match = sum(1 for w in job_words if w in resume)
    return round((match / len(job_words)) * 100, 2)

# ---------------- ROUTES ----------------

# HOME
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("home.html", {"request": request})

# ---------------- GOOGLE LOGIN ----------------
@app.get("/login")
async def login(request: Request):
    redirect_uri = request.url_for('auth')
    return await oauth.google.authorize_redirect(request, redirect_uri)

@app.get("/auth")
async def auth(request: Request):
    token = await oauth.google.authorize_access_token(request)
    user = token['userinfo']

    request.session['user'] = dict(user)

    cursor.execute(
        "INSERT INTO users (name, email) VALUES (?, ?)",
        (user['name'], user['email'])
    )
    conn.commit()

    return RedirectResponse("/")

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/")

# ---------------- ANALYZE ----------------
@app.post("/analyze", response_class=HTMLResponse)
async def analyze(request: Request,
                  resume: UploadFile = File(...),
                  job_desc: str = Form(...)):

    text = extract_text(resume)
    score = analyze_resume(text, job_desc)

    return templates.TemplateResponse("result.html", {
        "request": request,
        "score": score
    })

# ---------------- TEMPLATE SELECT ----------------
@app.get("/templates", response_class=HTMLResponse)
def templates_page(request: Request):
    return templates.TemplateResponse("template_select.html", {"request": request})

# ---------------- BUILD ----------------
@app.get("/build", response_class=HTMLResponse)
def build(request: Request, template: int = 1):
    return templates.TemplateResponse("resume_form.html", {
        "request": request,
        "template": template
    })

# ---------------- GENERATE RESUME ----------------
@app.post("/generate")
async def generate(
    request: Request,
    template: int = Form(...),
    name: str = Form(...),
    role: str = Form(...),
    summary: str = Form(...),
    phone: str = Form(...),
    email: str = Form(...),
    address: str = Form(...),
    education: str = Form(...),
    experience: str = Form(...),
    skills: str = Form(...),
    personal_skills: str = Form(...),
    interests: str = Form(...),
    image: UploadFile = File(...)
):
    try:
        os.makedirs("assets/uploads", exist_ok=True)

        image_path = f"assets/uploads/{image.filename}"
        with open(image_path, "wb") as buffer:
            shutil.copyfileobj(image.file, buffer)

        template_file = "resume_modern.html" if template == 1 else "resume_classic.html"

        html = templates.get_template(template_file).render(
            name=name,
            role=role,
            summary=summary,
            phone=phone,
            email=email,
            address=address,
            education=education.split("\n"),
            experience=experience.split("\n"),
            skills=skills.split(","),
            personal_skills=personal_skills.split(","),
            interests=interests.split(","),
            image_path=os.path.abspath(image_path)
        )

        pdf_path = "resume_output.pdf"

        # 🔥 IMPORTANT: WORKS BOTH LOCAL + RENDER
        try:
            config = pdfkit.configuration(
                wkhtmltopdf=r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
            )
            pdfkit.from_string(html, pdf_path, configuration=config)
        except:
            # fallback for Render
            pdfkit.from_string(html, pdf_path)

        return FileResponse(pdf_path, filename="resume.pdf")

    except Exception as e:
        return HTMLResponse(f"<h2>Error:</h2><p>{e}</p>")

# ---------------- HEALTH CHECK ----------------
@app.get("/health")
def health():
    return {"status": "running"}
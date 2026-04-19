from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

import sqlite3, pdfkit, shutil, os, pdfplumber, io

app = FastAPI()

# 🔥 CUSTOM FOLDERS
templates = Jinja2Templates(directory="ui_views")
app.mount("/assets", StaticFiles(directory="assets"), name="assets")

# 🔥 DATABASE
conn = sqlite3.connect("app_data.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT)")
conn.commit()

# 🔹 TEXT EXTRACTION
def extract_text(file):
    try:
        pdf = pdfplumber.open(io.BytesIO(file.file.read()))
        return "".join([p.extract_text() or "" for p in pdf.pages])
    except:
        return ""

# 🔹 ATS SCORE
def analyze_resume(resume, job):
    resume_words = resume.lower().split()
    job_words = job.lower().split()
    if not job_words:
        return 0
    match = sum(1 for w in job_words if w in resume_words)
    return round((match / len(job_words)) * 100, 2)

# 🔹 HOME
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("home.html", {"request": request})

# 🔹 ANALYZE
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

# 🔹 TEMPLATE SELECT
@app.get("/templates", response_class=HTMLResponse)
def templates_page(request: Request):
    return templates.TemplateResponse("template_select.html", {"request": request})

# 🔹 BUILD PAGE
@app.get("/build", response_class=HTMLResponse)
def build(request: Request, template: int = 1):
    return templates.TemplateResponse("resume_form.html", {
        "request": request,
        "template": template
    })

# 🔹 GENERATE RESUME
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

        image_path = os.path.abspath(f"assets/uploads/{image.filename}")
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
            image_path=image_path
        )

        config = pdfkit.configuration(
            wkhtmltopdf=r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
        )

        options = {"enable-local-file-access": ""}

        pdf_path = "resume_output.pdf"
        pdfkit.from_string(html, pdf_path, configuration=config, options=options)

        return FileResponse(pdf_path, filename="resume.pdf")

    except Exception as e:
        return HTMLResponse(f"<h2>Error:</h2><p>{e}</p>")
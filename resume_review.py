
import os
import re
import json
import uuid

import mysql.connector

from flask import (
    Blueprint,
    render_template,
    request,
    flash,
    session,
    send_file,
    redirect,
    url_for,
    abort
)

from werkzeug.utils import secure_filename
from pypdf import PdfReader
from docx import Document

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from dotenv import load_dotenv


# ==================================================
# CONFIGURATION
# ==================================================

load_dotenv()

resume_review = Blueprint(
    "resume_review",
    __name__,
    template_folder="templates",
    url_prefix="/resume-review"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(
    BASE_DIR, "uploads", "resumes"
)

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf", "docx"}
MAX_FILE_SIZE = 5 * 1024 * 1024


# ==================================================
# DATABASE CONNECTION
# ==================================================

def get_db_connection():

    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "InterviewBridge")
    )


# ==================================================
# SKILL ALIASES
# ==================================================

SKILL_ALIASES = {
    "Java": ["java"],
    "Python": ["python"],
    "C++": ["c++"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript"],
    "HTML": ["html"],
    "CSS": ["css"],
    "React": ["react", "react.js", "reactjs"],
    "Angular": ["angular"],
    "Node.js": ["node.js", "nodejs"],
    "Flask": ["flask"],
    "Django": ["django"],
    "Spring Boot": ["spring boot"],
    "SQL": ["sql"],
    "MySQL": ["mysql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MongoDB": ["mongodb"],
    "REST API": ["rest api", "restful api"],
    "GraphQL": ["graphql"],
    "Git": ["git"],
    "GitHub": ["github"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "Google Cloud": ["google cloud", "gcp"],
    "Linux": ["linux"],
    "Machine Learning": ["machine learning"],
    "Artificial Intelligence": ["artificial intelligence", "ai"],
    "Data Science": ["data science"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Power BI": ["power bi"],
    "Tableau": ["tableau"],
    "Excel": ["excel"],
    "Data Structures": ["data structures", "dsa"],
    "Algorithms": ["algorithms"],
    "OOP": ["object oriented programming", "oops", "oop"],
    "Problem Solving": ["problem solving"],
    "Communication": ["communication skills", "communication"],
    "Teamwork": ["teamwork", "team work"],
    "Leadership": ["leadership"],
    "Agile": ["agile"],
    "Scrum": ["scrum"],
    "Jira": ["jira"],
    "Selenium": ["selenium"],
    "JUnit": ["junit"],
    "Postman": ["postman"],
    "Figma": ["figma"],
    "PHP": ["php"],
    "Laravel": ["laravel"],
    "Ruby": ["ruby"],
    "Go": ["golang"],
    "Swift": ["swift"],
    "Kotlin": ["kotlin"],
    "Android": ["android development"],
    "iOS": ["ios development"]
}


# ==================================================
# FILE VALIDATION
# ==================================================

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


# ==================================================
# TEXT EXTRACTION
# ==================================================

def extract_text(file_path):

    extension = os.path.splitext(file_path)[1].lower()

    text = ""

    if extension == ".pdf":

        reader = PdfReader(file_path)

        for page in reader.pages:
            text += (page.extract_text() or "") + "\n"

    elif extension == ".docx":

        document = Document(file_path)

        for paragraph in document.paragraphs:
            text += paragraph.text + "\n"

        for table in document.tables:
            for row in table.rows:
                for cell in row.cells:
                    text += cell.text + "\n"

    return text.strip()


# ==================================================
# SKILL EXTRACTION
# ==================================================

def normalize_text(text):

    return re.sub(
        r"\s+", " ", text.lower()
    ).strip()


def contains_term(text, term):

    pattern = (
        r"(?<!\w)" +
        re.escape(term.lower()) +
        r"(?!\w)"
    )

    return bool(re.search(pattern, text.lower()))


def find_skills(text):

    text = normalize_text(text)

    found = []

    for skill, aliases in SKILL_ALIASES.items():

        for alias in aliases:

            if contains_term(text, alias):
                found.append(skill)
                break

    return sorted(set(found))


# ==================================================
# SKILL MATCHING
# ==================================================

def calculate_skill_match(resume_text, job_description):

    resume_skills = find_skills(resume_text)
    job_skills = find_skills(job_description)

    matched = [
        skill for skill in job_skills
        if skill in resume_skills
    ]

    missing = [
        skill for skill in job_skills
        if skill not in resume_skills
    ]

    score = (
        round(len(matched) / len(job_skills) * 100)
        if job_skills else 0
    )

    return {
        "resume_skills": resume_skills,
        "job_skills": job_skills,
        "matched_skills": matched,
        "missing_skills": missing,
        "skill_match": score
    }


# ==================================================
# JOB DESCRIPTION SIMILARITY
# ==================================================

def calculate_similarity(resume_text, job_description):

    try:

        vectorizer = TfidfVectorizer(
            stop_words="english"
        )

        vectors = vectorizer.fit_transform([
            resume_text,
            job_description
        ])

        similarity = cosine_similarity(
            vectors[0:1],
            vectors[1:2]
        )[0][0]

        return round(similarity * 100)

    except ValueError:
        return 0


# ==================================================
# EXPERIENCE ANALYSIS
# ==================================================

def extract_required_years(text):

    matches = re.findall(
        r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|year|yrs|yr)",
        text.lower()
    )

    return max(
        [float(x) for x in matches],
        default=0
    )


def extract_resume_years(text):

    matches = re.findall(
        r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|year|yrs|yr)"
        r"(?:\s+of)?\s+(?:experience|work)",
        text.lower()
    )

    return max(
        [float(x) for x in matches],
        default=0
    )


def experience_score(resume_text, job_description):

    required = extract_required_years(job_description)
    actual = extract_resume_years(resume_text)

    if required > 0:

        return round(
            min(actual / required * 100, 100)
        )

    keywords = [
        "internship",
        "work experience",
        "professional experience",
        "employment",
        "developer",
        "worked as",
        "intern"
    ]

    found = sum(
        keyword in resume_text.lower()
        for keyword in keywords
    )

    return min(found * 20, 100)


# ==================================================
# EDUCATION ANALYSIS
# ==================================================

def education_score(resume_text):

    keywords = [
        "bachelor",
        "master",
        "b.tech",
        "b.e",
        "bca",
        "mca",
        "m.tech",
        "m.e",
        "degree",
        "university",
        "college",
        "diploma",
        "education",
        "phd"
    ]

    found = sum(
        keyword in resume_text.lower()
        for keyword in keywords
    )

    return min(found * 15, 100)


# ==================================================
# PROJECT ANALYSIS
# ==================================================

def project_score(resume_text):

    keywords = [
        "projects",
        "project",
        "developed",
        "implemented",
        "built",
        "designed",
        "created",
        "application",
        "system"
    ]

    found = sum(
        keyword in resume_text.lower()
        for keyword in keywords
    )

    return min(found * 15, 100)


# ==================================================
# FORMATTING ANALYSIS
# ==================================================

def formatting_score(resume_text):

    score = 0

    if re.search(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        resume_text
    ):
        score += 25

    if re.search(
        r"\+?\d[\d\s().-]{7,}\d",
        resume_text
    ):
        score += 25

    sections = [
        "education",
        "skills",
        "experience",
        "projects"
    ]

    found = sum(
        section in resume_text.lower()
        for section in sections
    )

    score += found * 10

    word_count = len(resume_text.split())

    if word_count >= 100:
        score += 10

    if word_count >= 200:
        score += 10

    return min(score, 100)


# ==================================================
# FEEDBACK AND SUGGESTIONS
# ==================================================

def generate_student_feedback(resume_text, result):

    feedback = []
    suggestions = []

    if result["matched_skills"]:
        feedback.append(
            "Your resume contains skills relevant to the job description."
        )

    if result["missing_skills"]:
        suggestions.append(
            "If you have these skills, add evidence of them: "
            + ", ".join(result["missing_skills"])
        )

    if result["experience_match"] < 50:
        suggestions.append(
            "Improve your experience section with internships, "
            "responsibilities and measurable achievements."
        )

    if result["education_match"] < 50:
        suggestions.append(
            "Add your degree, institution and graduation year clearly."
        )

    if result["project_score"] < 50:
        suggestions.append(
            "Add relevant projects, technologies used and results achieved."
        )

    if result["formatting_score"] < 70:
        suggestions.append(
            "Improve resume structure with clear sections and contact details."
        )

    if result["similarity_score"] < 40:
        suggestions.append(
            "Tailor your resume to the job description using accurate "
            "and relevant terminology."
        )

    if not re.search(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        resume_text
    ):
        suggestions.append(
            "Add a valid email address."
        )

    if not feedback:
        feedback.append(
            "Review your resume against the job requirements."
        )

    if not suggestions:
        suggestions.append(
            "Continue improving your resume with relevant skills "
            "and measurable achievements."
        )

    return feedback, suggestions


# ==================================================
# COMPLETE ANALYSIS
# ==================================================

def analyze_resume(resume_text, job_description):

    skill_data = calculate_skill_match(
        resume_text,
        job_description
    )

    experience = experience_score(
        resume_text,
        job_description
    )

    education = education_score(resume_text)

    similarity = calculate_similarity(
        resume_text,
        job_description
    )

    projects = project_score(resume_text)

    formatting = formatting_score(resume_text)

    if skill_data["job_skills"]:

        overall = (
            skill_data["skill_match"] * 0.30
            + experience * 0.20
            + education * 0.15
            + similarity * 0.15
            + projects * 0.10
            + formatting * 0.10
        )

    else:

        overall = (
            experience * 0.20
            + education * 0.15
            + similarity * 0.15
            + projects * 0.10
            + formatting * 0.10
        ) / 0.70

    result = {
        **skill_data,
        "overall_score": round(overall),
        "experience_match": experience,
        "education_match": education,
        "similarity_score": similarity,
        "project_score": projects,
        "formatting_score": formatting,
        "job_skills_found": bool(skill_data["job_skills"])
    }

    feedback, suggestions = generate_student_feedback(
        resume_text,
        result
    )

    result["feedback"] = feedback
    result["suggestions"] = suggestions

    return result


# ==================================================
# SAVE REVIEW IN MYSQL
# ==================================================

def save_review(
    student_id,
    filename,
    stored_filename,
    job_description,
    result
):

    db = get_db_connection()
    cursor = db.cursor()

    try:

        cursor.execute("""
            INSERT INTO resume_reviews (
                student_id,
                job_description_id,
                original_filename,
                stored_filename,
                job_description,
                ats_score,
                similarity_score,
                skill_coverage,
                matched_skills,
                missing_skills,
                suggestions,
                result_json
            )
            VALUES (
                %s, NULL, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s
            )
        """, (
            student_id,
            filename,
            stored_filename,
            job_description,
            result["overall_score"],
            result["similarity_score"],
            result["skill_match"],
            ", ".join(result["matched_skills"]),
            ", ".join(result["missing_skills"]),
            "\n".join(result["suggestions"]),
            json.dumps(result)
        ))

        db.commit()

    except Exception:

        db.rollback()
        raise

    finally:

        cursor.close()
        db.close()


# ==================================================
# GET ALL REVIEWS FROM MYSQL
# ==================================================

def get_all_reviews(student_id):

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT *
            FROM resume_reviews
            WHERE student_id = %s
            ORDER BY created_at DESC, id DESC
        """, (student_id,))

        rows = cursor.fetchall()

        reviews = []

        for row in rows:

            try:
                result = json.loads(
                    row["result_json"]
                ) if row.get("result_json") else {}

            except (json.JSONDecodeError, TypeError):
                result = {}

            # Keep database fields available to the HTML template.
            row["result_json"] = result

            # Also expose analysis values directly.
            row.update(result)

            row["id"] = row["id"]
            row["original_filename"] = row["original_filename"]
            row["stored_filename"] = row["stored_filename"]
            row["ats_score"] = row.get("ats_score") or 0

            row["job_description"] = (
                row.get("job_description") or ""
            )

            # Fallback values if JSON is missing.
            row["matched_skills"] = result.get(
                "matched_skills",
                []
            )

            row["missing_skills"] = result.get(
                "missing_skills",
                []
            )

            row["feedback"] = result.get(
                "feedback",
                []
            )

            row["suggestions"] = result.get(
                "suggestions",
                []
            )

            row["overall_score"] = row["ats_score"]

            reviews.append(row)

        return reviews

    finally:

        cursor.close()
        db.close()


# ==================================================
# MAIN RESUME REVIEW PAGE
# ==================================================

@resume_review.route("/", methods=["GET", "POST"])
def review():

    student_id = session.get("student_id")

    if not student_id:
        abort(401)

    if request.method == "POST":

        uploaded_file = request.files.get("resume")

        job_description = request.form.get(
            "job_description", ""
        ).strip()

        if not uploaded_file or not uploaded_file.filename:

            flash("Please upload your resume.", "error")

            return redirect(
                url_for("resume_review.review")
            )

        if len(job_description) < 30:

            flash("Please enter a valid job description.", "error")

            return redirect(
                url_for("resume_review.review")
            )

        if not allowed_file(uploaded_file.filename):

            flash("Only PDF and DOCX files are allowed.", "error")

            return redirect(
                url_for("resume_review.review")
            )

        uploaded_file.seek(0, os.SEEK_END)
        file_size = uploaded_file.tell()
        uploaded_file.seek(0)

        if file_size > MAX_FILE_SIZE:

            flash("Resume must be smaller than 5 MB.", "error")

            return redirect(
                url_for("resume_review.review")
            )

        original_filename = secure_filename(
            uploaded_file.filename
        )

        if not original_filename:

            flash("Invalid filename.", "error")

            return redirect(
                url_for("resume_review.review")
            )

        extension = os.path.splitext(
            original_filename
        )[1].lower()

        stored_filename = uuid.uuid4().hex + extension

        resume_path = os.path.join(
            UPLOAD_FOLDER,
            stored_filename
        )

        try:

            uploaded_file.save(resume_path)

            resume_text = extract_text(resume_path)

            if not resume_text.strip():

                raise ValueError(
                    "No readable text found in resume. "
                    "Scanned PDFs need OCR."
                )

            result = analyze_resume(
                resume_text,
                job_description
            )

            save_review(
                student_id,
                original_filename,
                stored_filename,
                job_description,
                result
            )

            flash(
                "Resume analyzed and saved successfully!",
                "success"
            )

        except Exception as error:

            if os.path.exists(resume_path):
                os.remove(resume_path)

            print(
                "RESUME REVIEW ERROR:",
                str(error)
            )

            flash(
                "Could not analyze resume. Please try again.",
                "error"
            )

        return redirect(
            url_for("resume_review.review")
        )

    try:

        reviews = get_all_reviews(student_id)

    except Exception as error:

        print("DATABASE ERROR:", str(error))

        reviews = []

        flash(
            "Could not load your previous reviews.",
            "error"
        )

    return render_template(
        "resume_review.html",
        reviews=reviews,
        result=reviews[0] if reviews else None
    )


# ==================================================
# VIEW INDIVIDUAL RESUME
# ==================================================

@resume_review.route("/view-resume/<int:review_id>")
def view_resume(review_id):

    student_id = session.get("student_id")

    if not student_id:
        abort(401)

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        cursor.execute("""
            SELECT stored_filename, original_filename
            FROM resume_reviews
            WHERE id = %s AND student_id = %s
        """, (review_id, student_id))

        row = cursor.fetchone()

    finally:

        cursor.close()
        db.close()

    if not row:
        abort(404)

    stored_filename = os.path.basename(
        row["stored_filename"]
    )

    resume_path = os.path.join(
        UPLOAD_FOLDER,
        stored_filename
    )

    if not os.path.isfile(resume_path):
        abort(404)

    extension = os.path.splitext(
        resume_path
    )[1].lower()

    if extension == ".pdf":

        return send_file(
            resume_path,
            mimetype="application/pdf",
            as_attachment=False,
            download_name=row["original_filename"]
        )

    return send_file(
        resume_path,
        as_attachment=True,
        download_name=row["original_filename"]
    )


# ==================================================
# DELETE ONE REVIEW
# ==================================================

@resume_review.route(
    "/delete/<int:review_id>",
    methods=["POST"]
)
def delete_review(review_id):

    student_id = session.get("student_id")

    if not student_id:
        abort(401)

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    stored_filename = None
    deleted = False

    try:

        cursor.execute("""
            SELECT stored_filename
            FROM resume_reviews
            WHERE id = %s AND student_id = %s
        """, (review_id, student_id))

        row = cursor.fetchone()

        if not row:

            flash("Review not found.", "error")

        else:

            stored_filename = os.path.basename(
                row["stored_filename"]
            )

            cursor.execute("""
                DELETE FROM resume_reviews
                WHERE id = %s AND student_id = %s
            """, (review_id, student_id))

            db.commit()
            deleted = True

            flash(
                "Resume review deleted successfully.",
                "success"
            )

    except Exception as error:

        db.rollback()

        print("DELETE REVIEW ERROR:", str(error))

        flash(
            "Could not delete review.",
            "error"
        )

    finally:

        cursor.close()
        db.close()

    # Delete file only after successful database deletion.
    if deleted and stored_filename:

        resume_path = os.path.join(
            UPLOAD_FOLDER,
            stored_filename
        )

        try:

            if os.path.isfile(resume_path):
                os.remove(resume_path)

        except OSError as error:

            print("FILE DELETE ERROR:", str(error))

    return redirect(
        url_for("resume_review.review_history")
    )

@resume_review.route("/history")
def review_history():

    if "student_id" not in session:
        flash("Please login first.", "error")
        return redirect(url_for("login"))

    reviews = get_all_reviews(session["student_id"])

    return render_template(
        "previous_review.html",
        reviews=reviews
    )

# ==================================================
# CLEAR ALL REVIEWS
# ==================================================

@resume_review.route(
    "/clear",
    methods=["POST"]
)
def clear_review():

    student_id = session.get("student_id")

    if not student_id:
        abort(401)

    db = None
    cursor = None

    try:

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute("""
            SELECT stored_filename
            FROM resume_reviews
            WHERE student_id = %s
        """, (student_id,))

        reviews = cursor.fetchall()

        cursor.execute("""
            DELETE FROM resume_reviews
            WHERE student_id = %s
        """, (student_id,))

        db.commit()

        # Remove the associated uploaded files.
        for review in reviews:

            filename = review.get("stored_filename")

            if filename:

                filename = os.path.basename(filename)

                file_path = os.path.join(
                    UPLOAD_FOLDER,
                    filename
                )

                if os.path.isfile(file_path):
                    try:
                        os.remove(file_path)

                    except OSError as error:
                        print("FILE DELETE ERROR:", str(error))

        flash(
            "All your resume reviews have been deleted.",
            "success"
        )

    except Exception as error:

        if db:
            db.rollback()

        print("CLEAR REVIEW ERROR:", str(error))

        flash(
            "Unable to clear resume reviews.",
            "error"
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()

    return redirect(
        url_for("resume_review.review")
    )

    

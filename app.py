"""PeterATS web app."""
from __future__ import annotations

import os

from flask import Flask, redirect, render_template, request, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from ats import ResumeParseError, analyze, read_pdf

MAX_UPLOAD_MB = 5
MAX_JOB_DESCRIPTION_CHARS = 20_000


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

    def error(message: str, status: int = 400, title: str = "We couldn't check that file"):
        return render_template("error.html", message=message, title=title), status

    @app.get("/")
    def home():
        return render_template("index.html", max_mb=MAX_UPLOAD_MB)

    @app.get("/cv-upload")
    def cv_upload():
        # Kept for old links: the upload form now lives on the home page.
        return redirect(url_for("home", _anchor="upload"))

    @app.post("/analyze")
    @app.post("/predict")  # legacy endpoint name
    def analyze_resume():
        file = request.files.get("file")
        if file is None or not file.filename:
            return error("Please choose a PDF file to upload.")
        if not file.filename.lower().endswith(".pdf"):
            return error("Only PDF files are supported. Export your resume as a PDF and try again.")
        if file.stream.read(5) != b"%PDF-":
            return error("That file doesn't look like a valid PDF.")
        file.stream.seek(0)

        try:
            parsed = read_pdf(file.stream)
        except ResumeParseError as exc:
            return error(str(exc))

        job_description = request.form.get("job_description", "")[:MAX_JOB_DESCRIPTION_CHARS]
        report = analyze(
            parsed.text,
            page_count=parsed.page_count,
            links=parsed.links,
            job_description=job_description,
        )
        return render_template("result.html", report=report, filename=file.filename)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_exc):
        return error(f"That file is too large. The limit is {MAX_UPLOAD_MB} MB.", 413)

    @app.errorhandler(404)
    def not_found(_exc):
        return error("The page you're looking for doesn't exist.", 404, title="Page not found")

    @app.errorhandler(405)
    def method_not_allowed(_exc):
        return redirect(url_for("home"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1",
            port=int(os.environ.get("PORT", "5000")))

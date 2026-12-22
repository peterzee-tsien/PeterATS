import io

from conftest import make_pdf


def upload(client, data: bytes, filename="resume.pdf", **form):
    return client.post(
        "/analyze",
        data={"file": (io.BytesIO(data), filename), **form},
        content_type="multipart/form-data",
    )


def test_home_page(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"Check your resume" in res.data
    assert b"DermaPredict" not in res.data


def test_old_upload_url_redirects(client):
    res = client.get("/cv-upload")
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/#upload")


def test_analyze_good_resume(client):
    res = upload(client, make_pdf())
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "Your ATS report" in html
    assert "Full breakdown" in html
    assert "Job match" not in html


def test_legacy_predict_endpoint(client):
    res = client.post("/predict", data={"file": (io.BytesIO(make_pdf()), "cv.pdf")},
                      content_type="multipart/form-data")
    assert res.status_code == 200
    assert b"Your ATS report" in res.data


def test_analyze_with_job_description(client):
    res = upload(client, make_pdf(), job_description="Python Django Kubernetes Terraform engineer")
    html = res.get_data(as_text=True)
    assert "Job match" in html
    assert "terraform" in html


def test_missing_file(client):
    res = client.post("/analyze", data={}, content_type="multipart/form-data")
    assert res.status_code == 400
    assert b"choose a PDF" in res.data


def test_wrong_extension(client):
    res = upload(client, b"hello", filename="resume.docx")
    assert res.status_code == 400
    assert b"Only PDF files" in res.data


def test_fake_pdf(client):
    res = upload(client, b"not a pdf at all")
    assert res.status_code == 400
    assert b"valid PDF" in res.data


def test_corrupt_pdf(client):
    res = upload(client, b"%PDF-1.4 garbage garbage")
    assert res.status_code == 400


def test_too_large(client):
    res = upload(client, b"%PDF-" + b"0" * (6 * 1024 * 1024))
    assert res.status_code == 413
    assert b"too large" in res.data


def test_get_on_analyze_redirects_home(client):
    res = client.get("/analyze")
    assert res.status_code == 302


def test_404(client):
    res = client.get("/nope")
    assert res.status_code == 404
    assert b"Page not found" in res.data

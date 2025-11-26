import os, time, shutil, requests, tempfile
from flask import Flask, request, jsonify
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
import torch
import numpy as np
from PIL import Image
import fitz
from transformers import CLIPProcessor, CLIPModel

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
ALLOWED_EXT = [".jpg", ".jpeg", ".png", ".webp"]
_clip_model = None
_clip_proc = None

def is_image(url: str):
    url = url.lower()
    return any(url.endswith(e) for e in ALLOWED_EXT)

def pdf_to_image(pdf_path):
    print("Converting pdf to img...")
    doc = fitz.open(pdf_path)
    p = doc.load_page(0)
    pix = p.get_pixmap()
    out = tempfile.mktemp(suffix=".jpg")
    pix.save(out)
    return out

def load_img(path):
    try:
        return Image.open(path).convert("RGB")
    except:
        return None

def model():
    print("Extracting image embeddings!")
    global _clip_model, _clip_proc
    if _clip_model is None:
        _clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").to(device)
        _clip_model.eval()
        _clip_proc = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
    return _clip_model, _clip_proc

def scrape_bs(url, folder, top_n=10):
    print("Scraping the website for images...")
    r = requests.get(url, timeout=15, headers={"User-Agent":"Mozilla/5.0"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text,"html.parser")

    imgs=[]
    for img in soup.find_all("img"):
        s=img.get("src")
        if not s: continue
        full = urljoin(url,s)
        if is_image(full):
            imgs.append(full)

    urls = list(dict.fromkeys(imgs))[:top_n]

    paths=[]
    for i,u in enumerate(urls,1):
        try:
            bin = requests.get(u, timeout=10).content
            p = os.path.join(folder, f"s_{i}.jpg")
            with open(p,"wb") as f:
                f.write(bin)
            paths.append(p)
        except:
            pass

    return paths

def scrape_selenium(url, folder, n=8):
    print("Scraping the dynamic website...")
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(options=chrome_options)
    driver.get(url)
    time.sleep(1)

    saved=[]

    for i in range(n):
        p = os.path.join(folder, f"shot_{i+1}.png")
        driver.save_screenshot(p)
        saved.append(p)
        driver.execute_script("window.scrollBy(0, 450)")
        time.sleep(0.8)

    driver.quit()

    return saved

def scrape(url):
    tmp = tempfile.mkdtemp()
    imgs = scrape_bs(url, tmp, top_n=20)

    if len(imgs) < 1:
        shutil.rmtree(tmp, ignore_errors=True)
        tmp = tempfile.mkdtemp()
        imgs = scrape_selenium(url, tmp, n=8)
    return imgs, tmp

def score(user, scraped):
    print("Evaluating...")
    m, proc = model()

    user_img = load_img(user)
    if user_img is None:
        return 0.0

    ims = [load_img(p) for p in scraped]
    ims = [x for x in ims if x is not None]
    if not ims:
        return 0.0

    with torch.no_grad():
        feats_user = m.get_image_features(**proc(images=user_img, return_tensors="pt").to(device))
        uf = feats_user[0].float().cpu().numpy()
    uf /= np.linalg.norm(uf)

    best = 0.0

    for im in ims:
        with torch.no_grad():
            feats = m.get_image_features(**proc(images=im, return_tensors="pt").to(device))
            f = feats[0].float().cpu().numpy()

        f /= np.linalg.norm(f)
        s = float(np.dot(uf, f))
        best = max(best, s)

    return best

# app = Flask(__name__)

# @app.route("/")
# def home():
#     return jsonify({"status":"ok"})

# @app.route("/validate", methods=["POST"])
# def api():

#     url = request.form.get("link")
#     file = request.files.get("certificate")

#     if not url or not file:
#         return jsonify({"error":"link & certificate required"}),400

#     suffix = os.path.splitext(file.filename)[1]
#     user_tmp = tempfile.mktemp(suffix=suffix)
#     file.save(user_tmp)

#     if suffix.lower() == ".pdf":
#         user_tmp = pdf_to_image(user_tmp)

#     scraped, folder = scrape(url)

#     best = score(user_tmp, scraped)

#     shutil.rmtree(folder, ignore_errors=True)
#     os.remove(user_tmp)

#     return jsonify({
#         "match": best >= 0.97,
#         "score": best
#     })

# if __name__ == "__main__":
#     app.run(host="0.0.0.0", port=2500, debug=True)

import os
import shutil
import tempfile
from fastapi import FastAPI, Form, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI()

@app.get("/")
def home():
    return {"status": "ok"}


@app.post("/validate")
async def validate(
    link: str = Form(...),
    certificate: UploadFile = File(...)
):
    if not link or not certificate:
        raise HTTPException(status_code=400, detail="link & certificate required")

    suffix = os.path.splitext(certificate.filename)[1]
    user_tmp = tempfile.mktemp(suffix=suffix)

    with open(user_tmp, "wb") as f:
        f.write(await certificate.read())

    if suffix.lower() == ".pdf":
        user_tmp = pdf_to_image(user_tmp)

    scraped, folder = scrape(link)
    best = score(user_tmp, scraped)

    shutil.rmtree(folder, ignore_errors=True)
    os.remove(user_tmp)

    return {
        "match": best >= 0.97,
        "score": best
    }
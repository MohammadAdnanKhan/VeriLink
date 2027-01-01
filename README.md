# VeriLink

Certificate verification through a public link. VeriLink takes an uploaded certificate and the URL where that certificate is published, collects the images on that page, and checks whether any of them matches the upload using CLIP image similarity.

VeriLink is one service in the [Certify](https://github.com/MohammadAdnanKhan/Certify) certificate verification platform. It works alongside [Certi-fi](https://github.com/MohammadAdnanKhan/Certi-fi), which detects forged or tampered certificates: Certi-fi checks the document itself, and VeriLink confirms it against the issuer's public copy.

## How it works

1. **Upload**: the client sends a certificate (image or PDF) and a public link. For a PDF, the first page is rendered to an image with PyMuPDF.
2. **Scrape**: the page is fetched with `requests` and parsed with BeautifulSoup. Up to 20 unique `.jpg`, `.jpeg`, `.png` or `.webp` images are downloaded.
3. **Fallback**: if no images are found, headless Chrome (Selenium) opens the page and takes 8 screenshots while scrolling down.
4. **Embed**: the certificate and every collected image are encoded with `openai/clip-vit-base-patch32`.
5. **Score**: cosine similarity is computed for each pair and the highest value is kept. A score of 0.97 or more counts as a match.

## Tech stack

- **API**: FastAPI, Uvicorn
- **Similarity model**: CLIP ViT-B/32 through Hugging Face Transformers, PyTorch
- **Scraping**: requests, BeautifulSoup, Selenium (headless Chrome)
- **Documents and images**: PyMuPDF, Pillow, NumPy

## Project structure

```
VeriLink/
├── app.py              # Scraping, scoring and the FastAPI app
├── requirements.txt
└── .gitignore
```

## Installation

### Prerequisites

- Python 3.10 or later
- Google Chrome, for the Selenium fallback

### Setup

```bash
git clone https://github.com/MohammadAdnanKhan/VeriLink.git
cd VeriLink

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
pip install fastapi uvicorn python-multipart
```

The second `pip install` is needed because the API runs on FastAPI, which `requirements.txt` does not list yet.

## Running the service

```bash
uvicorn app:app --host 0.0.0.0 --port 2500 --reload
```

The CLIP model is downloaded from Hugging Face and loaded on the first `/validate` request, so that request is slower. A GPU is used when CUDA is available.

## API

### `GET /`

Health check.

```json
{ "status": "ok" }
```

### `POST /validate`

Multipart form data:

| Field | Type | Description |
| --- | --- | --- |
| `link` | string | Public URL where the certificate is hosted |
| `certificate` | file | Certificate as JPG, PNG, WEBP or PDF |

Example:

```bash
curl -X POST http://localhost:2500/validate \
  -F "link=https://example.com/certificates/abc123" \
  -F "certificate=@certificate.pdf"
```

Response (values are illustrative):

```json
{
  "match": true,
  "score": 0.9812
}
```

| Field | Description |
| --- | --- |
| `score` | Highest cosine similarity between the upload and any image from the page. `0.0` if nothing could be compared |
| `match` | `true` when `score` is 0.97 or higher |

A request missing either field returns `422`.

## Configuration

These values are set in `app.py`:

| Setting | Value | Location |
| --- | --- | --- |
| Match threshold | `0.97` | `validate()` |
| Images scraped per page | 20 | `scrape()` |
| Fallback screenshots | 8, at 1920×1080, scrolling 450 px each | `scrape_selenium()` |
| Allowed image types | `.jpg`, `.jpeg`, `.png`, `.webp` | `ALLOWED_EXT` |
| Model | `openai/clip-vit-base-patch32` | `model()` |

## Limitations

- Only the first page of a PDF is checked.
- Image URLs must end in an allowed extension, so images served with query strings or without an extension are skipped.
- Screenshots contain the whole page, so the fallback may not reach the 0.97 threshold even for a genuine certificate.
- A link that cannot be fetched raises an unhandled error and returns `500`.
- The service fetches any URL it is given. Restrict access or validate links before exposing it publicly.

## Related services

| Service | Role |
| --- | --- |
| [Certify](https://github.com/MohammadAdnanKhan/Certify) | Setup and integration guide for the whole platform |
| [Certi-fi](https://github.com/MohammadAdnanKhan/Certi-fi) | Certificate forgery detection |
| [Template_detection_sih](https://github.com/MohammadAdnanKhan/Template_detection_sih) | Pixel-level forgery analysis |
| [NSQF-levels-and-pathways](https://github.com/MohammadAdnanKhan/NSQF-levels-and-pathways) | NSQF level prediction and course recommendations |
| [Dummy-Digilocker-API](https://github.com/MohammadAdnanKhan/Dummy-Digilocker-API) | DigiLocker API simulation |

## Author

[MohammadAdnanKhan](https://github.com/MohammadAdnanKhan)

## License

No license file is included in this repository.

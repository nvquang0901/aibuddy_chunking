# extract_pdf

Small utility package to extract text from a PDF and perform basic Unicode/format normalization.

Usage (CLI):

```bash
python -m extract_pdf.cli --pdf /path/to/file.pdf --out out.txt
```

Or from Python:

```py
from extract_pdf import extract_text
text = extract_text('/path/to/file.pdf', n_pages=None)
```

Dependencies:
- PyMuPDF (listed in requirements.txt)

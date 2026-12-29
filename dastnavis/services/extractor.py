from pathlib import Path


def extract_text_from_file(path: str | Path) -> str:
    p = Path(path)
    ext = p.suffix.lower()

    if ext == ".txt":
        raw = p.read_bytes()
        for enc in ("utf-8", "cp1251", "latin-1"):
            try:
                return raw.decode(enc).strip()
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="ignore").strip()

    if ext == ".docx":
        from docx import Document

        doc = Document(str(p))
        parts: list[str] = []
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text)
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts).strip()

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(p))
        pages = []
        for page in reader.pages:
            t = page.extract_text() or ""
            if t.strip():
                pages.append(t.strip())
        return "\n\n".join(pages).strip()

    return ""

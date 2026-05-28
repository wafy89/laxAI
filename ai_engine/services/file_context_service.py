"""File validation and text extraction for chat context."""
import re
from io import BytesIO

from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

ALLOWED_FILE_TYPES = {"application/pdf", "text/plain"}
ALLOWED_EXTENSIONS = {".pdf", ".txt"}
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5MB
MAX_EXTRACTED_TEXT_CHARS = 12000


def _get_extension(filename: str) -> str:
    if "." not in filename:
        return ""
    return f".{filename.rsplit('.', 1)[-1].lower()}"


def _fix_pdf_spacing(text: str) -> str:
    tokens = text.split()
    if not tokens:
        return text

    single_char_count = sum(1 for t in tokens if len(t) == 1)
    if single_char_count / len(tokens) < 0.5:
        return text

    # First pass: handle spaced-out characters within a line (e.g., "E i n   S e r v i c e")
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            lines.append("")
            continue
        parts = re.split(r"  +", line)
        reconstructed = [p.replace(" ", "") for p in parts if p.replace(" ", "").strip()]
        lines.append(" ".join(reconstructed))

    # Second pass: merge consecutive single-character lines into words
    merged = []
    word_chars = []
    for line in lines:
        if len(line) == 1 and line.isalpha():
            word_chars.append(line)
        else:
            if word_chars:
                merged.append("".join(word_chars))
                word_chars = []
            merged.append(line)
    if word_chars:
        merged.append("".join(word_chars))

    result = "\n".join(merged)
    return result.strip()


def _extract_pdf_text(file_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(file_bytes))
    chunks: list[str] = []
    for page in reader.pages:
        chunks.append(page.extract_text() or "")
    raw = "\n".join(chunks).strip()
    return _fix_pdf_spacing(raw)


def _extract_txt_text(file_bytes: bytes) -> str:
    try:
        return file_bytes.decode("utf-8").strip()
    except UnicodeDecodeError:
        try:
            return file_bytes.decode("latin-1").strip()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Text file encoding is not supported. Use UTF-8 or Latin-1."
            ) from exc


async def extract_and_validate_chat_file(file: UploadFile) -> str:
    """Validate optional uploaded file and return extracted text."""
    if not file or not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is missing."
        )

    extension = _get_extension(file.filename)
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only types: {', '.join(sorted(ALLOWED_FILE_TYPES))} of files are supported."
        )

    if file.content_type and file.content_type not in ALLOWED_FILE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file content type. Allowed types: {', '.join(sorted(ALLOWED_FILE_TYPES))}"
        )

    file_bytes = await file.read()
    await file.close()

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large. Maximum size is 5MB."
        )

    if extension == ".pdf":
        text = _extract_pdf_text(file_bytes)
    else:
        text = _extract_txt_text(file_bytes)

    if not text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file contains no extractable text."
        )

    if len(text) > MAX_EXTRACTED_TEXT_CHARS:
        text = text[:MAX_EXTRACTED_TEXT_CHARS]

    return text

from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
from app.parsers import parse_statement

router = APIRouter()

@router.post("/parse-bank-statement")
async def parse_bank_statement(file: UploadFile = File(...), bank_hint: Optional[str] = Form(default=None)):
    content = await file.read()
    result = parse_statement(content, bank_hint=bank_hint)
    return result.to_dict()
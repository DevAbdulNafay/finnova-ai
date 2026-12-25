"""POST /api/validate: check an upload and preview it, storing nothing (SPEC 5A)."""

from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from api.schemas import PreviewRow, ValidateResponse
from client_translator.ingest import Files, SourceFile, check, parse
from client_translator.metrics.series import revenue_total, value_at

router = APIRouter(tags=["validate"])


async def _build_files(
    pnl: UploadFile | None,
    balance_sheet: UploadFile | None,
    workbook: UploadFile | None,
) -> Files:
    if workbook is not None:
        content = await workbook.read()
        return Files(workbook=SourceFile.from_bytes(workbook.filename or "workbook", content))
    return Files(
        pnl=SourceFile.from_bytes(pnl.filename or "pnl", await pnl.read()) if pnl else None,
        balance_sheet=(
            SourceFile.from_bytes(balance_sheet.filename or "bs", await balance_sheet.read())
            if balance_sheet
            else None
        ),
    )


def _preview(files: Files) -> list[PreviewRow]:
    parsed = parse(files)
    if parsed.financials is None:
        return []
    months = parsed.financials.months[-6:]
    return [
        PreviewRow(
            month=month,
            revenue=round(revenue_total(parsed.financials, (month,)), 2),
            cash=round(value_at(parsed.financials.bs, "cash", month), 2),
        )
        for month in months
    ]


@router.post("/validate", response_model=ValidateResponse)
async def validate_upload(
    pnl: UploadFile | None = File(default=None),
    balance_sheet: UploadFile | None = File(default=None),
    workbook: UploadFile | None = File(default=None),
) -> ValidateResponse:
    files = await _build_files(pnl, balance_sheet, workbook)
    report = check(files)
    return ValidateResponse(
        ok=report.ok,
        report=report.model_dump(mode="json"),
        preview=_preview(files),
    )


__all__ = ["router"]

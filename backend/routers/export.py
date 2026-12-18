from datetime import date
from io import BytesIO

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from services.workbook import (
    WorkbookGenerationError,
    WorkbookTemplateMissingError,
    generate_workbook,
)


router = APIRouter(prefix="/api", tags=["export"])


@router.get("/export.xlsx")
def export_workbook() -> StreamingResponse:
    try:
        output = generate_workbook()
    except WorkbookTemplateMissingError as exc:
        raise HTTPException(
            status_code=500, detail="No se encontró la plantilla Excel."
        ) from exc
    except WorkbookGenerationError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"No se pudo generar el Excel: {exc}",
        ) from exc
    filename = f"Granja_Oberlin_{date.today().isoformat()}.xlsx"
    return StreamingResponse(
        BytesIO(output),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

from collections.abc import Sequence
from datetime import tzinfo
from io import BytesIO
from uuid import UUID

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from tracker.applications.models import Application

STATUS_LABELS = {
    "applied": "Aplicado",
    "interview": "Entrevista",
    "offer": "Oferta",
    "rejected": "Rechazado",
    "withdrawn": "Retirado",
    "deleted": "Eliminado",
}
PRIORITY_LABELS = {"favorite": "Favorita", "high": "Alta", "medium": "Media", "low": "Baja"}
MODALITY_LABELS = {"remote": "Remoto", "hybrid": "Híbrido", "onsite": "Presencial"}

# (header, column width)
COLUMNS = [
    ("Puesto", 30),
    ("Empresa", 22),
    ("Estado", 12),
    ("Prioridad", 11),
    ("Modalidad", 12),
    ("Salario", 14),
    ("Fuente", 14),
    ("Recruiter", 20),
    ("Enlace", 40),
    ("CV", 20),
    ("Creada", 12),
    ("Actualizada", 12),
]


def build_applications_xlsx(
    applications: Sequence[Application], cv_names: dict[UUID, str], tz: tzinfo
) -> bytes:
    """One sheet, one row per application, labels in Spanish and dates in the user's timezone."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Postulaciones"
    ws.append([header for header, _ in COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True)

    for application in applications:
        ws.append(
            [
                application.position,
                application.company,
                STATUS_LABELS.get(application.status, application.status),
                PRIORITY_LABELS.get(application.priority or "", None),
                MODALITY_LABELS.get(application.modality or "", None),
                application.salary,
                application.source,
                application.recruiter,
                application.link,
                cv_names.get(application.curriculum_id) if application.curriculum_id else None,
                # Excel has no timezones: the local date, without tzinfo
                application.created_at.astimezone(tz).date(),
                application.updated_at.astimezone(tz).date(),
            ]
        )
        row = ws[ws.max_row]
        for cell in row:
            # Text starting with "=" would be saved as a formula and run when opened
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.data_type = "s"
        link = row[8]
        link.hyperlink = link.value  # the API only accepts http(s) links
        link.style = "Hyperlink"
        for date_cell in row[10:]:
            date_cell.number_format = "DD/MM/YYYY"

    for index, (_, width) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()

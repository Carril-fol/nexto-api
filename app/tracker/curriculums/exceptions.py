from tracker.shared.errors import DomainError


class InvalidCurriculumFile(DomainError):
    status_code = 400
    detail = "Curriculum must be a PDF under 5 MB"


class CurriculumNotExists(DomainError):
    status_code = 404
    detail = "Curriculum not found"

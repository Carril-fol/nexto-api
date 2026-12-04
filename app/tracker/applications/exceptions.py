from tracker.shared.errors import DomainError


class ApplicationNotExists(DomainError):
    status_code = 404
    detail = "Job application not found"


class InvalidApplicationStatus(DomainError):
    status_code = 400
    detail = "Use DELETE to delete an application"

from tracker.shared.errors import DomainError


class ApplicationNotExists(DomainError):
    status_code = 404
    detail = "Job application not found"


class ApplicationAlreadyHasThatStatus(DomainError):
    status_code = 409
    detail = "Job application already has that status."


class ApplicationAccessDenied(DomainError):
    status_code = 403
    detail = "You don't have permission to access this application"


class InvalidApplicationStatus(DomainError):
    status_code = 400
    detail = "Use DELETE to delete an application"

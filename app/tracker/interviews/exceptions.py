from tracker.shared.errors import DomainError


class InterviewNotExists(DomainError):
    status_code = 404
    detail = "Interview not found"

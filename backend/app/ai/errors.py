"""Errors raised by the AI compatibility layer."""


class IntegrationError(Exception):
    def __init__(self, status_code: int, detail):
        super().__init__(detail if isinstance(detail, str) else str(detail))
        self.status_code = status_code
        self.detail = detail

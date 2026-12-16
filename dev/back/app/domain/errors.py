class ApiError(Exception):
    """A refusal the client can show: stable English code, French message for people."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message

"""
Exceptions personnalisées pour CHARIOW AI MANAGER.
"""


class ChariowException(Exception):
    """Exception de base."""
    def __init__(self, message: str, code: str = "GENERIC_ERROR", details: dict = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(self.message)


class AgentException(ChariowException):
    """Exception liée aux agents."""
    pass


class OrchestratorException(ChariowException):
    """Exception liée à l'orchestrateur."""
    pass


class MemoryException(ChariowException):
    """Exception liée à la mémoire."""
    pass


class SecurityException(ChariowException):
    """Exception liée à la sécurité."""
    pass


class ValidationException(ChariowException):
    """Exception de validation."""
    pass


class PipelineException(ChariowException):
    """Exception de pipeline."""
    pass

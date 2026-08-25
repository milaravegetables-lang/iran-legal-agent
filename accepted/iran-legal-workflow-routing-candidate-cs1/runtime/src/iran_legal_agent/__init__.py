"""Iran Legal Agent Runtime."""

from .version import RUNTIME_VERSION

__version__ = RUNTIME_VERSION

from .service import LegalAgentService

__all__ = ["LegalAgentService", "__version__"]

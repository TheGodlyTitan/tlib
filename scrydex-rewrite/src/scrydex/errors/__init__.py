"""SDK exceptions with no runtime imports from other SDK modules."""
from .scrydex_exception import *
from .config_error import *
from .api_error import *
from .storage_error import *
from .model_error import *
from .library_error import *
from .webhook_error import *
from .not_found_error import *
from .authentication_error import *
from .authorization_error import *
from .credit_cap_error import *
from .connection_failed_error import *
from .server_error import *
from .rate_limit_error import *
from .plan_access_error import *
from .unknown_plan_error import *
from .local_only_error import *
from .unsupported_language_error import *
from .unsupported_resource_error import *
from .query_error import *
from .storage_required_error import *
from .storage_migration_error import *
from .model_validation_error import *
from .webhook_signature_error import *
from .image_error import *


__all__ = (
    "ScrydexException",
    "ConfigError",
    "APIError",
    "StorageError",
    "ModelError",
    "LibraryError",
    "NotFoundError",
    "AuthenticationError",
    "AuthorizationError",
    "CreditCapError",
    "ConnectionFailedError",
    "ServerError",
    "RateLimitError",
    "PlanAccessError",
    "UnknownPlanError",
    "LocalOnlyError",
    "UnsupportedLanguageError",
    "UnsupportedResourceError",
    "QueryError",
    "StorageRequiredError",
    "StorageMigrationError",
    "ModelValidationError",
    "WebhookError",
    "WebhookSignatureError",
    "ImageError",
)

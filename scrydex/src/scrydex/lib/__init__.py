"""Provide types shared across games.

Game-specific enums live in ``scrydex.<game>.enums``.

Notes
-----
See ``docs/architecture.md`` for the namespace convention.
"""
from .enums             import *
from .aliases           import *
from .tcgs              import *
from .product_condition import *
from .legality_status   import *
from .grading_company   import *
from .card_condition    import *
from .currency_code     import *
from .trend_period      import *
from .grade_value       import *
from .marketplace       import *
from .image_size        import *
from .image_type        import *
from .price_type        import *
from .language          import *
from .sync              import *

__all__ = (
    "ScrydexEnum",
    "ListOrEmpty",
    "StrList",
    "ApiDate",
    "TCG",
    "ProductCondition",
    "LegalityStatus",
    "TrendPeriod",
    "PriceType",
    "CardCondition",
    "ImageType",
    "ImageSize",
    "CurrencyCode",
    "GradingCompany",
    "GradeValue",
    "Marketplace",
    "SyncResult",
)

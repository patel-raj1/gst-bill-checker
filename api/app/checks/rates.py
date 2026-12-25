"""GST rates by date.

- 22 September 2025: 12% and 28% end for most goods, 40% begins.
  CBIC Notification 9/2025-Central Tax (Rate), which replaced 1/2017.
- 1 February 2026: 28% ends for pan masala and tobacco too.
  CBIC Notification 19/2025-Central Tax (Rate).

The notifications list the central half of the tax, so 2.5% there is a 5% rate here.
"""

from datetime import date
from decimal import Decimal

NEW_RATES_FROM = date(2025, 9, 22)
TOBACCO_28_ENDED = date(2026, 2, 1)

_OLD = frozenset(map(Decimal, ("0", "0.25", "1.5", "3", "5", "12", "18", "28")))
_NEW = frozenset(map(Decimal, ("0", "0.25", "1.5", "3", "5", "18", "40")))


def allowed_rates(on: date) -> frozenset[Decimal]:
    return _NEW if on >= NEW_RATES_FROM else _OLD

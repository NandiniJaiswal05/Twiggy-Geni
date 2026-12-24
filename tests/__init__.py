"""Never let temporary test users be created against a configured cloud store."""

import os

if os.getenv("TWIGGY_FIRESTORE_DATABASE") or os.getenv("TWIGGY_FIRESTORE_PROJECT"):
    raise RuntimeError("Run the test suite with cloud database settings unset.")

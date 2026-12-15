"""Chiffrement des secrets côté serveur (Fernet)."""
from __future__ import annotations

import base64
import hashlib
import os

from cryptography.fernet import Fernet


def _fernet() -> Fernet:
    raw = os.environ.get("SECRETS_ENCRYPTION_KEY")
    if not raw:
        raise RuntimeError(
            "SECRETS_ENCRYPTION_KEY manquante : impossible de chiffrer/déchiffrer un secret. "
            "Générer une clé avec: python -c \"from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())\""
        )
    key = hashlib.sha256(raw.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()

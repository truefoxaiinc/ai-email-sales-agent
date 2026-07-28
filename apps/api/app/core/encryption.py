from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class TokenEncryptionService:
    def __init__(self, key: str | bytes | None = None) -> None:
        configured = key or get_settings().oauth_token_encryption_key.get_secret_value()
        self._fernet = Fernet(configured.encode() if isinstance(configured, str) else configured)

    def encrypt(self, value: str) -> str:
        return self._fernet.encrypt(value.encode()).decode()

    def decrypt(self, value: str) -> str:
        try:
            return self._fernet.decrypt(value.encode()).decode()
        except InvalidToken as error:
            raise ValueError("Unable to decrypt OAuth credential") from error


token_encryption = TokenEncryptionService()

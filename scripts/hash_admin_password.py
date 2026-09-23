"""Genera de forma local el valor seguro de ADMIN_PASSWORD_HASH."""

from getpass import getpass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.security import hash_admin_password


def main() -> None:
    password = getpass("Nueva contraseña administrativa (mínimo 6 caracteres): ")
    confirmation = getpass("Repite la contraseña: ")
    if password != confirmation:
        raise SystemExit("Las contraseñas no coinciden")
    print(hash_admin_password(password))


if __name__ == "__main__":
    main()

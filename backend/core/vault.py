"""
ARIA Encrypted Vault.
Securely stores account credentials locally.
"""
import json
import logging
import os
from base64 import urlsafe_b64encode

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger("vault")

_home = os.path.expanduser("~")
VAULT_DIR = os.path.join(_home, "aria", "vault")
VAULT_FILE = os.path.join(VAULT_DIR, "secrets.enc")

# Ensure directory exists
os.makedirs(VAULT_DIR, exist_ok=True)

def _get_or_create_key() -> bytes:
    """Gets the master key from environment or creates a local one if none exists."""
    master_key = os.getenv("ARIA_MASTER_KEY")
    key_file = os.path.join(VAULT_DIR, ".master.key")
    
    if master_key:
        # Derive a fernet key from the string
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"aria_salt_123",
            iterations=100000,
        )
        return urlsafe_b64encode(kdf.derive(master_key.encode()))
        
    if os.path.exists(key_file):
        with open(key_file, "rb") as f:
            return f.read()
            
    # Generate and save a new key
    key = Fernet.generate_key()
    with open(key_file, "wb") as f:
        f.write(key)
    # Hide the key file on Windows
    if os.name == 'nt':
        import ctypes
        FILE_ATTRIBUTE_HIDDEN = 0x02
        ret = ctypes.windll.kernel32.SetFileAttributesW(key_file, FILE_ATTRIBUTE_HIDDEN)
    
    return key

_fernet = Fernet(_get_or_create_key())

def _load_vault() -> dict:
    if not os.path.exists(VAULT_FILE):
        return {}
    try:
        with open(VAULT_FILE, "rb") as f:
            encrypted_data = f.read()
            decrypted_data = _fernet.decrypt(encrypted_data)
            return json.loads(decrypted_data.decode())
    except Exception as e:
        log.error("Failed to load vault: %s", e)
        return {}

def _save_vault(data: dict):
    try:
        json_data = json.dumps(data).encode()
        encrypted_data = _fernet.encrypt(json_data)
        with open(VAULT_FILE, "wb") as f:
            f.write(encrypted_data)
    except Exception as e:
        log.error("Failed to save vault: %s", e)

def save_credential(service: str, username: str, password: str) -> bool:
    """Save a new credential to the vault."""
    vault = _load_vault()
    vault[service.lower()] = {
        "username": username,
        "password": password
    }
    _save_vault(vault)
    log.info("Saved credential for %s", service)
    return True

def get_all_services() -> list:
    """Return a list of services managed by ARIA."""
    vault = _load_vault()
    return list(vault.keys())

def get_credential(service: str) -> dict:
    """Retrieve a credential."""
    vault = _load_vault()
    return vault.get(service.lower())

def delete_service(service: str) -> bool:
    """Remove a credential from the vault."""
    vault = _load_vault()
    if service.lower() in vault:
        del vault[service.lower()]
        _save_vault(vault)
        log.info("Deleted credential for %s", service)
        return True
    return False


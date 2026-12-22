import json
import os
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore

load_dotenv()

DEFAULT_SUBSCRIPTION_DAYS = int(os.getenv("DEFAULT_SUBSCRIPTION_DAYS", "30"))
APP_STORAGE_SECRET = os.getenv("APP_STORAGE_SECRET", "change-this-secret-key-2026")
SERVICES = ("maid", "painter", "electrician", "carpenter")
VALID_ROLES = ("customer", "worker")


def _build_credentials() -> credentials.Certificate:
    raw_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    if raw_json:
        parsed = json.loads(raw_json)
        if isinstance(parsed.get("private_key"), str):
            parsed["private_key"] = parsed["private_key"].replace("\\n", "\n")
        return credentials.Certificate(parsed)

    cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH", "./serviceAccountKey.json").strip()
    if cred_path and os.path.exists(cred_path):
        return credentials.Certificate(cred_path)

    raise ValueError(
        "Firebase credentials missing. Set FIREBASE_SERVICE_ACCOUNT_JSON (recommended for Vercel) "
        "or FIREBASE_CREDENTIALS_PATH."
    )


def init_firestore():
    api_key = os.getenv("FIREBASE_WEB_API_KEY", "").strip()
    if not api_key:
        raise ValueError("FIREBASE_WEB_API_KEY is missing in environment variables.")

    if not firebase_admin._apps:
        cred = _build_credentials()
        firebase_admin.initialize_app(cred)

    return firestore.client(), api_key


db, FIREBASE_WEB_API_KEY = init_firestore()
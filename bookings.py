from datetime import datetime, timezone
from firebase_admin import firestore
from firebase_config import db


def is_subscription_active(worker_doc: dict) -> bool:
    if not worker_doc.get("is_subscribed"):
        return False
    expires_at = worker_doc.get("subscription_expires_at")
    if not expires_at:
        return False
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at > datetime.now(timezone.utc)


def _month_start_iso() -> str:
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc).isoformat()


@firestore.transactional
def _create_booking_tx(transaction, customer_uid: str, worker_uid: str, note: str = "") -> dict:
    customer_ref = db.collection("users").document(customer_uid)
    worker_ref = db.collection("worker_profiles").document(worker_uid)

    customer_snap = customer_ref.get(transaction=transaction)
    worker_snap = worker_ref.get(transaction=transaction)

    if not customer_snap.exists:
        raise LookupError("Customer not found")
    if not worker_snap.exists:
        raise LookupError("Worker not found")

    worker_data = worker_snap.to_dict() or {}
    subscribed = is_subscription_active(worker_data)

    # Unsubscribed worker: max 1 non-cancelled booking per calendar month
    if not subscribed:
        month_start = _month_start_iso()
        existing_query = (
            db.collection("bookings")
            .where("worker_uid", "==", worker_uid)
            .where("created_at", ">=", month_start)
        )
        active_month_bookings = [
            b.to_dict()
            for b in existing_query.stream(transaction=transaction)
            if (b.to_dict() or {}).get("status") != "cancelled"
        ]
        if len(active_month_bookings) >= 1:
            raise PermissionError(
                "Is worker ka is mahine ka 1 free booking quota poora ho chuka hai. Unlimited bookings ke liye monthly subscription zaroori hai."
            )

    booking_ref = db.collection("bookings").document()
    booking_payload = {
        "booking_id": booking_ref.id,
        "customer_uid": customer_uid,
        "worker_uid": worker_uid,
        "service_type": worker_data.get("service_type", ""),
        "price": worker_data.get("base_price", 0),
        "customer_fee": 0,
        "note": note,
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    transaction.set(booking_ref, booking_payload)
    return booking_payload


def create_booking(customer_uid: str, worker_uid: str, note: str = "") -> dict:
    tx = db.transaction()
    return _create_booking_tx(tx, customer_uid, worker_uid, note)
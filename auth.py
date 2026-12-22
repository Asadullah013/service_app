from datetime import datetime, timedelta, timezone
import httpx
from nicegui import app, ui
from firebase_admin import auth as fb_auth
from firebase_config import db, FIREBASE_WEB_API_KEY, DEFAULT_SUBSCRIPTION_DAYS
from location_picker import render_location_autocomplete

WORKER_CATEGORIES = ["Electrician", "Plumber", "Maid", "AC Technician", "Carpenter"]


async def _firebase_password_signin(email: str, password: str) -> dict:
    if not FIREBASE_WEB_API_KEY:
        raise RuntimeError("FIREBASE_WEB_API_KEY is missing in .env")

    url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_WEB_API_KEY}"
    payload = {
        "email": email,
        "password": password,
        "returnSecureToken": True,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(url, json=payload)
    data = resp.json()
    if resp.status_code != 200:
        err_msg = data.get("error", {}).get("message", "Invalid email or password")
        raise RuntimeError(err_msg)
    return data


def _load_user_session(uid: str, email: str):
    user_doc_ref = db.collection("users").document(uid)
    user_snap = user_doc_ref.get()
    user_data = user_snap.to_dict() if user_snap.exists else {}

    name = user_data.get("name") or email.split("@")[0]
    role = user_data.get("role") or "customer"
    favs = user_data.get("favourites") or []

    app.storage.user["uid"] = uid
    app.storage.user["email"] = email
    app.storage.user["name"] = name
    app.storage.user["role"] = role
    app.storage.user["favourites"] = favs


def render_auth_dialog(on_success=None):
    mode_state = {"is_signup": False}
    form_state = {
        "name": "",
        "email": "",
        "password": "",
        "role": "customer",
        "category": "Electrician",
        "location": "",
        "rate": 1000,
    }

    with ui.dialog() as dialog, ui.card().classes(
        "bg-[#0f172a] text-white border border-slate-700/80 rounded-2xl w-full max-w-md p-5 shadow-2xl"
    ):
        with ui.row().classes("w-full items-start justify-between gap-2 mb-3"):
            with ui.row().classes("items-center gap-2.5"):
                with ui.element("div").classes(
                    "w-10 h-10 rounded-xl bg-sky-500/15 border border-sky-500/30 "
                    "flex items-center justify-center text-sky-400"
                ):
                    ui.icon("lock_person", size="20px")
                with ui.column().classes("gap-0"):
                    title_label = ui.label("Login").classes("text-lg font-bold leading-tight")
                    subtitle_label = ui.label("Sign in to your HomeCare account").classes("text-xs text-slate-400")
            ui.button(icon="close", on_click=dialog.close).props("flat round dense color=grey-4")

        with ui.row().classes("w-full gap-2 mb-3 p-1 rounded-xl bg-slate-900/90 border border-slate-800"):
            login_tab_btn = ui.button(
                "Login",
                on_click=lambda: _set_mode(False),
            ).props("unelevated dense").classes("flex-1 rounded-lg bg-sky-500 text-white font-semibold")
            signup_tab_btn = ui.button(
                "Sign Up",
                on_click=lambda: _set_mode(True),
            ).props("flat dense").classes("flex-1 rounded-lg text-slate-300 font-semibold")

        name_input = ui.input(
            "Full Name",
            value=form_state["name"],
            on_change=lambda e: form_state.update({"name": (e.value or "").strip()}),
        ).props("dark outlined dense").classes("w-full mb-2.5")

        email_input = ui.input(
            "Email",
            value=form_state["email"],
            on_change=lambda e: form_state.update({"email": (e.value or "").strip()}),
        ).props("dark outlined dense").classes("w-full mb-2.5")

        password_input = ui.input(
            "Password",
            password=True,
            password_toggle_button=True,
            value=form_state["password"],
            on_change=lambda e: form_state.update({"password": e.value or ""}),
        ).props("dark outlined dense").classes("w-full mb-2.5")

        role_select = ui.select(
            options={"customer": "Customer", "worker": "Service Worker"},
            value=form_state["role"],
            label="Account Type",
            on_change=lambda e: form_state.update({"role": e.value or "customer"}),
        ).props("dark outlined dense").classes("w-full mb-2.5")

        with ui.column().classes("w-full gap-2.5 mb-2.5 p-3 rounded-xl bg-slate-900/60 border border-slate-800") as worker_fields:
            ui.label("Worker Details").classes("text-[11px] font-bold uppercase tracking-wider text-sky-400")
            ui.select(
                options=WORKER_CATEGORIES,
                value=form_state["category"],
                label="Service Category",
                on_change=lambda e: form_state.update({"category": e.value or "Electrician"}),
            ).props("dark outlined dense").classes("w-full")

            render_location_autocomplete(
                label="Service City / Area",
                value=form_state["location"],
                on_select=lambda loc: form_state.update({"location": loc}),
                placeholder="Type city name (e.g. Karachi, Lahore)...",
                width_class="w-full",
            )

            ui.number(
                "Rate (PKR)",
                value=form_state["rate"],
                min=0,
                step=100,
                on_change=lambda e: form_state.update({"rate": float(e.value or 0)}),
            ).props("dark outlined dense").classes("w-full")

        error_label = ui.label("").classes("text-xs text-rose-400 min-h-[18px] mb-2")
        submit_btn = ui.button("Login", on_click=lambda: _handle_submit()).props("unelevated").classes(
            "w-full rounded-xl py-2.5 font-semibold bg-gradient-to-r from-sky-500 to-indigo-600 text-white"
        )

        def _refresh_visibility():
            is_signup = mode_state["is_signup"]
            is_worker = is_signup and (form_state["role"] == "worker")
            name_input.set_visibility(is_signup)
            role_select.set_visibility(is_signup)
            worker_fields.set_visibility(is_worker)

            if is_signup:
                title_label.set_text("Create Account")
                subtitle_label.set_text("Join HomeCare as a customer or service worker")
                submit_btn.set_text("Sign Up")
                signup_tab_btn.classes(replace="flex-1 rounded-lg bg-sky-500 text-white font-semibold")
                login_tab_btn.classes(replace="flex-1 rounded-lg text-slate-300 font-semibold")
            else:
                title_label.set_text("Login")
                subtitle_label.set_text("Sign in to your HomeCare account")
                submit_btn.set_text("Login")
                login_tab_btn.classes(replace="flex-1 rounded-lg bg-sky-500 text-white font-semibold")
                signup_tab_btn.classes(replace="flex-1 rounded-lg text-slate-300 font-semibold")

        def _set_mode(signup: bool):
            mode_state["is_signup"] = signup
            error_label.set_text("")
            _refresh_visibility()

        role_select.on_value_change(lambda e: _refresh_visibility())
        _refresh_visibility()

        async def _handle_submit():
            error_label.set_text("")
            email = (form_state["email"] or "").strip()
            password = form_state["password"] or ""

            if not email or not password:
                error_label.set_text("Email aur password dono zaroori hain.")
                return

            submit_btn.disable()
            try:
                if mode_state["is_signup"]:
                    name = (form_state["name"] or "").strip() or email.split("@")[0]
                    role = form_state["role"] or "customer"
                    city = (form_state["location"] or "").strip()

                    if role == "worker" and not city:
                        error_label.set_text("Worker account ke liye city/area select karein.")
                        return

                    user_record = fb_auth.create_user(
                        email=email,
                        password=password,
                        display_name=name,
                    )
                    uid = user_record.uid
                    now_utc = datetime.now(timezone.utc)

                    user_doc = {
                        "uid": uid,
                        "name": name,
                        "email": email,
                        "role": role,
                        "location": city,
                        "favourites": [],
                        "created_at": now_utc.isoformat(),
                    }
                    db.collection("users").document(uid).set(user_doc)

                    if role == "worker":
                        sub_days = int(DEFAULT_SUBSCRIPTION_DAYS or 30)
                        expires_at = (now_utc + timedelta(days=sub_days)).isoformat()
                        category = form_state["category"] or "Electrician"
                        rate_val = float(form_state["rate"] or 0)
                        worker_doc = {
                            "uid": uid,
                            "name": name,
                            "email": email,
                            "service_type": category,
                            "location": city,
                            "base_price": rate_val,
                            "rating": 5,
                            "reviews_count": 0,
                            "is_subscribed": True,
                            "subscription_expires_at": expires_at,
                            "created_at": now_utc.isoformat(),
                        }
                        db.collection("worker_profiles").document(uid).set(worker_doc)

                    _load_user_session(uid, email)
                    ui.notify("Account successfully ban gaya!", type="positive")
                else:
                    auth_resp = await _firebase_password_signin(email, password)
                    uid = auth_resp.get("localId")
                    if not uid:
                        raise RuntimeError("Login response mein UID nahi mila.")
                    _load_user_session(uid, email)
                    ui.notify("Successfully logged in!", type="positive")

                dialog.close()
                if on_success:
                    res = on_success()
                    if hasattr(res, "__await__"):
                        await res

            except Exception as exc:
                error_label.set_text(str(exc))
            finally:
                submit_btn.enable()

    return dialog
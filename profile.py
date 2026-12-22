import os
from datetime import datetime, timedelta, timezone
from nicegui import app, ui
from bookings import is_subscription_active
from firebase_config import db


def render_profile_dialog(on_update):
    dialog = ui.dialog()

    with dialog, ui.card().classes(
        "w-80 sm:w-96 bg-[#0f172a] text-white border border-slate-700/80 rounded-2xl p-5 gap-3.5 shadow-2xl"
    ) as card:
        pass

    def logout():
        for key in ("uid", "email", "name", "role", "favourites", "only_favs"):
            app.storage.user.pop(key, None)
        app.storage.user["uid"] = None
        app.storage.user["role"] = "customer"
        app.storage.user["favourites"] = []
        app.storage.user["only_favs"] = False
        dialog.close()
        ui.notify("Logged out successfully", type="info")
        if on_update:
            on_update()

    def populate():
        card.clear()
        uid = app.storage.user.get("uid")
        if not uid:
            return
        user_data = db.collection("users").document(uid).get().to_dict() or {}
        role = user_data.get("role") or app.storage.user.get("role") or "customer"
        app.storage.user["role"] = role
        if "favourites" in user_data:
            app.storage.user["favourites"] = list(user_data.get("favourites") or [])

        name = user_data.get("name", app.storage.user.get("name", ""))
        initials = "".join(p[0] for p in name.split()[:2]).upper() or "U"

        with card:
            with ui.row().classes("w-full items-center justify-between"):
                with ui.row().classes("items-center gap-3"):
                    ui.label(initials).classes(
                        "w-11 h-11 rounded-2xl bg-gradient-to-br from-sky-500 to-indigo-600 "
                        "flex items-center justify-center font-extrabold text-sm text-white"
                    )
                    with ui.column().classes("gap-0.5"):
                        ui.label(name or "My Profile").classes("text-lg font-bold text-white leading-tight")
                        ui.label(role.upper()).classes(
                            "text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full "
                            "bg-sky-500/15 text-sky-300 border border-sky-500/25 w-fit"
                        )
                ui.button(icon="close", on_click=dialog.close).props("flat round dense color=grey-4")

            if role == "worker":
                w_ref = db.collection("worker_profiles").document(uid)
                w_data = w_ref.get().to_dict() or {}
                sub_active = is_subscription_active(w_data)

                with ui.card().classes(
                    "w-full bg-slate-900/80 border border-slate-800 rounded-xl p-3.5 gap-2"
                ):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label("Membership Plan").classes("text-xs text-slate-400")
                        ui.label("PRO ACTIVE" if sub_active else "FREE TIER").classes(
                            "text-[10px] font-bold px-2 py-0.5 rounded-full "
                            + (
                                "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                                if sub_active
                                else "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                            )
                        )
                    ui.label(
                        "Unlimited monthly bookings enabled."
                        if sub_active
                        else "Limited to 1 free booking per month."
                    ).classes("text-xs text-slate-300")

                rate_input = ui.number(
                    "Rate per visit (Rs)",
                    value=w_data.get("base_price", w_data.get("rate", 1000)),
                    min=0,
                    step=100,
                ).props("dark outlined dense").classes("w-full")

                def save_rate():
                    w_ref.update({"base_price": float(rate_input.value or 1000)})
                    ui.notify("Rate updated!", type="positive")
                    if on_update:
                        on_update()

                def buy_subscription():
                    days = int(os.getenv("DEFAULT_SUBSCRIPTION_DAYS", "30"))
                    exp = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
                    w_ref.update({"is_subscribed": True, "subscription_expires_at": exp})
                    ui.notify("Monthly Subscription Activated! Ab unlimited bookings milengi.", type="positive")
                    populate()
                    if on_update:
                        on_update()

                ui.button("Save Rate", icon="save", on_click=save_rate).props("outline color=primary").classes(
                    "w-full rounded-xl py-2 font-semibold"
                )
                if not sub_active:
                    ui.button(
                        "Activate Monthly Subscription (Unlimited)",
                        icon="workspace_premium",
                        on_click=buy_subscription,
                    ).props("unelevated").classes(
                        "w-full rounded-xl py-2 font-semibold "
                        "bg-gradient-to-r from-sky-500 to-indigo-600 text-white"
                    )

            ui.separator().classes("bg-slate-800 my-0.5")
            ui.button("Logout", icon="logout", on_click=logout).props("outline color=negative").classes(
                "w-full rounded-xl py-2 font-semibold"
            )

    dialog.on("show", populate)
    return dialog
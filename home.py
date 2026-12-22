from firebase_admin import firestore
from nicegui import app, ui
from firebase_config import db
from bookings import create_booking


def _normalize_service(raw: str) -> str:
    cleaned = (raw or "Electrician").strip()
    if cleaned.lower() == "ac technician":
        return "AC Technician"
    return cleaned.title()


def _initials(name: str) -> str:
    parts = [p for p in (name or "W").strip().split() if p]
    if not parts:
        return "W"
    return (parts[0][0] + (parts[1][0] if len(parts) > 1 else "")).upper()


def fetch_workers() -> list[dict]:
    docs = db.collection("worker_profiles").stream()
    items = []
    for d in docs:
        data = d.to_dict() or {}
        location = data.get("location") or data.get("area") or data.get("city") or "Karachi"
        price = data.get("base_price") if data.get("base_price") is not None else data.get("rate", 1000)
        items.append({
            "uid": data.get("uid", d.id),
            "service": _normalize_service(data.get("service_type") or data.get("category")),
            "name": data.get("name", "Worker"),
            "location": location,
            "city": data.get("city") or location,
            "price": float(price),
            "rating": int(data.get("rating", 4)),
        })
    return items


def stars_text(rating: int) -> str:
    rating = max(0, min(5, int(rating or 0)))
    return "★" * rating + "☆" * (5 - rating)


def render_home():
    state = app.storage.user
    active_worker = {"data": None}
    worker_cache = {"items": None}

    detail_dialog = ui.dialog()
    with detail_dialog, ui.card().classes(
        "w-80 sm:w-96 bg-[#0f172a] text-white border border-slate-700/80 rounded-2xl p-5 gap-3 shadow-2xl"
    ):
        with ui.row().classes("w-full items-start justify-between gap-2"):
            with ui.row().classes("items-center gap-3"):
                d_avatar = ui.label("W").classes(
                    "w-12 h-12 rounded-2xl bg-gradient-to-br from-sky-500 to-indigo-600 "
                    "flex items-center justify-center font-extrabold text-base text-white shrink-0"
                )
                with ui.column().classes("gap-0.5"):
                    d_service = ui.label().classes(
                        "text-[11px] font-bold uppercase tracking-wider text-sky-400"
                    )
                    d_name = ui.label().classes("text-xl font-bold text-white leading-tight")
            ui.button(icon="close", on_click=detail_dialog.close).props("flat round dense color=grey-4")

        with ui.row().classes(
            "w-full items-center justify-between bg-slate-900/80 border border-slate-800 rounded-xl px-3.5 py-2.5"
        ):
            with ui.column().classes("gap-0.5"):
                ui.label("Per Visit Rate").classes("text-[11px] text-slate-400")
                d_price = ui.label().classes("text-emerald-400 font-extrabold text-lg leading-none")
            with ui.column().classes("items-end gap-0.5"):
                d_stars = ui.label().classes("text-amber-400 text-sm leading-none")
                d_city = ui.label().classes("text-slate-400 text-xs")

        d_book_btn = ui.button("Book Now (Free for Customer)", icon="event_available").props(
            "unelevated"
        ).classes(
            "w-full rounded-xl py-2.5 font-semibold "
            "bg-gradient-to-r from-sky-500 to-indigo-600 text-white"
        )
        d_fav_btn = ui.button("Add to Favourite", icon="star_border").props(
            "outline color=amber"
        ).classes("w-full rounded-xl py-2 font-semibold")

    with ui.column().classes("w-full max-w-6xl mx-auto px-4 py-5 gap-4"):
        summary_row = ui.row().classes("w-full items-center justify-between gap-2 flex-wrap")
        grid_container = ui.element("div").classes(
            "w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
        )

    def refresh_grid(force_fetch: bool = False):
        summary_row.clear()
        grid_container.clear()

        if force_fetch or worker_cache["items"] is None:
            worker_cache["items"] = fetch_workers()
        workers = worker_cache["items"]

        q = (state.get("search") or "").strip().lower()
        cat = state.get("category") or "All"
        loc = (state.get("location") or "").strip()
        sort = state.get("sort") or "default"
        favs = set(state.get("favourites") or [])

        filtered = []
        for w in workers:
            if cat != "All" and w["service"].lower() != cat.lower():
                continue
            if loc and loc != "All":
                loc_l = loc.lower()
                w_loc_l = (w["location"] or "").lower()
                w_city_l = (w["city"] or "").lower()
                if loc_l not in w_loc_l and loc_l not in w_city_l and w_loc_l not in loc_l:
                    continue
            if state.get("only_favs") and w["uid"] not in favs:
                continue
            if q and q not in f"{w['service']} {w['name']} {w['location']} {w['city']} {w['price']}".lower():
                continue
            filtered.append(w)

        if sort in ("price_asc", "rate_low"):
            filtered.sort(key=lambda x: x["price"])
        elif sort in ("price_desc", "rate_high"):
            filtered.sort(key=lambda x: x["price"], reverse=True)
        elif sort in ("rating_desc", "rating_high"):
            filtered.sort(key=lambda x: x["rating"], reverse=True)

        with summary_row:
            ui.label(f"{len(filtered)} service providers available").classes(
                "text-sm font-medium text-slate-300"
            )
            chips = []
            if cat != "All":
                chips.append(cat)
            if loc and loc != "All":
                chips.append(loc)
            if state.get("only_favs"):
                chips.append("Favourites")
            if q:
                chips.append(f'"{q}"')
            if chips:
                with ui.row().classes("items-center gap-1.5 flex-wrap"):
                    for chip in chips:
                        ui.label(chip).classes(
                            "text-[11px] font-semibold px-2.5 py-1 rounded-full "
                            "bg-sky-500/15 text-sky-300 border border-sky-500/30"
                        )

        with grid_container:
            if not filtered:
                with ui.card().classes(
                    "hc-worker-card col-span-full p-8 items-center text-center gap-2"
                ):
                    ui.icon("search_off", size="32px").classes("text-slate-500")
                    ui.label("Koi worker nahi mila.").classes("text-slate-300 font-semibold")
                    ui.label("Filters ya city change karke dobara try karein.").classes(
                        "text-xs text-slate-500"
                    )
                return

            for w in filtered:
                is_fav = w["uid"] in favs
                with ui.card().classes("hc-worker-card cursor-pointer p-4 gap-3").on(
                    "click", lambda _, item=w: open_worker_card(item)
                ):
                    with ui.row().classes("w-full items-center justify-between gap-2"):
                        ui.label(w["service"]).classes(
                            "text-[11px] font-bold uppercase tracking-wider px-2.5 py-1 rounded-full "
                            "bg-sky-500/15 text-sky-300 border border-sky-500/25"
                        )
                        with ui.row().classes("items-center gap-1.5"):
                            ui.label(stars_text(w["rating"])).classes("text-amber-400 text-xs")
                            if is_fav:
                                ui.icon("star", size="15px").classes("text-amber-400")

                    with ui.row().classes("w-full items-center gap-3"):
                        ui.label(_initials(w["name"])).classes(
                            "w-11 h-11 rounded-xl bg-slate-800 border border-slate-700/80 "
                            "flex items-center justify-center font-bold text-sm text-sky-300 shrink-0"
                        )
                        with ui.column().classes("gap-0.5 min-w-0 flex-1"):
                            ui.label(w["name"]).classes("font-bold text-base text-white truncate")
                            with ui.row().classes("items-center gap-1 text-slate-400 text-xs"):
                                ui.icon("location_on", size="13px").classes("text-slate-500 shrink-0")
                                ui.label(w["location"]).classes("truncate")

                    ui.separator().classes("bg-slate-800/80")

                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.row().classes("items-baseline gap-1"):
                            ui.label(f"Rs {int(w['price']):,}").classes(
                                "text-emerald-400 font-extrabold text-base"
                            )
                            ui.label("/ visit").classes("text-[11px] text-slate-400")
                        ui.label("View & Book →").classes("text-xs font-semibold text-sky-400")

    def handle_book():
        worker = active_worker["data"]
        if not worker:
            return
        uid = state.get("uid")
        if not uid:
            ui.notify("Pehle Customer account se Login karein", type="warning")
            return
        try:
            create_booking(customer_uid=uid, worker_uid=worker["uid"])
            ui.notify(
                f"{worker['name']} ki booking ho gayi (Customer ke liye 100% Free)!",
                type="positive",
            )
            detail_dialog.close()
        except PermissionError as err:
            ui.notify(str(err), type="negative")
        except Exception as err:
            ui.notify(f"Error: {err}", type="negative")

    def handle_fav():
        worker = active_worker["data"]
        if not worker:
            return
        favs = set(state.get("favourites") or [])
        uid = state.get("uid")
        worker_id = worker["uid"]

        if worker_id in favs:
            favs.remove(worker_id)
            if uid:
                db.collection("users").document(uid).set(
                    {"favourites": firestore.ArrayRemove([worker_id])},
                    merge=True,
                )
            ui.notify("Removed from favourites")
        else:
            favs.add(worker_id)
            if uid:
                db.collection("users").document(uid).set(
                    {"favourites": firestore.ArrayUnion([worker_id])},
                    merge=True,
                )
            ui.notify("Added to favourites", type="positive")

        state["favourites"] = list(favs)
        _sync_fav_button(worker_id)
        refresh_grid(force_fetch=False)

    def _sync_fav_button(worker_id: str):
        favs = set(state.get("favourites") or [])
        if worker_id in favs:
            d_fav_btn.set_text("Remove from Favourite")
            d_fav_btn.props("icon=star")
        else:
            d_fav_btn.set_text("Add to Favourite")
            d_fav_btn.props("icon=star_border")

    d_book_btn.on_click(handle_book)
    d_fav_btn.on_click(handle_fav)

    def open_worker_card(worker: dict):
        active_worker["data"] = worker
        d_avatar.set_text(_initials(worker["name"]))
        d_service.text = worker["service"]
        d_name.text = worker["name"]
        d_city.text = worker["city"]
        d_price.text = f"Rs {int(worker['price']):,}"
        d_stars.text = stars_text(worker["rating"])
        _sync_fav_button(worker["uid"])
        detail_dialog.open()

    refresh_grid(force_fetch=True)
    return lambda: refresh_grid(force_fetch=True)
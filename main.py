import os
from nicegui import app, ui
from firebase_config import APP_STORAGE_SECRET
from header import render_header
from home import render_home
from auth import render_auth_dialog
from profile import render_profile_dialog


@ui.page("/")
def index_page():
    ui.dark_mode().enable()

    # Session defaults
    app.storage.user.setdefault("uid", None)
    app.storage.user.setdefault("name", "")
    app.storage.user.setdefault("role", "customer")
    app.storage.user.setdefault("search", "")
    app.storage.user.setdefault("category", "All")
    app.storage.user.setdefault("location", "All")
    app.storage.user.setdefault("sort", "default")
    app.storage.user.setdefault("only_favs", False)
    app.storage.user.setdefault("favourites", [])

    refresh_grid_holder = {"fn": None}

    def trigger_refresh():
        if refresh_grid_holder["fn"]:
            refresh_grid_holder["fn"]()

    auth_dialog = render_auth_dialog(on_success=lambda: ui.navigate.to("/"))
    profile_dialog = render_profile_dialog(on_update=trigger_refresh)

    render_header(
        on_filter_change=trigger_refresh,
        on_open_auth=auth_dialog.open,
        on_open_profile=profile_dialog.open,
    )

    refresh_grid_holder["fn"] = render_home()


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title="HomeCare — Services Marketplace",
        storage_secret=APP_STORAGE_SECRET,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8080")),
        reload=False,
    )
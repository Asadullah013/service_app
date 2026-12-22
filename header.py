from nicegui import app, ui
from location_picker import render_location_autocomplete

CATEGORIES = ["All", "Electrician", "Plumber", "Maid", "AC Technician", "Carpenter"]
SORT_OPTIONS = {
    "default": "Sort: Default",
    "rate_low": "Rate: Low to High",
    "rate_high": "Rate: High to Low",
    "rating_high": "Rating: High to Low",
}


def render_header(on_filter_change, on_open_auth, on_open_profile):
    ui.add_head_html("""
    <style>
      @media (min-width: 768px) {
        .hc-mobile-only { display: none !important; }
      }
      @media (max-width: 767px) {
        .hc-desktop-only { display: none !important; }
      }
      .hc-glass-header {
        background: linear-gradient(180deg, rgba(11, 16, 28, 0.96) 0%, rgba(15, 23, 42, 0.92) 100%);
        backdrop-filter: blur(14px);
        -webkit-backdrop-filter: blur(14px);
        border-bottom: 1px solid rgba(56, 189, 248, 0.16);
        box-shadow: 0 10px 30px -10px rgba(0, 0, 0, 0.65);
      }
      .hc-control-surface .q-field__control {
        background: rgba(17, 25, 40, 0.85) !important;
        border-radius: 12px !important;
        transition: all 0.2s ease;
      }
      .hc-control-surface .q-field--outlined .q-field__control:before {
        border-color: rgba(148, 163, 184, 0.22) !important;
      }
      .hc-control-surface .q-field--outlined:hover .q-field__control:before {
        border-color: rgba(56, 189, 248, 0.55) !important;
      }
    </style>
    """)

    current_loc = app.storage.user.get("location") or ""
    if current_loc == "All":
        current_loc = ""
        app.storage.user["location"] = ""

    current_cat = app.storage.user.get("category") or "All"
    if current_cat not in CATEGORIES:
        current_cat = "All"
        app.storage.user["category"] = "All"

    current_sort = app.storage.user.get("sort") or "default"
    if current_sort not in SORT_OPTIONS:
        current_sort = "default"
        app.storage.user["sort"] = "default"

    menu_state = {"open": False}

    # Compact floating menu popover for mobile (< 768px) — height fits content naturally
    mobile_menu_card = (
        ui.card()
        .classes(
            "hc-mobile-only fixed top-[62px] right-3 w-72 max-w-[88vw] "
            "bg-[#0d1424]/98 backdrop-blur-xl text-white border border-slate-700/80 "
            "rounded-2xl shadow-2xl p-3 z-[1000] gap-2 hc-control-surface"
        )
    )
    mobile_menu_card.set_visibility(False)

    def _toggle_mobile_menu():
        menu_state["open"] = not menu_state["open"]
        mobile_menu_card.set_visibility(menu_state["open"])

    def _close_mobile_menu():
        menu_state["open"] = False
        mobile_menu_card.set_visibility(False)

    with mobile_menu_card:
        with ui.row().classes("w-full items-center justify-between pb-1.5 border-b border-slate-800/80"):
            with ui.row().classes("items-center gap-1.5"):
                ui.icon("tune", size="15px").classes("text-sky-400")
                ui.label("Menu").classes("text-xs font-bold uppercase tracking-wider text-slate-300")
            ui.button(icon="close", on_click=_close_mobile_menu).props(
                "flat round dense size=sm color=grey-4"
            )

        # 1. Profile / Login
        if app.storage.user.get("uid"):
            user_label = app.storage.user.get("name") or "PROFILE"
            ui.button(
                user_label,
                icon="person",
                on_click=lambda: (_close_mobile_menu(), on_open_profile()),
            ).props("unelevated dense").classes(
                "w-full rounded-xl py-1.5 text-xs font-semibold justify-start "
                "bg-gradient-to-r from-sky-500 to-indigo-600 text-white"
            )
        else:
            ui.button(
                "LOGIN / SIGN UP",
                icon="login",
                on_click=lambda: (_close_mobile_menu(), on_open_auth()),
            ).props("unelevated dense").classes(
                "w-full rounded-xl py-1.5 text-xs font-semibold justify-start "
                "bg-gradient-to-r from-sky-500 to-indigo-600 text-white"
            )

        # 2. Category
        ui.select(
            options=CATEGORIES,
            value=current_cat,
            label="Category",
            on_change=lambda e: (
                app.storage.user.update({"category": e.value or "All"}),
                on_filter_change(),
            ),
        ).props("dark outlined dense").classes("w-full")

        # 3. Sort
        ui.select(
            options=SORT_OPTIONS,
            value=current_sort,
            label="Sort",
            on_change=lambda e: (
                app.storage.user.update({"sort": e.value or "default"}),
                on_filter_change(),
            ),
        ).props("dark outlined dense").classes("w-full")

        # 4. City / Area Autocomplete
        render_location_autocomplete(
            label="City / Area",
            value=current_loc,
            on_select=lambda loc: (
                app.storage.user.update({"location": loc}),
                on_filter_change(),
            ),
            placeholder="Search city or area...",
            width_class="w-full",
        )

        # 5. Favourites below City / Area
        m_fav_btn = ui.button(
            "★ FAVOURITES",
            on_click=lambda: (
                app.storage.user.update(
                    {"only_favs": not bool(app.storage.user.get("only_favs", False))}
                ),
                _sync_fav_styles(),
                on_filter_change(),
            ),
        ).props("outlined dense").classes("w-full rounded-xl py-1.5 text-xs font-semibold")

        ui.button(
            "Reset Filters",
            icon="restart_alt",
            on_click=lambda: (
                app.storage.user.update(
                    {
                        "search": "",
                        "category": "All",
                        "location": "",
                        "sort": "default",
                        "only_favs": False,
                    }
                ),
                _sync_fav_styles(),
                on_filter_change(),
                _close_mobile_menu(),
            ),
        ).props("flat dense color=grey-4").classes("w-full rounded-lg text-[11px] py-1")

    # Main Modern Header
    with ui.header().classes("hc-glass-header text-white px-3 sm:px-6 py-2.5 md:py-3.5 overflow-visible"):
        with ui.column().classes("w-full max-w-7xl mx-auto gap-3 overflow-visible hc-control-surface"):
            with ui.row().classes("w-full items-center justify-between gap-2.5 md:gap-4 flex-nowrap"):
                with ui.row().classes("items-center gap-2.5 cursor-pointer shrink-0 group").on(
                    "click",
                    lambda: (
                        app.storage.user.update(
                            {
                                "search": "",
                                "category": "All",
                                "location": "",
                                "sort": "default",
                                "only_favs": False,
                            }
                        ),
                        _sync_fav_styles(),
                        on_filter_change(),
                    ),
                ):
                    with ui.element("div").classes(
                        "w-9 h-9 md:w-10 md:h-10 rounded-xl bg-gradient-to-br from-sky-400 via-blue-500 to-indigo-600 "
                        "flex items-center justify-center shadow-lg shadow-sky-500/25"
                    ):
                        ui.icon("home_repair_service", size="20px").classes("text-white")

                    with ui.column().classes("gap-0 leading-none"):
                        ui.label("HomeCare").classes(
                            "text-base sm:text-lg md:text-xl font-extrabold tracking-tight text-white"
                        )
                        ui.label("Trusted Local Services").classes(
                            "hc-desktop-only text-[11px] font-medium text-sky-300/80 mt-0.5"
                        )

                with ui.row().classes("items-center justify-end gap-2 md:gap-3 flex-1 min-w-0"):
                    ui.input(
                        placeholder="Search service, worker, area...",
                        value=app.storage.user.get("search", ""),
                        on_change=lambda e: (
                            app.storage.user.update({"search": (e.value or "").strip()}),
                            on_filter_change(),
                        ),
                    ).props("dark outlined dense clearable").classes(
                        "flex-1 md:flex-initial md:w-80 lg:w-96 min-w-0"
                    )

                    # Desktop Account Button
                    with ui.row().classes("hc-desktop-only items-center shrink-0"):
                        if app.storage.user.get("uid"):
                            user_label = app.storage.user.get("name") or "PROFILE"
                            ui.button(user_label, icon="person", on_click=on_open_profile).props(
                                "unelevated"
                            ).classes(
                                "rounded-xl px-4 py-2 font-semibold "
                                "bg-gradient-to-r from-sky-500 to-indigo-600 text-white "
                                "hover:opacity-95 shadow-md shadow-sky-500/20"
                            )
                        else:
                            ui.button("LOGIN", icon="login", on_click=on_open_auth).props(
                                "unelevated"
                            ).classes(
                                "rounded-xl px-4 py-2 font-semibold "
                                "bg-gradient-to-r from-sky-500 to-indigo-600 text-white "
                                "hover:opacity-95 shadow-md shadow-sky-500/20"
                            )

                    # Mobile Menu Button (Right Corner)
                    ui.button(icon="menu", on_click=_toggle_mobile_menu).props(
                        "unelevated round dense"
                    ).classes(
                        "hc-mobile-only shrink-0 w-9 h-9 rounded-xl "
                        "bg-slate-800/90 border border-slate-700/80 text-sky-400"
                    )

            # Desktop Filter Row (Full Desktop View Preserved)
            with ui.row().classes(
                "hc-desktop-only w-full items-center gap-3 flex-wrap overflow-visible "
                "pt-2 border-t border-slate-800/70"
            ):
                d_fav_btn = ui.button(
                    "★ FAVOURITES",
                    on_click=lambda: (
                        app.storage.user.update(
                            {"only_favs": not bool(app.storage.user.get("only_favs", False))}
                        ),
                        _sync_fav_styles(),
                        on_filter_change(),
                    ),
                ).props("outlined dense").classes("rounded-xl px-3.5 py-1.5 font-semibold shrink-0")

                ui.select(
                    options=CATEGORIES,
                    value=current_cat,
                    label="Category",
                    on_change=lambda e: (
                        app.storage.user.update({"category": e.value or "All"}),
                        on_filter_change(),
                    ),
                ).props("dark outlined dense").classes("w-44")

                ui.select(
                    options=SORT_OPTIONS,
                    value=current_sort,
                    label="Sort",
                    on_change=lambda e: (
                        app.storage.user.update({"sort": e.value or "default"}),
                        on_filter_change(),
                    ),
                ).props("dark outlined dense").classes("w-48")

                render_location_autocomplete(
                    label="City / Area",
                    value=current_loc,
                    on_select=lambda loc: (
                        app.storage.user.update({"location": loc}),
                        on_filter_change(),
                    ),
                    placeholder="Type city or area...",
                    width_class="w-72",
                )

    def _sync_fav_styles():
        active = bool(app.storage.user.get("only_favs", False))
        for btn in (m_fav_btn, d_fav_btn):
            if active:
                btn.props(remove="outlined", add="unelevated color=amber")
            else:
                btn.props(remove="unelevated color=amber", add="outlined")

    _sync_fav_styles()
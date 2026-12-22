import asyncio
import httpx
from nicegui import ui

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {
    "User-Agent": "HomeCareServiceMarketplace/1.0 (contact@homecare.local)",
    "Accept-Language": "en",
}


def _format_place_label(item: dict) -> str:
    addr = item.get("address", {})

    area = (
        addr.get("neighbourhood")
        or addr.get("suburb")
        or addr.get("quarter")
        or addr.get("residential")
        or addr.get("city_district")
        or addr.get("town")
        or addr.get("village")
        or ""
    ).strip()

    raw_name = (item.get("name") or "").strip()
    city = (
        addr.get("city")
        or addr.get("municipality")
        or addr.get("county")
        or ""
    ).strip()
    state = (addr.get("state") or addr.get("country") or "").strip()

    if not area and raw_name and raw_name.lower() not in {city.lower(), state.lower()}:
        area = raw_name

    if area and city and area.lower() != city.lower():
        return f"{area}, {city}"
    if area and state and area.lower() != state.lower():
        return f"{area}, {state}"
    if city and state and city.lower() != state.lower():
        return f"{city}, {state}"
    if area or city:
        return area or city

    parts = [p.strip() for p in item.get("display_name", "").split(",") if p.strip()]
    return ", ".join(parts[:2]) if parts else ""


async def fetch_city_suggestions(
    query: str,
    country_codes: str = "pk",
    limit: int = 10,
) -> list[str]:
    q = (query or "").strip()
    if len(q) < 2:
        return []

    params = {
        "q": q,
        "format": "json",
        "addressdetails": 1,
        "limit": limit,
        "countrycodes": country_codes,
        "accept-language": "en",
    }

    try:
        async with httpx.AsyncClient(timeout=6.0, headers=HEADERS) as client:
            resp = await client.get(NOMINATIM_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return []

    suggestions: list[str] = []
    seen: set[str] = set()

    for item in data:
        label = _format_place_label(item)
        key = label.lower()
        if label and key not in seen:
            seen.add(key)
            suggestions.append(label)

    return suggestions


def render_location_autocomplete(
    label: str = "City / Area",
    value: str = "",
    on_select=None,
    placeholder: str = "Search city or area (e.g. Malir, Gulshan)...",
    width_class: str = "w-full sm:w-64",
    require_from_suggestions: bool = True,
):
    """
    Responsive OLX-style location input with floating English OpenStreetMap suggestions.
    """
    state = {
        "selected": (value or "").strip(),
        "debounce_task": None,
        "request_id": 0,
    }

    with ui.column().classes(f"relative {width_class} gap-0 overflow-visible"):
        text_input = ui.input(
            label=label,
            value=state["selected"],
            placeholder=placeholder,
        ).props("dark outlined dense clearable").classes(
            "w-full bg-[#121926]/90 text-white rounded-lg transition-colors"
        )

        suggestions_box = ui.column().classes(
            "absolute top-full left-0 right-0 mt-1.5 bg-[#0f1623] border border-slate-700/90 "
            "rounded-xl shadow-2xl p-1.5 gap-1 max-h-60 overflow-y-auto z-[999]"
        )
        suggestions_box.set_visibility(False)

        async def _notify_selection(chosen_value: str):
            state["selected"] = chosen_value
            if on_select:
                res = on_select(chosen_value)
                if asyncio.iscoroutine(res):
                    await res

        async def _pick_suggestion(chosen: str):
            text_input.value = chosen
            text_input.update()
            suggestions_box.clear()
            suggestions_box.set_visibility(False)
            await _notify_selection(chosen)

        async def _render_suggestions(items: list[str], status_msg: str = ""):
            suggestions_box.clear()
            if status_msg:
                with suggestions_box:
                    ui.label(status_msg).classes("text-xs text-slate-400 px-3 py-2")
                suggestions_box.set_visibility(True)
                return

            if not items:
                suggestions_box.set_visibility(False)
                return

            with suggestions_box:
                for place_label in items:
                    row = (
                        ui.row()
                        .classes(
                            "w-full items-center justify-between px-3 py-2 rounded-lg "
                            "cursor-pointer hover:bg-sky-500/15 border border-transparent "
                            "hover:border-sky-500/30 transition-all text-sm text-slate-100"
                        )
                    )
                    with row:
                        with ui.row().classes("items-center gap-2 min-w-0 flex-1"):
                            ui.icon("location_on", size="16px").classes("text-sky-400 shrink-0")
                            ui.label(place_label).classes("text-sm text-slate-100 truncate")
                        ui.label("Select").classes(
                            "text-[11px] font-medium text-sky-400 bg-sky-500/10 px-2 py-0.5 rounded shrink-0"
                        )
                    row.on(
                        "click",
                        lambda _, c=place_label: asyncio.create_task(_pick_suggestion(c)),
                    )

            suggestions_box.set_visibility(True)

        async def _run_search(query_text: str, req_id: int):
            await asyncio.sleep(0.35)
            if req_id != state["request_id"]:
                return

            if len(query_text) < 2:
                await _render_suggestions([])
                return

            await _render_suggestions([], status_msg="Searching areas...")
            results = await fetch_city_suggestions(query_text)
            if req_id != state["request_id"]:
                return

            if results:
                await _render_suggestions(results)
            else:
                await _render_suggestions(
                    [],
                    status_msg="No area found. Try another spelling (e.g. Malir, Lyari).",
                )

        def _on_text_change(e):
            typed = (e.value or "").strip()

            if not typed:
                state["request_id"] += 1
                suggestions_box.clear()
                suggestions_box.set_visibility(False)
                if state["selected"]:
                    asyncio.create_task(_notify_selection(""))
                return

            if require_from_suggestions and typed != state["selected"]:
                state["selected"] = ""

            state["request_id"] += 1
            req_id = state["request_id"]

            if state["debounce_task"] and not state["debounce_task"].done():
                state["debounce_task"].cancel()
            state["debounce_task"] = asyncio.create_task(_run_search(typed, req_id))

        text_input.on_value_change(_on_text_change)

    return text_input
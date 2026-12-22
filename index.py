from nicegui import app, ui
from firebase_config import APP_STORAGE_SECRET
import main  # noqa: F401 — registers @ui.page("/")

ui.run_with(
    app,
    title="HomeCare — Services Marketplace",
    storage_secret=APP_STORAGE_SECRET,
)
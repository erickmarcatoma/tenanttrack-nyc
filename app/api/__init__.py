from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.i18n.dates import format_date

templates = Jinja2Templates(directory=Path(__file__).parent.parent / "templates")
templates.env.filters["fdate"] = format_date

# The app's building icon (24x24 path, same as the logo), for inline SVGs in templates.
templates.env.globals["building_glyph"] = (
    "M3.5 21V10.5h1.5V9h2.5v1.5h1.5V21zM4.4 12.0h1.1v1.2h-1.1zM6.6 12.0h1.1v1.2h-1.1zM4.4 14."
    "1h1.1v1.2h-1.1zM6.6 14.1h1.1v1.2h-1.1zM4.4 16.2h1.1v1.2h-1.1zM6.6 16.2h1.1v1.2h-1.1zM4.4"
    " 18.3h1.1v1.2h-1.1zM6.6 18.3h1.1v1.2h-1.1zM9.5 21V5l3-1V2.2h.8V4l1.7.6V21zM10.6 6.6h1.1v"
    "1.2h-1.1zM12.9 6.6h1.1v1.2h-1.1zM10.6 8.6h1.1v1.2h-1.1zM12.9 8.6h1.1v1.2h-1.1zM10.6 10.6"
    "h1.1v1.2h-1.1zM12.9 10.6h1.1v1.2h-1.1zM10.6 12.6h1.1v1.2h-1.1zM12.9 12.6h1.1v1.2h-1.1zM1"
    "0.6 14.6h1.1v1.2h-1.1zM12.9 14.6h1.1v1.2h-1.1zM10.6 16.6h1.1v1.2h-1.1zM12.9 16.6h1.1v1.2"
    "h-1.1zM11.6 21v-2.6a.65.65 0 0 1 1.3 0V21zM16 21V9.6l4.5 1.4V21zM17.7 12.2h1.1v1.2h-1.1z"
    "M17.7 14.299999999999999h1.1v1.2h-1.1zM17.7 16.4h1.1v1.2h-1.1zM17.7 18.5h1.1v1.2h-1.1zM2"
    " 21h20v1.3H2z"
)

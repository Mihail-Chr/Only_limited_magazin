# web/routers/keeper/products_list.py
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from src.db import get_conn
from ._dicts import get_warehouses
from ._queries import get_product_rows, get_needs_review_count

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@router.get("/manage_products", response_class=HTMLResponse)
def manage_products(
    request: Request,
    search:    str = "",
    platform:  str = "",
    edition:   str = "",
    region:    str = "",
    publisher: str = "",
    review:    str = "",      # "1" — только требующие правки
    warehouse_id: int = 0,
    sort:      str = "name",
    direction: str = "asc",
    return_to: str = "/keeper/manage_products",
):
    needs_review_only = (review == "1")

    with get_conn() as conn:
        rows = get_product_rows(
            conn,
            search=search, platform=platform, edition=edition,
            region=region, publisher=publisher,warehouse_id=warehouse_id,
            needs_review_only=needs_review_only,
            sort=sort, direction=direction,
        )
        needs_review_count = get_needs_review_count(conn)

        platforms = [r[0] for r in conn.execute(
            "SELECT DISTINCT platformName || ' ' || platformVersion "
            "FROM platforms ORDER BY platformName"
        ).fetchall()]
        editions = [r[0] for r in conn.execute(
            "SELECT DISTINCT editionName FROM editionTypes ORDER BY editionName"
        ).fetchall()]
        regions = [r[0] for r in conn.execute(
            "SELECT DISTINCT regionName FROM regions ORDER BY regionName"
        ).fetchall()]
        publishers = [r[0] for r in conn.execute(
            "SELECT DISTINCT publisherName FROM publishers ORDER BY publisherName"
        ).fetchall()]
        warehouses = get_warehouses(conn)

        return templates.TemplateResponse(request, "manage_products.html", {
            "rows": rows,
            "needs_review_count": needs_review_count,
            "platforms": platforms,
            "editions": editions,
            "regions": regions,
            "publishers": publishers,
            "warehouses": warehouses,
            "search": search,
            "sel_platform": platform,
            "sel_edition": edition,
            "sel_region": region,
            "sel_publisher": publisher,
            "sel_review": review,
            "sort": sort,
            "direction": direction,
            "sel_warehouse_id": warehouse_id,
            "return_to": return_to,
        })
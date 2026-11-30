from pathlib import Path
from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from src.db import get_conn
from ._dicts import get_warehouses
from ._queries import get_product_rows, get_offers

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")

@router.get("/inventory", response_class=HTMLResponse)
def keeper_inventory(
    request: Request,
    search:    str = "",
    platform:  str = "",
    sort:      str = "name",
    direction: str = "asc",
    warehouse_id: int = 0,
    return_to: str = "/keeper/inventory",
):
    with get_conn() as conn:
        rows = get_product_rows(
            conn,
            search=search, platform=platform,
            warehouse_id=warehouse_id,
            sort=sort, direction=direction,
        )
        platforms = [r[0] for r in conn.execute(
            "SELECT DISTINCT platformName || ' ' || platformVersion "
            "FROM platforms ORDER BY platformName"
        ).fetchall()]
        warehouses = get_warehouses(conn)

        return templates.TemplateResponse(request, "keeper_inventory.html", {
            "rows": rows,
            "platforms": platforms,
            "warehouses": warehouses,
            "search": search,
            "sel_platform": platform,
            "sort": sort,
            "direction": direction,
            "sel_warehouse_id": warehouse_id,
            "return_to": return_to,
        })

@router.get("/api/offers/{product_id}")
def get_product_offers(product_id: int):
    with get_conn() as conn:
        offers = get_offers(conn, product_id)
        return {"offers": [dict(o) for o in offers]}

@router.get("/api/get_stock")
def get_stock(product_id: int, warehouse_id: int):
    with get_conn() as conn:
        if warehouse_id == 0:
            row = conn.execute("SELECT SUM(quantity) AS qty FROM stocks WHERE productId = ?", (product_id,)).fetchone()
        else:
            row = conn.execute("SELECT quantity AS qty FROM stocks WHERE productId = ? AND warehouseId = ?", (product_id, warehouse_id)).fetchone()
        qty = row["qty"] if row and row["qty"] is not None else 0
        return {"quantity": qty}
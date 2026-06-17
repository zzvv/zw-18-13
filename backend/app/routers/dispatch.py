from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from typing import List, Optional
from datetime import datetime, date
from app.core.database import get_db
from app.models.models import DispatchOrder, Vehicle, Driver
from app.schemas.schemas import DispatchOrderOut, DispatchOrderCreate, DispatchAssign, DispatchStart, DispatchComplete, DispatchOrderPage
from app.routers.auth import get_current_user, require_role
import math

router = APIRouter()

ALLOWED_SORT_FIELDS = {
    "created_at": DispatchOrder.created_at,
    "order_no": DispatchOrder.order_no,
    "destination": DispatchOrder.destination,
    "applicant_name": DispatchOrder.applicant_name,
    "status": DispatchOrder.status,
    "planned_start": DispatchOrder.planned_start,
}

def gen_order_no(db: Session) -> str:
    now = datetime.now()
    count = db.query(DispatchOrder).filter(DispatchOrder.created_at >= now.replace(hour=0, minute=0, second=0)).count()
    return f"CC{now.strftime('%Y%m%d')}{str(count + 1).zfill(4)}"

@router.get("", response_model=DispatchOrderPage)
def list_dispatch(
    destination: Optional[str] = None,
    applicant_name: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=200),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    q = db.query(DispatchOrder)
    if destination:
        q = q.filter(DispatchOrder.destination.like(f"%{destination}%"))
    if applicant_name:
        q = q.filter(DispatchOrder.applicant_name.like(f"%{applicant_name}%"))
    if start_date:
        q = q.filter(DispatchOrder.created_at >= datetime.combine(start_date, datetime.min.time()))
    if end_date:
        q = q.filter(DispatchOrder.created_at <= datetime.combine(end_date, datetime.max.time()))
    if status:
        q = q.filter(DispatchOrder.status == status)

    total = q.count()

    sort_column = ALLOWED_SORT_FIELDS.get(sort_by, DispatchOrder.created_at)
    if sort_order == "desc":
        q = q.order_by(sort_column.desc())
    else:
        q = q.order_by(sort_column.asc())

    offset = (page - 1) * page_size
    items = q.offset(offset).limit(page_size).all()

    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return DispatchOrderPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )

@router.post("", response_model=DispatchOrderOut)
def create_dispatch(data: DispatchOrderCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    order = DispatchOrder(order_no=gen_order_no(db), **data.dict())
    db.add(order); db.commit(); db.refresh(order); return order

@router.post("/{oid}/assign")
def assign_dispatch(oid: int, data: DispatchAssign, db: Session = Depends(get_db), _: DispatchOrder = require_role("admin", "dispatcher")):
    order = db.query(DispatchOrder).filter(DispatchOrder.id == oid).first()
    if not order: raise HTTPException(status_code=404, detail="调度单不存在")
    if order.status != "pending": raise HTTPException(status_code=400, detail="只能对待派车单进行派车")
    vehicle = db.query(Vehicle).filter(Vehicle.id == data.vehicle_id).first()
    if not vehicle or vehicle.status != "available": raise HTTPException(status_code=400, detail="车辆不可用")
    order.vehicle_id = data.vehicle_id
    order.driver_id = data.driver_id
    order.status = "assigned"
    vehicle.status = "on_duty"
    db.commit(); return {"message": "派车成功"}

@router.post("/{oid}/start")
def start_dispatch(oid: int, data: DispatchStart, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    order = db.query(DispatchOrder).filter(DispatchOrder.id == oid).first()
    if not order: raise HTTPException(status_code=404, detail="调度单不存在")
    if order.status != "assigned": raise HTTPException(status_code=400, detail="未派车")
    order.status = "in_progress"
    order.actual_start = datetime.now()
    order.start_mileage = data.start_mileage
    db.commit(); return {"message": "出车成功"}

@router.post("/{oid}/complete")
def complete_dispatch(oid: int, data: DispatchComplete, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    order = db.query(DispatchOrder).filter(DispatchOrder.id == oid).first()
    if not order: raise HTTPException(status_code=404, detail="调度单不存在")
    if order.status != "in_progress": raise HTTPException(status_code=400, detail="未出车")
    order.status = "completed"
    order.actual_end = datetime.now()
    order.end_mileage = data.end_mileage
    order.fuel_cost = data.fuel_cost
    order.toll_cost = data.toll_cost
    order.parking_cost = data.parking_cost
    if order.vehicle_id:
        vehicle = db.query(Vehicle).filter(Vehicle.id == order.vehicle_id).first()
        if vehicle:
            vehicle.status = "available"
            vehicle.current_mileage = data.end_mileage
    db.commit(); return {"message": "还车成功"}

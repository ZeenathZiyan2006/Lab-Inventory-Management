"""
AI API Endpoints for SMVITM Inventory Management System
Serves Fault Classification, Smart Assistant, Demand Forecasting, Reorder Recommendations, and Model Health.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any

from app.core.database import get_db
from app.core.permissions import get_current_user, verify_lab_access
from app.models.models import User, Laboratory, UserRole
from app.schemas.ai import (
    FaultClassifyRequest, FaultClassifyResponse,
    AssistantQueryRequest, AssistantQueryResponse,
    DemandForecastItem, ReorderRecommendationItem,
    AIModelStatusResponse
)
from app.schemas.schemas import (
    ItemClassifyRequest,
    RepairVsReplaceAIRequest,
    OnlinePriceCompareRequest,
)
from app.ai.fault_classifier import classify_fault_text
from app.ai.inventory_assistant import process_assistant_query
from app.ai.demand_forecasting import compute_inventory_demand_forecast
from app.ai.reorder_recommendations import generate_reorder_recommendations
from app.ai.model_registry import registry
from app.ai.smart_analytics import (
    classify_inventory_item,
    generate_plain_english_inventory_report,
    fetch_price_from_listing_url,
    analyze_equipment_failures,
    analyze_repair_vs_replace,
    analyze_warranty_and_lifespan_health,
    compare_online_prices,
)

router = APIRouter(prefix="/ai", tags=["AI Modules"])

@router.post("/classify", response_model=FaultClassifyResponse)
def classify_fault_endpoint(
    payload: FaultClassifyRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Classifies equipment fault text using Scikit-Learn TF-IDF + Logistic Regression pipeline.
    Returns predicted category, model confidence, suggested priority, and technician.
    Returns 'Needs Manual Review' if input is ambiguous, empty, or out-of-distribution.
    """
    return classify_fault_text(payload.description)

@router.post("/assistant", response_model=AssistantQueryResponse)
def assistant_query_endpoint(
    payload: AssistantQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Answers natural language inquiries strictly grounded in authentic database records.
    Enforces server-side RBAC, laboratory scoping, and anti-prompt-injection safeguards.
    """
    return process_assistant_query(payload.query, current_user, db)

@router.get("/forecast", response_model=List[DemandForecastItem])
def demand_forecast_endpoint(
    lab_id: int = Query(..., description="Target laboratory ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Generates chronological consumable and bulk stock demand forecasts.
    Distinguishes genuine consumption from transfers and transparently reports data sufficiency.
    """
    if not verify_lab_access(current_user, lab_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view demand forecasts for this laboratory."
        )
    return compute_inventory_demand_forecast(db, lab_id)

@router.get("/recommendations", response_model=List[ReorderRecommendationItem])
def reorder_recommendations_endpoint(
    lab_id: Optional[int] = Query(None, description="Optional laboratory ID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Generates explainable replenishment recommendations with active Purchase Order deduplication.
    Never automatically submits or places orders; human review is mandatory.
    """
    if lab_id is not None:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized for this laboratory."
            )
        return generate_reorder_recommendations(db, lab_id=lab_id)
    
    # If lab_id not specified, restrict to user's authorized labs if instructor
    if current_user.role == UserRole.LAB_INSTRUCTOR:
        recs = []
        for lab in current_user.assigned_labs:
            recs.extend(generate_reorder_recommendations(db, lab_id=lab.id))
        return recs

    return generate_reorder_recommendations(db)

@router.get("/status", response_model=AIModelStatusResponse)
@router.get("/model-readiness", response_model=AIModelStatusResponse)
def model_status_endpoint(
    current_user: User = Depends(get_current_user)
):
    """
    Returns live health, versioning, evaluation metrics, and data sufficiency status for all AI modules.
    """
    return registry.get_status()


@router.post("/classify-item")
def classify_inventory_item_endpoint(
    payload: ItemClassifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Point 1 & 2: Suggests standard category, tracking type (Individual/Bulk/Equipment/Consumable), and Lab/Classroom classification."""
    loc_name = payload.location_name
    if not loc_name and payload.lab_id:
        lab = db.query(Laboratory).filter(Laboratory.id == payload.lab_id).first()
        if lab:
            loc_name = f"{lab.name} {lab.code} {getattr(lab, 'room_type', '')}"
    return classify_inventory_item(payload.item_name, payload.description, loc_name, payload.quantity)


@router.get("/inventory-report")
def get_ai_inventory_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Point 7: Plain-English inventory summary across Labs, Classrooms, Departments & Categories."""
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    return generate_plain_english_inventory_report(db, current_user)


@router.get("/failure-analysis")
def get_ai_failure_analysis(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Point 8: Identifies repeated equipment failures, repair spend, warranty status & lifespan risk."""
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    return analyze_equipment_failures(db, current_user)


@router.post("/repair-vs-replace")
def post_ai_repair_vs_replace(
    payload: RepairVsReplaceAIRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Point 9: AI-explained Repair vs. Replace analysis using actual cost, age, lifespan & prior repairs."""
    return analyze_repair_vs_replace(db, payload.model_dump())


@router.get("/asset-health-analysis")
def get_warranty_lifespan_health(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Point 5: Identifies approaching warranty expiries & end-of-lifespan assets across all categories."""
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    return analyze_warranty_and_lifespan_health(db, current_user, trigger_reminders=False)


@router.post("/send-health-reminders")
def trigger_warranty_lifespan_reminders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Point 5 & 13: Dispatches automated email & popup alerts for expiring warranties and aging equipment."""
    if current_user.role not in [UserRole.ADMIN, UserRole.SERVER, UserRole.HOD]:
        raise HTTPException(status_code=403, detail="Only Server, HOD, or Admin can dispatch system-wide warranty/lifespan reminders.")
    return analyze_warranty_and_lifespan_health(db, current_user, trigger_reminders=True)


@router.post("/online-price-compare")
def post_online_price_compare(
    payload: OnlinePriceCompareRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Point 10: Performs verifiable online price search (Amazon India / Flipkart) in INR and compares against repair cost."""
    if current_user.role not in [UserRole.SERVER, UserRole.ADMIN, UserRole.HOD, UserRole.PRINCIPAL]:
        raise HTTPException(status_code=403, detail="Authorized roles only: Server, HOD, Principal, or Admin.")
    return compare_online_prices(
        db=db,
        query_text=payload.query,
        user=current_user,
        repair_cost_estimate=payload.repair_cost_estimate,
        asset_id=payload.asset_id,
    )


class FetchListingPriceRequest(BaseModel):
    product_url: str


@router.post("/fetch-listing-price")
def post_fetch_listing_price(
    payload: FetchListingPriceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Fetches the live verified INR price directly from a single Amazon India or Flipkart listing URL."""
    if current_user.role not in [UserRole.SERVER, UserRole.ADMIN, UserRole.HOD, UserRole.PRINCIPAL]:
        raise HTTPException(status_code=403, detail="Authorized roles only: Server, HOD, Principal, or Admin.")
    return fetch_price_from_listing_url(db=db, product_url=payload.product_url, user=current_user)

from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List, Any
from datetime import datetime
from app.models.models import (
    UserRole, AssetStatus, FaultPriority, FaultStatus, TransferStatus,
    PurchaseStatus, PurchaseRequestType, ExchangeType, ExchangeStatus, EWasteCategory
)

# --- Authentication & Users ---
class Token(BaseModel):
    access_token: str
    token_type: str
    id: Optional[int] = None
    role: UserRole
    email: str
    full_name: str
    department_id: Optional[int] = None
    assigned_labs: List[int] = []

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserRegister(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    confirm_password: str
    role: Optional[UserRole] = None

    @field_validator('full_name')
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError('Full name cannot be empty')
        if len(trimmed) < 2:
            raise ValueError('Full name must be at least 2 characters long')
        return trimmed

    @field_validator('password')
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError('Password must be at least 6 characters long')
        return v

class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role: UserRole
    department_id: Optional[int] = None
    phone_number: Optional[str] = None
    assigned_lab_ids: Optional[List[int]] = []

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    phone_number: Optional[str] = None
    is_active: Optional[bool] = None
    assigned_lab_ids: Optional[List[int]] = None

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    department_id: Optional[int] = None
    phone_number: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    assigned_labs: List[int] = []

    class Config:
        from_attributes = True

# --- Laboratories & Departments ---
class DepartmentResponse(BaseModel):
    id: int
    name: str
    code: str

    class Config:
        from_attributes = True

class LaboratoryCreate(BaseModel):
    name: str
    code: str
    department_id: int = 1
    room_number: str
    room_type: Optional[str] = "Lab"
    description: Optional[str] = None
    assigned_instructor_ids: Optional[List[int]] = []

class LaboratoryUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    room_number: Optional[str] = None
    room_type: Optional[str] = None
    description: Optional[str] = None
    assigned_instructor_ids: Optional[List[int]] = None

class LaboratoryResponse(BaseModel):
    id: int
    name: str
    code: str
    department_id: int
    department_name: Optional[str] = None
    room_number: str
    room_type: Optional[str] = "Lab"
    description: Optional[str] = None
    qr_code: Optional[str] = None
    is_active: bool
    created_at: datetime
    assigned_instructor_names: Optional[List[str]] = []
    assigned_instructor_ids: Optional[List[int]] = []
    active_equipment_count: Optional[int] = 0
    open_fault_count: Optional[int] = 0
    bulk_items_count: Optional[int] = 0

    class Config:
        from_attributes = True

# --- Inventory ---
class AssetCreate(BaseModel):
    asset_id: str
    name: str
    category: str
    serial_number: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    department_id: int = 1
    lab_id: int
    location_in_lab: Optional[str] = None
    purchase_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[datetime] = None
    status: Optional[AssetStatus] = AssetStatus.WORKING

    # Extended Master Record Fields
    brand: Optional[str] = None
    technical_specs: Optional[str] = None
    quantity: Optional[int] = 1
    condition: Optional[str] = None
    location_status: Optional[str] = None
    current_custodian: Optional[str] = None
    po_or_invoice_number: Optional[str] = None
    total_purchase_cost: Optional[float] = None
    purchase_ref_number: Optional[str] = None
    installation_date: Optional[datetime] = None
    supplier_name: Optional[str] = None
    supplier_address: Optional[str] = None
    supplier_contact_person: Optional[str] = None
    supplier_phone: Optional[str] = None
    supplier_email: Optional[str] = None
    supplier_website: Optional[str] = None
    manufacturer_contact: Optional[str] = None
    service_centre_details: Optional[str] = None
    service_provider_contact: Optional[str] = None
    warranty_available: Optional[bool] = None
    warranty_start_date: Optional[datetime] = None
    warranty_duration: Optional[str] = None
    warranty_terms: Optional[str] = None
    warranty_covered_parts: Optional[str] = None
    extended_warranty_info: Optional[str] = None
    guarantee_available: Optional[bool] = None
    guarantee_start_date: Optional[datetime] = None
    guarantee_end_date: Optional[datetime] = None
    guarantee_duration: Optional[str] = None
    tracking_type: Optional[str] = "Individual Asset"
    expected_lifespan_years: Optional[float] = None
    is_computer_set: Optional[bool] = False
    parent_asset_id: Optional[int] = None
    computer_set_code: Optional[str] = None
    component_role: Optional[str] = None

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v):
        if isinstance(v, str):
            for member in AssetStatus:
                if member.value.lower() == v.strip().lower():
                    return member
        return v

class AssetUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    serial_number: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    lab_id: Optional[int] = None
    location_in_lab: Optional[str] = None
    purchase_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[datetime] = None
    status: Optional[AssetStatus] = None
    reason: Optional[str] = None

    brand: Optional[str] = None
    technical_specs: Optional[str] = None
    quantity: Optional[int] = None
    condition: Optional[str] = None
    location_status: Optional[str] = None
    current_custodian: Optional[str] = None
    po_or_invoice_number: Optional[str] = None
    total_purchase_cost: Optional[float] = None
    purchase_ref_number: Optional[str] = None
    installation_date: Optional[datetime] = None
    supplier_name: Optional[str] = None
    supplier_address: Optional[str] = None
    supplier_contact_person: Optional[str] = None
    supplier_phone: Optional[str] = None
    supplier_email: Optional[str] = None
    supplier_website: Optional[str] = None
    manufacturer_contact: Optional[str] = None
    service_centre_details: Optional[str] = None
    service_provider_contact: Optional[str] = None
    warranty_available: Optional[bool] = None
    warranty_start_date: Optional[datetime] = None
    warranty_duration: Optional[str] = None
    warranty_terms: Optional[str] = None
    warranty_covered_parts: Optional[str] = None
    extended_warranty_info: Optional[str] = None
    guarantee_available: Optional[bool] = None
    guarantee_start_date: Optional[datetime] = None
    guarantee_end_date: Optional[datetime] = None
    guarantee_duration: Optional[str] = None
    tracking_type: Optional[str] = "Individual Asset"
    expected_lifespan_years: Optional[float] = None
    is_computer_set: Optional[bool] = False
    parent_asset_id: Optional[int] = None
    computer_set_code: Optional[str] = None
    component_role: Optional[str] = None

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v):
        if isinstance(v, str):
            for member in AssetStatus:
                if member.value.lower() == v.strip().lower():
                    return member
        return v

class AssetStatusUpdate(BaseModel):
    status: AssetStatus
    reason: str

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v):
        if isinstance(v, str):
            for member in AssetStatus:
                if member.value.lower() == v.strip().lower():
                    return member
        return v

class EquipmentDocumentResponse(BaseModel):
    id: int
    asset_id: int
    document_type: str
    title: str
    file_url: str
    notes: Optional[str] = None
    uploaded_by_id: Optional[int] = None
    uploaded_by_name: Optional[str] = None
    uploaded_at: datetime

    class Config:
        from_attributes = True

class AssetResponse(BaseModel):
    id: int
    asset_id: str
    name: str
    category: str
    serial_number: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    department_id: int
    lab_id: int
    lab_name: Optional[str] = None
    location_in_lab: Optional[str] = None
    purchase_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[datetime] = None
    status: AssetStatus
    qr_code: str
    is_active: bool
    telemetry: Optional[dict] = None
    created_at: datetime
    updated_at: datetime

    # Extended Master Record & Computed Coverage Fields
    brand: Optional[str] = None
    technical_specs: Optional[str] = None
    quantity: Optional[int] = 1
    condition: Optional[str] = None
    location_status: Optional[str] = None
    current_custodian: Optional[str] = None
    previous_location: Optional[str] = None
    last_movement_at: Optional[datetime] = None
    expected_return_date: Optional[datetime] = None

    po_or_invoice_number: Optional[str] = None
    total_purchase_cost: Optional[float] = None
    purchase_ref_number: Optional[str] = None
    installation_date: Optional[datetime] = None
    supplier_name: Optional[str] = None
    supplier_address: Optional[str] = None
    supplier_contact_person: Optional[str] = None
    supplier_phone: Optional[str] = None
    supplier_email: Optional[str] = None
    supplier_website: Optional[str] = None
    manufacturer_contact: Optional[str] = None
    service_centre_details: Optional[str] = None
    service_provider_contact: Optional[str] = None

    warranty_available: Optional[bool] = None
    warranty_start_date: Optional[datetime] = None
    warranty_duration: Optional[str] = None
    warranty_terms: Optional[str] = None
    warranty_covered_parts: Optional[str] = None
    extended_warranty_info: Optional[str] = None
    warranty_status: str = "Not Recorded"
    remaining_warranty_days: Optional[int] = None
    warranty_expiring_soon: bool = False

    guarantee_available: Optional[bool] = None
    guarantee_start_date: Optional[datetime] = None
    guarantee_end_date: Optional[datetime] = None
    guarantee_duration: Optional[str] = None
    guarantee_status: str = "Not Recorded"
    remaining_guarantee_days: Optional[int] = None
    guarantee_expiring_soon: bool = False
    defect_count: int = 0
    tracking_type: Optional[str] = "Individual Asset"
    expected_lifespan_years: Optional[float] = None
    age_years: Optional[float] = None
    remaining_lifespan_years: Optional[float] = None
    lifespan_status: Optional[str] = None
    is_computer_set: bool = False
    parent_asset_id: Optional[int] = None
    computer_set_code: Optional[str] = None
    component_role: Optional[str] = None
    room_type: Optional[str] = None

    class Config:
        from_attributes = True

class PaginatedAssetResponse(BaseModel):
    items: List[AssetResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

class InventorySummaryResponse(BaseModel):
    total_active_assets: int
    working_assets: int
    damaged_assets: int
    missing_assets: int
    under_repair_assets: int
    fault_reported_assets: int
    retired_assets: int
    low_stock_bulk_items: int

class InventoryHistoryResponse(BaseModel):
    id: int
    asset_id: Optional[int] = None
    bulk_id: Optional[int] = None
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    action: str
    previous_status: Optional[str] = None
    new_status: Optional[str] = None
    quantity_changed: Optional[int] = None
    reason: str
    timestamp: datetime

    class Config:
        from_attributes = True

class AssetDetailResponse(AssetResponse):
    laboratory_name: Optional[str] = None
    department_name: Optional[str] = None
    history: List[InventoryHistoryResponse] = []
    active_fault: Optional[Any] = None
    documents: List[EquipmentDocumentResponse] = []
    movements: List[Any] = []
    previous_repair_expenses: float = 0.0
    defect_history: List[Any] = []
    allocations: List[Any] = []
    components: List[Any] = []
    component_replacements: List[Any] = []

class BulkInventoryCreate(BaseModel):
    name: str
    category: str
    department_id: int = 1
    lab_id: int
    total_quantity: int = Field(ge=0)
    working_quantity: int = Field(ge=0)
    damaged_quantity: int = Field(default=0, ge=0)
    missing_quantity: int = Field(default=0, ge=0)
    under_repair_quantity: int = Field(default=0, ge=0)
    min_threshold: int = Field(default=5, ge=0)
    tracking_type: Optional[str] = "Bulk Item"

class BulkInventoryUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    min_threshold: Optional[int] = None
    tracking_type: Optional[str] = None

class BulkInventoryAdjust(BaseModel):
    working_quantity: int = Field(ge=0)
    damaged_quantity: int = Field(ge=0)
    missing_quantity: int = Field(ge=0)
    under_repair_quantity: int = Field(ge=0)
    reason: str

class BulkInventoryResponse(BaseModel):
    id: int
    name: str
    category: str
    department_id: int
    lab_id: int
    lab_name: Optional[str] = None
    room_type: Optional[str] = None
    tracking_type: Optional[str] = "Bulk Item"
    total_quantity: int
    working_quantity: int
    damaged_quantity: int
    missing_quantity: int
    under_repair_quantity: int
    min_threshold: int
    in_use_count: Optional[int] = 0
    remaining_available: Optional[int] = None
    is_low_stock: Optional[bool] = False
    qr_code: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# --- QR Code & Scanning ---
class QRLookupRequest(BaseModel):
    identifier: str

# --- Faults & Repairs ---
class RepairPartItemCreate(BaseModel):
    part_name: str
    part_number: Optional[str] = None
    quantity: int = Field(default=1, ge=1)
    unit_cost: float = Field(default=0.0, ge=0.0)

class RepairPartItemResponse(BaseModel):
    id: int
    repair_id: int
    part_name: str
    part_number: Optional[str] = None
    quantity: int
    unit_cost: float
    created_at: datetime

    class Config:
        from_attributes = True

class FaultStatusHistoryResponse(BaseModel):
    id: int
    fault_id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    previous_status: Optional[str] = None
    new_status: str
    action: Optional[str] = None
    reason: Optional[str] = None
    timestamp: datetime

    class Config:
        from_attributes = True

class FaultReportCreate(BaseModel):
    title: Optional[str] = None
    asset_id: Optional[int] = None
    bulk_id: Optional[int] = None
    lab_id: int
    fault_category: str
    priority: FaultPriority = FaultPriority.MEDIUM
    description: str
    photo_url: Optional[str] = None
    is_safety_hazard: bool = False
    safety_warning: Optional[str] = None
    condition_reported: Optional[str] = None  # Working, Not Working, Repair Required, Under Maintenance, Beyond Repair, Recommended for E-Waste


class FaultWarrantyRepairUpdate(BaseModel):
    warranty_verified: Optional[bool] = None
    warranty_covered: Optional[bool] = None
    warranty_verification_notes: Optional[str] = None
    service_provider_name: Optional[str] = None
    service_provider_contact: Optional[str] = None
    repair_quotation_ref: Optional[str] = None
    estimated_repair_cost: Optional[float] = None
    estimated_repair_days: Optional[int] = None
    repair_workflow_stage: Optional[str] = None
    repair_warranty_info: Optional[str] = None
    service_report_url: Optional[str] = None

class RepairJobAssign(BaseModel):
    fault_id: Optional[int] = None
    technician_id: int
    due_date: Optional[datetime] = None
    assignment_notes: Optional[str] = None

class RepairJobUpdate(BaseModel):
    status: Optional[FaultStatus] = None
    diagnosis: Optional[str] = None
    troubleshooting_steps: Optional[str] = None
    work_performed: Optional[str] = None
    notes: Optional[str] = None
    parts_requested: Optional[str] = None
    repair_cost: Optional[float] = None
    replacement_recommended: Optional[bool] = False
    unable_to_repair_reason: Optional[str] = None
    parts_used: Optional[List[RepairPartItemCreate]] = None

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v):
        if isinstance(v, str):
            v_lower = v.strip().lower()
            if v_lower in ["awaiting verification", "repair completed — awaiting verification", "repair completed"]:
                return FaultStatus.AWAITING_VERIFICATION
            if v_lower in ["closed", "verified and closed"]:
                return FaultStatus.CLOSED
            for member in FaultStatus:
                if member.value.lower() == v_lower:
                    return member
        return v

class RepairJobVerify(BaseModel):
    is_verified: bool
    verification_notes: Optional[str] = None
    rejection_reason: Optional[str] = None

class FaultRejectRequest(BaseModel):
    rejection_reason: str

class FaultReopenRequest(BaseModel):
    reopen_reason: str

class RepairJobResponse(BaseModel):
    id: int
    fault_id: int
    technician_id: int
    technician_name: Optional[str] = None
    assigned_by_id: Optional[int] = None
    assigned_by_name: Optional[str] = None
    status: FaultStatus
    due_date: Optional[datetime] = None
    assignment_notes: Optional[str] = None
    diagnosis: Optional[str] = None
    troubleshooting_steps: Optional[str] = None
    work_performed: Optional[str] = None
    notes: Optional[str] = None
    parts_requested: Optional[str] = None
    repair_cost: float = 0.0
    completion_time: Optional[datetime] = None
    replacement_recommended: bool = False
    unable_to_repair_reason: Optional[str] = None
    is_verified: bool = False
    verified_by_id: Optional[int] = None
    verified_by_name: Optional[str] = None
    verified_at: Optional[datetime] = None
    verification_notes: Optional[str] = None
    parts_used: List[RepairPartItemResponse] = []
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class FaultReportResponse(BaseModel):
    id: int
    report_number: str
    title: Optional[str] = None
    asset_id: Optional[int] = None
    asset_custom_id: Optional[str] = None
    asset_name: Optional[str] = None
    bulk_id: Optional[int] = None
    bulk_name: Optional[str] = None
    lab_id: int
    lab_name: Optional[str] = None
    reported_by_id: int
    reported_by_name: Optional[str] = None
    fault_category: str
    priority: FaultPriority
    description: str
    photo_url: Optional[str] = None
    is_safety_hazard: bool = False
    safety_warning: Optional[str] = None
    rejection_reason: Optional[str] = None
    ai_suggested_category: Optional[str] = None
    ai_suggested_priority: Optional[str] = None
    ai_confidence: Optional[float] = None
    status: FaultStatus
    condition_reported: Optional[str] = None
    warranty_verified: bool = False
    warranty_covered: Optional[bool] = None
    warranty_verification_notes: Optional[str] = None
    service_provider_name: Optional[str] = None
    service_provider_contact: Optional[str] = None
    repair_quotation_ref: Optional[str] = None
    estimated_repair_cost: Optional[float] = None
    estimated_repair_days: Optional[int] = None
    repair_workflow_stage: Optional[str] = None
    repair_warranty_info: Optional[str] = None
    service_report_url: Optional[str] = None
    defect_occurrence_number: Optional[int] = None
    auto_warranty_status: Optional[str] = None
    supplier_email_draft: Optional[str] = None
    auto_ewaste_triggered: bool = False
    warranty_detection: Optional[Any] = None
    asset_defect_count: Optional[int] = None
    asset_purchase_info: Optional[Any] = None
    created_at: datetime
    updated_at: datetime
    repair_job: Optional[RepairJobResponse] = None
    status_history: List[FaultStatusHistoryResponse] = []

    class Config:
        from_attributes = True

class TechnicianSummaryResponse(BaseModel):
    id: int
    full_name: str
    email: str
    phone_number: Optional[str] = None
    active_assigned_jobs: int = 0
    completed_repairs: int = 0

# --- Transfers ---
class TransferApprovalDecisionResponse(BaseModel):
    id: int
    transfer_id: int
    approver_id: int
    approver_name: Optional[str] = None
    role_at_approval: str
    stage: str
    decision: str
    comments: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class TransferStatusHistoryResponse(BaseModel):
    id: int
    transfer_id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    previous_status: Optional[str] = None
    new_status: str
    action: Optional[str] = None
    reason: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class TransferRequestCreate(BaseModel):
    source_lab_id: int
    destination_lab_id: int
    asset_id: Optional[int] = None
    bulk_id: Optional[int] = None
    quantity: int = Field(default=1, ge=1)
    reason: str
    priority: Optional[str] = "Normal"
    notes: Optional[str] = None
    is_draft: Optional[bool] = False
    requires_principal_approval: Optional[bool] = True

class TransferApproval(BaseModel):
    status: str  # Approved, Rejected, More Info Requested
    remarks: Optional[str] = None
    stage: Optional[str] = None

class TransferApprovalRequest(BaseModel):
    decision: str  # Approved, Rejected, More Info Requested
    stage: Optional[str] = None
    comments: Optional[str] = None
    rejection_reason: Optional[str] = None

class TransferDispatchConfirm(BaseModel):
    dispatch_notes: Optional[str] = None

class TransferReceiptConfirm(BaseModel):
    condition: str = "Good"  # Good, Damaged, Discrepancy
    discrepancy_notes: Optional[str] = None

class TransferDisputeRequest(BaseModel):
    dispute_reason: str

class TransferCancelRequest(BaseModel):
    cancellation_reason: str

class TransferResponse(BaseModel):
    id: int
    request_number: str
    source_lab_id: int
    source_lab_name: Optional[str] = None
    destination_lab_id: int
    destination_lab_name: Optional[str] = None
    asset_id: Optional[int] = None
    asset_custom_id: Optional[str] = None
    asset_name: Optional[str] = None
    bulk_id: Optional[int] = None
    bulk_item_name: Optional[str] = None
    quantity: int
    requested_by_id: int
    requested_by_name: Optional[str] = None
    reason: str
    priority: str = "Normal"
    notes: Optional[str] = None
    status: TransferStatus
    requires_hod_approval: bool
    hod_approved_by_id: Optional[int] = None
    hod_approved_by_name: Optional[str] = None
    hod_approval_status: str
    hod_remarks: Optional[str] = None
    requires_principal_approval: bool
    principal_approved_by_id: Optional[int] = None
    principal_approved_by_name: Optional[str] = None
    principal_approval_status: str
    principal_remarks: Optional[str] = None
    dispatched_by_id: Optional[int] = None
    dispatched_by_name: Optional[str] = None
    dispatched_at: Optional[datetime] = None
    dispatch_notes: Optional[str] = None
    received_by_id: Optional[int] = None
    received_by_name: Optional[str] = None
    received_at: Optional[datetime] = None
    receipt_condition: Optional[str] = None
    receipt_discrepancy_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    cancellation_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    approval_decisions: List[TransferApprovalDecisionResponse] = []
    status_history: List[TransferStatusHistoryResponse] = []

    class Config:
        from_attributes = True

# --- Purchases & Goods Receipt ---
class PurchaseApprovalDecisionResponse(BaseModel):
    id: int
    purchase_id: int
    approver_id: int
    approver_name: Optional[str] = None
    role_at_approval: str
    stage: str
    decision: str
    comments: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class GoodsReceiptRecordResponse(BaseModel):
    id: int
    purchase_id: int
    received_by_id: int
    received_by_name: Optional[str] = None
    quantity_received: int
    condition_received: str
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class PurchaseStatusHistoryResponse(BaseModel):
    id: int
    purchase_id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    previous_status: Optional[str] = None
    new_status: str
    action: Optional[str] = None
    reason: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class PurchaseRequestCreate(BaseModel):
    request_type: Optional[str] = "New Purchase"  # New Purchase, Replenishment, Replacement
    item_name: str
    description: Optional[str] = None
    category: str
    lab_id: int
    quantity: int = Field(default=1, ge=1)
    unit: Optional[str] = "Units"
    estimated_unit_cost: Optional[float] = None
    estimated_cost: Optional[float] = None  # Backward compatibility
    justification: str
    linked_fault_id: Optional[int] = None
    linked_asset_id: Optional[int] = None
    supplier_name: Optional[str] = None
    supplier_contact: Optional[str] = None
    quotation_ref: Optional[str] = None
    attachment_url: Optional[str] = None
    specifications: Optional[str] = None
    is_high_value: Optional[bool] = None
    is_draft: Optional[bool] = False

class PurchaseApproval(BaseModel):
    status: str  # Approved or Rejected
    remarks: Optional[str] = None
    stage: Optional[str] = None

class PurchaseApprovalRequest(BaseModel):
    decision: str  # Approved, Rejected, More Info Requested
    stage: Optional[str] = None
    comments: Optional[str] = None
    rejection_reason: Optional[str] = None

class PurchaseOrderCreate(BaseModel):
    po_number: str
    supplier_name: str
    ordered_cost: float
    expected_delivery_date: Optional[datetime] = None
    order_notes: Optional[str] = None

class GoodsReceiptCreate(BaseModel):
    quantity_received: int = Field(ge=1)
    condition_received: Optional[str] = "Satisfactory / Working"
    notes: Optional[str] = None
    serial_numbers: Optional[List[str]] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    warranty_expiry: Optional[datetime] = None
    invoice_number: Optional[str] = None

class PurchaseResponse(BaseModel):
    id: int
    request_number: str
    request_type: str = "New Purchase"
    item_name: str
    description: Optional[str] = None
    category: str
    lab_id: int
    lab_name: Optional[str] = None
    quantity: int
    unit: str = "Units"
    estimated_unit_cost: Optional[float] = None
    estimated_total_cost: Optional[float] = None
    estimated_cost: Optional[float] = None
    justification: str
    linked_fault_id: Optional[int] = None
    linked_asset_id: Optional[int] = None
    linked_asset_custom_id: Optional[str] = None
    requested_by_id: int
    requested_by_name: Optional[str] = None
    supplier_name: Optional[str] = None
    supplier_contact: Optional[str] = None
    quotation_ref: Optional[str] = None
    attachment_url: Optional[str] = None
    status: PurchaseStatus
    hod_approved_by_id: Optional[int] = None
    hod_approved_by_name: Optional[str] = None
    hod_approval_status: str
    hod_remarks: Optional[str] = None
    principal_approved_by_id: Optional[int] = None
    principal_approved_by_name: Optional[str] = None
    principal_approval_status: str
    principal_remarks: Optional[str] = None
    rejection_reason: Optional[str] = None
    more_info_notes: Optional[str] = None
    po_number: Optional[str] = None
    ordered_by_id: Optional[int] = None
    ordered_by_name: Optional[str] = None
    ordered_at: Optional[datetime] = None
    ordered_cost: Optional[float] = None
    expected_delivery_date: Optional[datetime] = None
    order_notes: Optional[str] = None
    quantity_received: int = 0
    quantity_outstanding: int = 1
    procured_by_id: Optional[int] = None
    procured_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    approval_decisions: List[PurchaseApprovalDecisionResponse] = []
    goods_receipts: List[GoodsReceiptRecordResponse] = []
    status_history: List[PurchaseStatusHistoryResponse] = []
    funding_proposal_id: Optional[int] = None
    delivery_status: Optional[str] = None
    supplier_dispatch_date: Optional[str] = None
    tracking_number: Optional[str] = None
    tracking_url: Optional[str] = None
    courier_details: Optional[str] = None
    actual_arrival_date: Optional[datetime] = None
    inspection_status: Optional[str] = None
    installation_status: Optional[str] = None
    warranty_duration: Optional[str] = None
    guarantee_duration: Optional[str] = None
    specifications: Optional[str] = None
    is_high_value: bool = False
    purchase_report_snapshot: Optional[Any] = None
    invoice_number: Optional[str] = None


class PurchaseDeliveryTrackingUpdate(BaseModel):
    delivery_status: str
    supplier_dispatch_date: Optional[str] = None
    tracking_number: Optional[str] = None
    tracking_url: Optional[str] = None
    courier_details: Optional[str] = None
    actual_arrival_date: Optional[datetime] = None
    inspection_status: Optional[str] = None
    installation_status: Optional[str] = None
    assigned_lab_id: Optional[int] = None
    warranty_duration: Optional[str] = None
    guarantee_duration: Optional[str] = None
    specifications: Optional[str] = None
    is_high_value: bool = False
    purchase_report_snapshot: Optional[Any] = None
    invoice_number: Optional[str] = None
    notes: Optional[str] = None

    class Config:
        from_attributes = True

# --- Stock Movement Ledger ---
class StockMovementResponse(BaseModel):
    id: int
    item_type: str
    item_id: int
    item_name: str
    from_lab_id: Optional[int] = None
    from_lab_name: Optional[str] = None
    to_lab_id: Optional[int] = None
    to_lab_name: Optional[str] = None
    quantity: int
    reference_type: str
    reference_id: Optional[str] = None
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    notes: Optional[str] = None
    timestamp: datetime

    class Config:
        from_attributes = True

class AssetRetireRequest(BaseModel):
    retirement_reason: str

# --- Timetable ---
class TimetableSlotCreate(BaseModel):
    lab_id: int
    day_of_week: str
    start_time: str
    end_time: str
    subject: str
    batch_or_class: str
    instructor_name: str
    is_maintenance: bool = False
    notes: Optional[str] = None

class TimetableSlotResponse(BaseModel):
    id: int
    lab_id: int
    day_of_week: str
    start_time: str
    end_time: str
    subject: str
    batch_or_class: str
    instructor_name: str
    is_maintenance: bool
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

# --- Notifications ---
class NotificationResponse(BaseModel):
    id: int
    title: str
    message: str
    link: Optional[str] = None
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True

# --- Audit Logs ---
class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    user_email: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    asset_code: Optional[str] = None
    lab_name: Optional[str] = None
    department_name: Optional[str] = None
    details: Optional[str] = None
    ip_address: Optional[str] = None
    timestamp: datetime

    class Config:
        from_attributes = True

# --- AI & Assistant ---
class FaultClassifyRequest(BaseModel):
    description: str

class FaultClassifyResponse(BaseModel):
    category: str
    suggested_priority: FaultPriority
    confidence: float
    recommended_technician: str
    is_synthetic_demonstration: bool = True
    notice: str

class AssistantQueryRequest(BaseModel):
    query: str

class AssistantQueryResponse(BaseModel):
    query: str
    answer: str
    sql_intent: Optional[str] = None
    results: Optional[List[dict]] = None
    authorized_labs: List[str] = []

class DemandForecastResponse(BaseModel):
    category: str
    item_name: Optional[str] = None
    current_stock: int
    monthly_consumption_rate: float
    recommended_replenishment: int
    prediction_horizon: str
    confidence_level: str

class TelemetryHeartbeatRequest(BaseModel):
    asset_id: str
    is_healthy: bool = True
    ip_address: Optional[str] = None
    cpu_usage: Optional[float] = None
    ram_usage: Optional[float] = None
    disk_usage: Optional[float] = None
    temperature: Optional[float] = None
    hardware_status: Optional[str] = "Healthy"
    detected_issue: Optional[str] = None

class TelemetryItemResponse(BaseModel):
    id: int
    asset_id: str
    name: str
    category: str
    lab_id: int
    lab_name: str
    location_in_lab: Optional[str] = None
    is_online: bool
    hardware_status: str
    cpu_usage: Optional[float] = None
    ram_usage: Optional[float] = None
    disk_usage: Optional[float] = None
    temperature: Optional[float] = None
    auto_detected_issue: Optional[str] = None
    last_heartbeat_at: Optional[datetime] = None
    current_asset_status: str

class TelemetryLabOverview(BaseModel):
    total_monitored: int
    online_count: int
    offline_count: int
    warning_count: int
    critical_count: int
    avg_cpu_usage: float
    avg_ram_usage: float
    recent_auto_faults: List[dict] = []
    items: List[TelemetryItemResponse] = []

    limitations_notice: str = "Automated telemetry requires physical lab inspection before electrical certification."


# --- Lab Equipment Exchange (Internal & External HOD-to-HOD) ---
class InternalExchangeCreate(BaseModel):
    sending_lab_id: int
    receiving_lab_id: int
    receiving_hod_id: int
    equipment_name: str
    quantity: int = Field(default=1, ge=1)
    reason: str
    additional_message: Optional[str] = None
    required_date: str
    requires_principal_approval: bool = False


class ExternalExchangeCreate(BaseModel):
    external_institution_name: str
    external_department_or_lab: str
    external_hod_name: Optional[str] = None
    external_contact_info: str
    our_hod_id: Optional[int] = None
    equipment_name: str
    quantity: int = Field(default=1, ge=1)
    purpose: str
    reason: str
    required_date: str
    additional_message: Optional[str] = None
    requires_principal_approval: bool = True
    origin_scope: Optional[str] = "Other Dept / Lab Within College"


class ExchangePrincipalPermissionChoice(BaseModel):
    requires_principal_approval: bool
    hod_recommendation: Optional[str] = None


class InternalExchangeRespond(BaseModel):
    action: str  # accept, reject, clarify
    message: Optional[str] = None


class ExchangeForwardToPrincipal(BaseModel):
    hod_recommendation: str


class ExchangeHodExternalAction(BaseModel):
    action: str  # start_review, reject, request_info, communicate_decision
    message: str


class ExchangePrincipalDecision(BaseModel):
    decision: str  # approve, reject, request_info
    decision_message: str


class ExchangeForwardToInstructor(BaseModel):
    instructor_id: int
    hod_instructions: str


class ExchangeInstructorAction(BaseModel):
    action: str  # confirm_available, accept, report_unavailable, clarify, in_progress, complete
    notes: Optional[str] = None


class ExchangeMessageCreate(BaseModel):
    message: str
    recipient_role: Optional[str] = None


class ExchangeCancelRequest(BaseModel):
    reason: str


class ExchangeMessageResponse(BaseModel):
    id: int
    exchange_id: int
    sender_id: int
    sender_name: str
    sender_role: str
    recipient_role: Optional[str] = None
    action_tag: Optional[str] = None
    message: str
    created_at: datetime

    class Config:
        from_attributes = True


class ExchangeStatusHistoryResponse(BaseModel):
    id: int
    exchange_id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    user_role: Optional[str] = None
    previous_status: Optional[str] = None
    new_status: str
    action: str
    remarks: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class LabExchangeResponse(BaseModel):
    id: int
    request_number: str
    exchange_type: ExchangeType
    sender_hod_id: int
    sender_hod_name: str

    sending_lab_id: Optional[int] = None
    sending_lab_name: Optional[str] = None
    receiving_lab_id: Optional[int] = None
    receiving_lab_name: Optional[str] = None
    receiving_hod_id: Optional[int] = None
    receiving_hod_name: Optional[str] = None
    receiving_hod_decision: Optional[str] = None
    receiving_hod_remarks: Optional[str] = None
    requires_principal_approval: bool = False

    external_institution_name: Optional[str] = None
    external_department_or_lab: Optional[str] = None
    external_hod_name: Optional[str] = None
    external_contact_info: Optional[str] = None
    our_hod_id: Optional[int] = None
    our_hod_name: Optional[str] = None
    purpose: Optional[str] = None
    origin_scope: Optional[str] = None

    equipment_name: str
    quantity: int
    reason: str
    additional_message: Optional[str] = None
    required_date: str
    status: ExchangeStatus

    forwarded_to_principal_by_id: Optional[int] = None
    forwarded_to_principal_by_name: Optional[str] = None
    forwarded_to_principal_at: Optional[datetime] = None
    hod_recommendation: Optional[str] = None

    principal_id: Optional[int] = None
    principal_name: Optional[str] = None
    principal_decision: Optional[str] = None
    principal_decision_message: Optional[str] = None
    principal_decided_at: Optional[datetime] = None
    decision_communicated_at: Optional[datetime] = None

    assigned_instructor_id: Optional[int] = None
    assigned_instructor_name: Optional[str] = None
    forwarded_to_instructor_by_id: Optional[int] = None
    forwarded_to_instructor_at: Optional[datetime] = None
    hod_instructions: Optional[str] = None

    instructor_availability: Optional[str] = None
    instructor_notes: Optional[str] = None
    instructor_confirmed_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    rejection_reason: Optional[str] = None
    cancellation_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    messages: List[ExchangeMessageResponse] = []
    status_history: List[ExchangeStatusHistoryResponse] = []

    class Config:
        from_attributes = True


# ==============================================================================
# REPAIR VS PURCHASE COMPARISON, FUNDING PROPOSALS & MOVEMENT TRACKING
# ==============================================================================
class ComparisonCreate(BaseModel):
    asset_id: Optional[int] = None
    fault_id: Optional[int] = None
    current_condition: Optional[str] = None
    original_purchase_price: Optional[float] = None
    purchase_date_str: Optional[str] = None
    equipment_age_str: Optional[str] = None
    warranty_status_str: Optional[str] = None
    previous_repair_expenses: float = 0.0
    current_repair_quotation: float = 0.0
    spare_parts_cost: float = 0.0
    service_charges: float = 0.0
    transport_charges: float = 0.0
    estimated_repair_days: Optional[int] = None
    expected_usable_life_repair: Optional[str] = None
    repair_warranty: Optional[str] = None
    repair_notes: Optional[str] = None

    new_equipment_name: str
    new_brand_model: Optional[str] = None
    new_supplier_name: Optional[str] = None
    new_supplier_contact: Optional[str] = None
    new_quotation_amount: float = 0.0
    new_additional_costs: float = 0.0
    new_installation_cost: float = 0.0
    expected_delivery_days: Optional[int] = None
    new_warranty_duration: Optional[str] = None
    new_guarantee_duration: Optional[str] = None
    new_specs: Optional[str] = None
    new_benefits: Optional[str] = None
    expected_usable_life_new: Optional[str] = None
    new_quotes_json: Optional[str] = None
    quotation_doc_url: Optional[str] = None

    recommended_option: str
    reason_for_recommendation: str
    technical_justification: Optional[str] = None
    financial_justification: Optional[str] = None
    risk_of_continued_repair: Optional[str] = None
    benefits_of_new: Optional[str] = None
    supporting_doc_url: Optional[str] = None


class FundingProposalCreate(BaseModel):
    comparison_id: Optional[int] = None
    asset_id: Optional[int] = None
    fault_id: Optional[int] = None
    department_id: Optional[int] = None
    lab_id: Optional[int] = None
    equipment_name: str
    reason: str
    existing_condition: Optional[str] = None
    original_purchase_info: Optional[str] = None
    supplier_manufacturer_info: Optional[str] = None
    warranty_guarantee_status: Optional[str] = None
    repair_cost_estimate: Optional[float] = None
    new_purchase_estimate: Optional[float] = None
    recommended_option: str
    amount_requested: float
    store_recommendation: str
    hod_comments: Optional[str] = None
    supporting_doc_url: Optional[str] = None


class FundingPrincipalDecision(BaseModel):
    decision: str  # Approved for Repair, Approved for New Equipment Purchase, Approved with Modifications, Rejected, Additional Information Required, Revised Quotation Requested
    approved_option: Optional[str] = None
    approved_amount: Optional[float] = None
    principal_remarks: Optional[str] = None


class FundingExecutePayload(BaseModel):
    actual_expenditure: Optional[float] = None
    final_invoice_url: Optional[str] = None
    execution_notes: Optional[str] = None


class MovementHandoverCreate(BaseModel):
    asset_id: int
    movement_type: str = "Service Handover"  # Service Handover, Warranty Service, Paid Repair, Lab Transfer, Supplier Delivery, Store Assignment
    from_location: Optional[str] = None
    to_location: str
    from_lab_id: Optional[int] = None
    to_lab_id: Optional[int] = None
    responsible_person: Optional[str] = None
    fault_id: Optional[int] = None
    technician_name: Optional[str] = None
    service_centre_name: Optional[str] = None
    service_contact_person: Optional[str] = None
    service_address: Optional[str] = None
    service_phone: Optional[str] = None
    handover_reason: str
    fault_description: Optional[str] = None
    quotation_ref: Optional[str] = None
    approval_ref: Optional[str] = None
    condition_at_handover: Optional[str] = None
    handover_doc_url: Optional[str] = None
    handover_notes: Optional[str] = None
    expected_return_date: Optional[datetime] = None


class MovementStageUpdate(BaseModel):
    service_stage: str  # Handed Over, Received by Technician, Under Inspection, Awaiting Spare Parts, Repair in Progress, Ready for Return, Returned to Lab, Delayed
    notes: Optional[str] = None
    expected_return_date: Optional[datetime] = None
    return_date_revision_reason: Optional[str] = None
    attachment_url: Optional[str] = None


class MovementConfirmReturn(BaseModel):
    received_by_name: Optional[str] = None
    destination_location: Optional[str] = None
    to_lab_id: Optional[int] = None
    condition_after_return: str  # Working, Under Observation, Repair Unsuccessful, Beyond Repair
    work_completed: str
    actual_repair_cost: Optional[float] = None
    service_report_url: Optional[str] = None
    repair_warranty: Optional[str] = None
    is_working_confirmed: bool = True
    notes: Optional[str] = None


class PurchaseRequestUpdate(BaseModel):
    request_type: Optional[str] = None
    item_name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    quantity: Optional[int] = Field(default=None, ge=1)
    unit: Optional[str] = None
    estimated_unit_cost: Optional[float] = None
    justification: Optional[str] = None
    supplier_name: Optional[str] = None
    supplier_contact: Optional[str] = None
    quotation_ref: Optional[str] = None


class FaultReportUpdate(BaseModel):
    title: Optional[str] = None
    fault_category: Optional[str] = None
    priority: Optional[FaultPriority] = None
    description: Optional[str] = None
    condition_reported: Optional[str] = None
    is_safety_hazard: Optional[bool] = None
    safety_warning: Optional[str] = None
    service_provider_name: Optional[str] = None
    service_provider_contact: Optional[str] = None


class TransferRequestUpdate(BaseModel):
    quantity: Optional[int] = Field(default=None, ge=1)
    reason: Optional[str] = None
    priority: Optional[str] = None
    notes: Optional[str] = None


class ExchangeUpdateRequest(BaseModel):
    equipment_name: Optional[str] = None
    quantity: Optional[int] = Field(default=None, ge=1)
    reason: Optional[str] = None
    additional_message: Optional[str] = None
    required_date: Optional[str] = None
    purpose: Optional[str] = None


class FundingProposalUpdate(BaseModel):
    equipment_name: Optional[str] = None
    reason: Optional[str] = None
    existing_condition: Optional[str] = None
    recommended_option: Optional[str] = None
    amount_requested: Optional[float] = None
    store_recommendation: Optional[str] = None
    hod_comments: Optional[str] = None


class EWasteUpdateRequest(BaseModel):
    item_name: Optional[str] = None
    category: Optional[EWasteCategory] = None
    serial_number: Optional[str] = None
    estimated_weight_kg: Optional[float] = None
    hazardous_substances: Optional[str] = None
    reason_for_condemnation: Optional[str] = None
    damage_details: Optional[str] = None
    condition_at_recommendation: Optional[str] = None


class EquipmentAllocationCreate(BaseModel):
    bulk_id: Optional[int] = None
    asset_id: Optional[int] = None
    lab_id: Optional[int] = None
    quantity: int = Field(default=1, ge=1, le=50)
    equipment_id_prefix: Optional[str] = None
    assigned_to_person: str
    assigned_department: Optional[str] = None
    assigned_location: str
    condition: Optional[str] = "Working"
    notes: Optional[str] = None


class EquipmentAllocationReturn(BaseModel):
    condition: Optional[str] = "Working"
    notes: Optional[str] = None


class ComponentReplaceRequest(BaseModel):
    computer_set_id: int
    old_component_id: int
    new_component_id: int
    old_component_condition: str = "Damaged"  # Damaged, Under Repair, Needs Maintenance
    reason: str


class ComputerSetCreate(BaseModel):
    computer_set_code: str  # e.g. PC-001
    set_name: Optional[str] = None
    lab_id: int
    department_id: int = 1
    location_in_lab: Optional[str] = None
    manufacturer: Optional[str] = None
    purchase_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[datetime] = None
    expected_lifespan_years: Optional[float] = 5.0
    component_roles: Optional[List[str]] = ["PC/CPU", "Monitor", "Keyboard", "Mouse", "Power Cable"]


class QRQuickStatusUpdate(BaseModel):
    identifier: str
    condition: str  # Working, Damaged, Under Repair, Needs Maintenance
    notes: Optional[str] = None


class ItemClassifyRequest(BaseModel):
    item_name: str
    description: Optional[str] = None
    lab_id: Optional[int] = None
    location_name: Optional[str] = None
    quantity: int = 1


class RepairVsReplaceAIRequest(BaseModel):
    asset_id: Optional[int] = None
    item_name: Optional[str] = None
    estimated_repair_cost: float = Field(ge=0)
    new_equipment_cost: float = Field(ge=0)
    previous_repair_expenses: Optional[float] = None
    age_years: Optional[float] = None
    expected_lifespan_years: Optional[float] = None
    warranty_active: Optional[bool] = None
    recurring_faults_count: Optional[int] = None


class OnlinePriceCompareRequest(BaseModel):
    query: str
    asset_id: Optional[int] = None
    repair_cost_estimate: Optional[float] = None


class NetworkActivityIngest(BaseModel):
    device_code: str
    device_name: Optional[str] = None
    device_type: Optional[str] = "Wi-Fi Client"
    connection_type: Optional[str] = "Wi-Fi"
    mac_address: Optional[str] = None
    ip_address: Optional[str] = None
    lab_id: Optional[int] = None
    account_identifier: Optional[str] = None
    account_name: Optional[str] = None
    account_role: Optional[str] = "Student"
    ap_or_switch_name: Optional[str] = "Managed Campus AP"
    bandwidth_mbps: float = 12.5
    duration_minutes: int = 15
    accessed_service_or_domain: Optional[str] = "Academic Portal"


class NetworkExamModeUpdate(BaseModel):
    exam_mode_enabled: bool
    exam_session_name: Optional[str] = None
    blocked_categories: Optional[List[str]] = ["Gaming", "Streaming", "Social Media", "Unauthorized VPN"]


class NetworkViolationInvestigate(BaseModel):
    investigation_status: str  # Under Investigation, Resolved, Escalated
    investigation_notes: str
    resolution_decision: Optional[str] = None


# --- Stage 2: Enhanced Network Monitoring & Access Control Schemas ---
class MonitoringAgentRegisterRequest(BaseModel):
    asset_id: int
    hostname: Optional[str] = None
    mac_address: Optional[str] = None
    agent_version: Optional[str] = "1.0.0"
    is_demo: bool = False


class MonitoringAgentHeartbeatRequest(BaseModel):
    device_code: str
    ip_address: Optional[str] = None
    connection_state: str = "Connected"
    logged_in_user_id: Optional[str] = None
    logged_in_user_name: Optional[str] = None
    logged_in_role: Optional[str] = "Student"
    identity_verified: bool = False
    auth_source: Optional[str] = "OS-Agent"
    bytes_sent: Optional[float] = 0.0
    bytes_received: Optional[float] = 0.0


class NetworkModeApplyRequest(BaseModel):
    lab_id: Optional[int] = None  # None = Global Default
    mode: str  # NORMAL_LAB, EXAMINATION, RESTRICTED_OFFLINE
    session_name: Optional[str] = None
    exam_start_at: Optional[datetime] = None
    exam_end_at: Optional[datetime] = None
    allowed_services: Optional[List[str]] = None
    blocked_categories: Optional[List[str]] = None
    heartbeat_interval_sec: Optional[int] = Field(default=30, ge=5, le=600)
    offline_threshold_sec: Optional[int] = Field(default=120, ge=15, le=3600)
    confirm_change: bool = True


class NetworkIssueReportRequest(BaseModel):
    lab_id: int
    device_code: Optional[str] = None
    title: str
    description: str
    severity: str = "Medium"


# --- Module 1: Computer Set & Component-Level Management Schemas ---
class ComputerSetComponentInput(BaseModel):
    component_role: str  # CPU, Monitor, Keyboard, Mouse, Power Cable, Network Cable, Other Accessory
    name: str
    component_code: Optional[str] = None
    serial_number: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    purchase_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[datetime] = None
    condition: str = "Working"
    acquisition_source: str = "Newly Purchased"


class ComputerSetCreateRequest(BaseModel):
    set_code: Optional[str] = None  # e.g., CS-001
    set_name: str  # e.g., Computer Set 001
    lab_id: int
    location_in_lab: Optional[str] = None  # Row 1, Seat 1
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    purchase_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[datetime] = None
    expected_lifespan_years: Optional[float] = 5.0
    components: List[ComputerSetComponentInput] = []


class ComponentAddToSetRequest(BaseModel):
    set_id: int
    component_role: str
    name: str
    component_code: Optional[str] = None
    serial_number: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    purchase_date: Optional[datetime] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[datetime] = None
    condition: str = "Working"
    acquisition_source: str = "Newly Purchased"
    notes: Optional[str] = None


class ComponentAssignOrTransferRequest(BaseModel):
    component_id: int
    target_set_id: Optional[int] = None  # None = remove / unassign to store
    reason: str
    acquisition_source: Optional[str] = None
    condition: Optional[str] = None


class ComponentDamageAndReplaceRequest(BaseModel):
    computer_set_id: int
    damaged_component_id: int
    damage_reason: str
    damage_description: str
    new_damaged_condition: str = "Damaged"  # Damaged, Under Repair, Needs Maintenance, Disposed
    photo_url: Optional[str] = None
    replacement_source: str  # Newly Purchased, Existing College Inventory, Transferred from Another Computer Set, Repaired and Returned, Other
    replacement_component_id: Optional[int] = None  # Existing component to swap in
    # OR details for a newly purchased replacement component:
    new_component_name: Optional[str] = None
    new_component_code: Optional[str] = None
    new_component_serial: Optional[str] = None
    new_component_brand: Optional[str] = None
    new_component_cost: Optional[float] = None
    approval_notes: Optional[str] = None


class ComponentRepairRecordRequest(BaseModel):
    component_id: int
    repair_notes: str
    repair_cost: float = Field(default=0.0, ge=0)
    condition_after_repair: str = "Working"
    return_to_set_id: Optional[int] = None


# --- Module 2 & 3: Lab Equipment Capacity & Student Seating Capacity Schemas ---
class LabEquipmentCapacityUpdate(BaseModel):
    max_equipment_capacity: int = Field(ge=0)
    capacity_unit_type: str = "Computer Sets"  # Computer Sets, Individual Assets, All Units
    reason: Optional[str] = "Capacity configuration update"


class LabSeatingCapacityUpdate(BaseModel):
    total_physical_seats: int = Field(ge=0)
    unusable_seats: int = Field(ge=0)
    occupied_seats: int = Field(ge=0)
    unusable_seats_reason: Optional[str] = None
    reason: Optional[str] = "Seating update"


class LabEquipmentItemCapacityCreate(BaseModel):
    equipment_name: str
    category: str = "IT and Computing Assets"
    max_count: int = Field(ge=0)
    used_count: int = Field(ge=0)
    location_place: Optional[str] = None
    condition_type: str = "New"  # New, Old, Mixed, Working, Needs Maintenance
    notes: Optional[str] = None


class LabEquipmentItemCapacityUpdate(BaseModel):
    equipment_name: Optional[str] = None
    category: Optional[str] = None
    max_count: Optional[int] = Field(default=None, ge=0)
    used_count: Optional[int] = Field(default=None, ge=0)
    location_place: Optional[str] = None
    condition_type: Optional[str] = None
    notes: Optional[str] = None


class ComputerSetUpdateRequest(BaseModel):
    set_name: Optional[str] = None
    lab_id: Optional[int] = None
    location_in_lab: Optional[str] = None
    condition: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None


class ComponentUpdateRequest(BaseModel):
    name: Optional[str] = None
    component_role: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    condition: Optional[str] = None
    acquisition_source: Optional[str] = None


class NetworkDeviceUpdateRequest(BaseModel):
    device_name: Optional[str] = None
    connection_type: Optional[str] = None
    ip_address: Optional[str] = None
    mac_address: Optional[str] = None
    ap_or_switch_name: Optional[str] = None
    account_identifier: Optional[str] = None
    account_name: Optional[str] = None
    policy_status: Optional[str] = None

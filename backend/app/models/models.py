import enum
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, Enum, Table, CheckConstraint
)
from sqlalchemy.orm import relationship
from app.core.database import Base

class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    LAB_INSTRUCTOR = "LAB_INSTRUCTOR"
    TECHNICIAN = "TECHNICIAN"
    HOD = "HOD"
    PRINCIPAL = "PRINCIPAL"
    SERVER = "SERVER"
    EXTERNAL_HOD = "EXTERNAL_HOD"


USER_ROLE_DB_ENUM = Enum(
    UserRole,
    name="userrole",
    metadata=Base.metadata
)

class AssetStatus(str, enum.Enum):
    WORKING = "Working"
    FAULT_REPORTED = "Fault reported"
    DAMAGED = "Damaged"
    UNDER_REPAIR = "Under repair"
    MISSING = "Missing"
    REPLACEMENT_REQUESTED = "Replacement requested"
    RETIRED = "Retired"

class FaultPriority(str, enum.Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"

class FaultStatus(str, enum.Enum):
    REPORTED = "Reported"
    REVIEWED = "Reviewed"
    ASSIGNED = "Assigned"
    IN_PROGRESS = "In Progress"
    WAITING_FOR_PARTS = "Waiting for Parts"
    AWAITING_VERIFICATION = "Repair Completed â€” Awaiting Verification"
    RESOLVED = "Resolved"
    CLOSED = "Verified and Closed"
    REJECTED = "Rejected"
    UNABLE_TO_REPAIR = "Unable to Repair"
    REPLACEMENT_RECOMMENDED = "Replacement Recommended"
    REOPENED = "Reopened"

class TransferStatus(str, enum.Enum):
    PENDING_APPROVAL = "Pending Approval"
    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    AWAITING_APPROVAL = "Awaiting Approval"
    APPROVED = "Approved"
    AWAITING_DISPATCH = "Awaiting Dispatch"
    DISPATCHED = "Dispatched"
    RECEIVED_AND_CONFIRMED = "Received and Confirmed"
    COMPLETED = "Completed"
    REJECTED = "Rejected"
    CANCELLED = "Cancelled"
    DISPUTED = "Disputed"

class PurchaseRequestType(str, enum.Enum):
    NEW_PURCHASE = "New Purchase"
    REPLENISHMENT = "Replenishment"
    REPLACEMENT = "Replacement"

class PurchaseStatus(str, enum.Enum):
    PENDING_APPROVAL = "Pending Approval"
    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    SUBMITTED_TO_HOD = "Submitted to HOD"
    HOD_APPROVED = "HOD Approved"
    HOD_REJECTED = "HOD Rejected"
    SUBMITTED_TO_PRINCIPAL = "Submitted to Principal"
    PRINCIPAL_APPROVED = "Principal Approved"
    PRINCIPAL_REJECTED = "Principal Rejected"
    PURCHASE_AUTHORIZED = "Purchase Authorized"
    UNDER_REVIEW = "Under Review"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    ORDERED = "Ordered"
    PARTIALLY_RECEIVED = "Partially Received"
    RECEIVED = "Received"
    COMPLETED = "Completed"
    CLOSED = "Closed"
    CANCELLED = "Cancelled"
    MORE_INFO_REQUESTED = "More Info Requested"
    AWAITING_PROCUREMENT = "Awaiting Procurement"
    PROCURED = "Procured"

class EWasteStatus(str, enum.Enum):
    RECOMMENDED = "Recommended for E-Waste"
    STORE_REVIEW = "Awaiting Store Review"
    PENDING_PRINCIPAL = "Awaiting Principal Approval"
    IDENTIFIED = "Identified"
    APPROVED = "Approved for Condemnation"
    DISPATCHED = "Dispatched to Recycler"
    RECYCLED = "Recycled & Destroyed"
    REJECTED = "Rejected"

class EWasteCategory(str, enum.Enum):
    COMPUTING = "Computing Equipment (CPU/Laptops/Servers)"
    DISPLAYS = "Monitors & Displays (LCD/LED/CRT)"
    BATTERIES = "UPS & Lead-Acid Batteries"
    BOARDS_PCB = "Printed Circuit Boards & RAM"
    CABLING = "Cables, Adapters & Networking"
    LAB_APPARATUS = "Electronic Lab Instruments & Sensors"
    PRINTERS_CONSUMABLES = "Printers, Cartridges & Scanners"
    OTHER = "Other Electronic Scrap"

# Many-to-many link between user (lab instructors) and laboratories
user_lab_access = Table(
    'user_lab_access',
    Base.metadata,
    Column('user_id', Integer, ForeignKey('users.id', ondelete="CASCADE"), primary_key=True),
    Column('lab_id', Integer, ForeignKey('laboratories.id', ondelete="CASCADE"), primary_key=True)
)

class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False, unique=True)
    code = Column(String(20), nullable=False, unique=True)
    
    users = relationship("User", back_populates="department")
    laboratories = relationship("Laboratory", back_populates="department")

class Laboratory(Base):
    __tablename__ = "laboratories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    code = Column(String(50), nullable=False, unique=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    room_number = Column(String(50), nullable=False)
    room_type = Column(String(40), default="Lab", nullable=False)  # Lab, Classroom, Facility
    description = Column(Text, nullable=True)
    qr_code = Column(String(255), unique=True, index=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Lab Equipment Capacity (configurable unit avoids double-counting computer set components)
    max_equipment_capacity = Column(Integer, default=60, nullable=False)
    capacity_unit_type = Column(String(60), default="Computer Sets", nullable=False)  # Computer Sets, Individual Assets, All Units
    capacity_updated_at = Column(DateTime, nullable=True)
    capacity_updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Student Seating Capacity
    total_physical_seats = Column(Integer, default=60, nullable=False)
    unusable_seats = Column(Integer, default=0, nullable=False)
    occupied_seats = Column(Integer, default=0, nullable=False)
    unusable_seats_reason = Column(Text, nullable=True)
    seating_updated_at = Column(DateTime, nullable=True)
    seating_updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    department = relationship("Department", back_populates="laboratories")
    assigned_users = relationship("User", secondary=user_lab_access, back_populates="assigned_labs")
    assets = relationship("Asset", back_populates="laboratory")
    bulk_items = relationship("BulkInventory", back_populates="laboratory")
    timetable_slots = relationship("TimetableSlot", back_populates="laboratory")

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(120), unique=True, index=True, nullable=False)
    full_name = Column(String(120), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(USER_ROLE_DB_ENUM, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    phone_number = Column(String(20), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    department = relationship("Department", back_populates="users")
    assigned_labs = relationship("Laboratory", secondary=user_lab_access, back_populates="assigned_users")
    reported_faults = relationship("FaultReport", foreign_keys="FaultReport.reported_by_id", back_populates="reported_by")
    assigned_repairs = relationship("RepairJob", foreign_keys="RepairJob.technician_id", back_populates="technician")

class Asset(Base):
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(String(80), unique=True, index=True, nullable=False)  # e.g., SMVITM-AIDS-LAB1-PC-01
    name = Column(String(150), nullable=False)
    category = Column(String(80), nullable=False)  # Computing, Electrical, Network, Furniture, etc.
    serial_number = Column(String(100), nullable=True)
    manufacturer = Column(String(100), nullable=True)
    model = Column(String(100), nullable=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    location_in_lab = Column(String(100), nullable=True)  # Row 2, Desk 4
    purchase_date = Column(DateTime, nullable=True)
    purchase_cost = Column(Float, nullable=True)
    warranty_expiry = Column(DateTime, nullable=True)
    status = Column(Enum(AssetStatus), default=AssetStatus.WORKING, nullable=False)
    qr_code = Column(String(255), unique=True, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Extended Master Record: Specs, Condition & Separate Location Tracking
    brand = Column(String(100), nullable=True)
    technical_specs = Column(Text, nullable=True)
    quantity = Column(Integer, default=1, nullable=True)
    condition = Column(String(80), nullable=True)  # Working, Not Working, Repair Required, Under Maintenance, Beyond Repair, Recommended for E-Waste
    location_status = Column(String(80), nullable=True)  # Assigned to Laboratory, Available in Store, Sent for Repair, At Technician / Service Centre, etc.
    current_custodian = Column(String(150), nullable=True)
    previous_location = Column(String(150), nullable=True)
    last_movement_at = Column(DateTime, nullable=True)
    expected_return_date = Column(DateTime, nullable=True)

    # Extended Purchase & Supplier Details
    po_or_invoice_number = Column(String(100), nullable=True)
    total_purchase_cost = Column(Float, nullable=True)
    purchase_ref_number = Column(String(100), nullable=True)
    installation_date = Column(DateTime, nullable=True)
    supplier_name = Column(String(150), nullable=True)
    supplier_address = Column(Text, nullable=True)
    supplier_contact_person = Column(String(120), nullable=True)
    supplier_phone = Column(String(50), nullable=True)
    supplier_email = Column(String(120), nullable=True)
    supplier_website = Column(String(200), nullable=True)
    manufacturer_contact = Column(String(200), nullable=True)
    service_centre_details = Column(Text, nullable=True)
    service_provider_contact = Column(String(200), nullable=True)

    # Separate Warranty & Guarantee Details
    warranty_available = Column(Boolean, nullable=True)
    warranty_start_date = Column(DateTime, nullable=True)
    warranty_duration = Column(String(80), nullable=True)
    warranty_terms = Column(Text, nullable=True)
    warranty_covered_parts = Column(Text, nullable=True)
    extended_warranty_info = Column(Text, nullable=True)
    guarantee_available = Column(Boolean, nullable=True)
    guarantee_start_date = Column(DateTime, nullable=True)
    guarantee_end_date = Column(DateTime, nullable=True)
    guarantee_duration = Column(String(80), nullable=True)
    defect_count = Column(Integer, default=0, nullable=False)
    tracking_type = Column(String(50), default="Individual Asset", nullable=False)  # Individual Asset, Bulk Item, Equipment, Consumable
    expected_lifespan_years = Column(Float, nullable=True)
    is_computer_set = Column(Boolean, default=False, nullable=False)
    parent_asset_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    computer_set_code = Column(String(80), index=True, nullable=True)
    component_role = Column(String(80), nullable=True)  # PC/CPU, Monitor, Keyboard, Mouse, Power Cable, Other Accessory
    acquisition_source = Column(String(100), default="Existing College Inventory", nullable=True)  # Newly Purchased, Existing College Inventory, Transferred from Another Computer Set, Repaired and Returned, Other

    laboratory = relationship("Laboratory", back_populates="assets")
    department = relationship("Department")
    history = relationship("InventoryHistory", back_populates="asset", cascade="all, delete-orphan")
    fault_reports = relationship("FaultReport", back_populates="asset")
    telemetry = relationship("AssetTelemetry", back_populates="asset", uselist=False, cascade="all, delete-orphan")
    documents = relationship("EquipmentDocument", back_populates="asset", cascade="all, delete-orphan")
    movements = relationship("EquipmentMovement", back_populates="asset", cascade="all, delete-orphan")

class AssetTelemetry(Base):
    __tablename__ = "asset_telemetry"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"), unique=True, index=True, nullable=False)
    is_online = Column(Boolean, default=True)
    ip_address = Column(String(50), nullable=True)
    cpu_usage = Column(Float, nullable=True)
    ram_usage = Column(Float, nullable=True)
    disk_usage = Column(Float, nullable=True)
    temperature = Column(Float, nullable=True)
    hardware_status = Column(String(50), default="Healthy")  # "Healthy", "Warning", "Critical", "Offline"
    auto_detected_issue = Column(String(255), nullable=True)
    last_heartbeat_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    asset = relationship("Asset", back_populates="telemetry")

class EWasteItem(Base):
    __tablename__ = "ewaste_records"

    id = Column(Integer, primary_key=True, index=True)
    batch_number = Column(String(50), index=True, nullable=True)
    item_name = Column(String(150), nullable=False)
    category = Column(Enum(EWasteCategory), default=EWasteCategory.COMPUTING, nullable=False)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    serial_number = Column(String(100), nullable=True)
    estimated_weight_kg = Column(Float, default=1.0)
    hazardous_substances = Column(String(150), nullable=True)
    reason_for_condemnation = Column(Text, nullable=False)
    status = Column(Enum(EWasteStatus), default=EWasteStatus.IDENTIFIED, nullable=False)

    approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approval_notes = Column(Text, nullable=True)
    approval_date = Column(DateTime, nullable=True)

    recycler_name = Column(String(150), nullable=True)
    recycler_license_no = Column(String(100), nullable=True)
    gate_pass_number = Column(String(50), nullable=True)
    salvage_value = Column(Float, default=0.0)
    certificate_url = Column(String(255), nullable=True)
    disposal_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    recommended_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    recommended_date = Column(DateTime, nullable=True)
    damage_details = Column(Text, nullable=True)
    condition_at_recommendation = Column(String(80), nullable=True)
    photo_url = Column(String(255), nullable=True)
    store_reviewed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    store_review_notes = Column(Text, nullable=True)
    store_reviewed_at = Column(DateTime, nullable=True)
    requires_principal_approval = Column(Boolean, default=True)
    forwarded_to_principal_at = Column(DateTime, nullable=True)
    original_cost = Column(Float, nullable=True)
    purchase_date_str = Column(String(50), nullable=True)
    disposal_method = Column(String(120), nullable=True)
    responsible_person = Column(String(150), nullable=True)

    asset = relationship("Asset", backref="ewaste_record")
    laboratory = relationship("Laboratory")
    approved_by = relationship("User", foreign_keys=[approved_by_id])
    recommended_by = relationship("User", foreign_keys=[recommended_by_id])
    store_reviewed_by = relationship("User", foreign_keys=[store_reviewed_by_id])

class BulkInventory(Base):
    __tablename__ = "bulk_inventory"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    category = Column(String(80), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    total_quantity = Column(Integer, nullable=False, default=0)
    working_quantity = Column(Integer, nullable=False, default=0)
    damaged_quantity = Column(Integer, nullable=False, default=0)
    missing_quantity = Column(Integer, nullable=False, default=0)
    under_repair_quantity = Column(Integer, nullable=False, default=0)
    min_threshold = Column(Integer, nullable=False, default=5)
    tracking_type = Column(String(50), default="Bulk Item", nullable=False)  # Bulk Item, Consumable
    qr_code = Column(String(255), unique=True, index=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        CheckConstraint('total_quantity >= 0', name='check_total_non_negative'),
        CheckConstraint('working_quantity >= 0', name='check_working_non_negative'),
        CheckConstraint('damaged_quantity >= 0', name='check_damaged_non_negative'),
        CheckConstraint('missing_quantity >= 0', name='check_missing_non_negative'),
        CheckConstraint('under_repair_quantity >= 0', name='check_repair_non_negative'),
        CheckConstraint('working_quantity + damaged_quantity + missing_quantity + under_repair_quantity = total_quantity', name='check_quantities_sum_equal_total'),
    )

    laboratory = relationship("Laboratory", back_populates="bulk_items")
    history = relationship("InventoryHistory", back_populates="bulk_item", cascade="all, delete-orphan")
    fault_reports = relationship("FaultReport", back_populates="bulk_item")

class InventoryHistory(Base):
    __tablename__ = "inventory_history"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=True)
    bulk_id = Column(Integer, ForeignKey("bulk_inventory.id", ondelete="CASCADE"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(80), nullable=False)  # Status Change, Edit, Retirement, Relocation
    previous_status = Column(String(80), nullable=True)
    new_status = Column(String(80), nullable=True)
    quantity_changed = Column(Integer, nullable=True)
    reason = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    asset = relationship("Asset", back_populates="history")
    bulk_item = relationship("BulkInventory", back_populates="history")
    user = relationship("User")

class FaultReport(Base):
    __tablename__ = "fault_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_number = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(150), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    bulk_id = Column(Integer, ForeignKey("bulk_inventory.id"), nullable=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    reported_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    fault_category = Column(String(80), nullable=False)
    priority = Column(Enum(FaultPriority), default=FaultPriority.MEDIUM, nullable=False)
    description = Column(Text, nullable=False)
    photo_url = Column(String(255), nullable=True)
    is_safety_hazard = Column(Boolean, default=False, nullable=False)
    safety_warning = Column(Text, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    
    # AI Assistance attributes
    ai_suggested_category = Column(String(80), nullable=True)
    ai_suggested_priority = Column(String(50), nullable=True)
    ai_confidence = Column(Float, nullable=True)

    status = Column(Enum(FaultStatus), default=FaultStatus.REPORTED, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Extended Condition & Warranty/Service Provider Workflow
    condition_reported = Column(String(80), nullable=True)
    warranty_verified = Column(Boolean, default=False)
    warranty_covered = Column(Boolean, nullable=True)
    warranty_verification_notes = Column(Text, nullable=True)
    service_provider_name = Column(String(150), nullable=True)
    service_provider_contact = Column(String(150), nullable=True)
    repair_quotation_ref = Column(String(100), nullable=True)
    estimated_repair_cost = Column(Float, nullable=True)
    estimated_repair_days = Column(Integer, nullable=True)
    repair_workflow_stage = Column(String(80), nullable=True)  # Reported, Under Review, Warranty Verification, Warranty Service Requested, Repair Approval Pending, Under Repair, Repair Completed, Beyond Repair
    repair_warranty_info = Column(String(150), nullable=True)
    service_report_url = Column(String(255), nullable=True)
    defect_occurrence_number = Column(Integer, nullable=True)
    auto_warranty_status = Column(String(80), nullable=True)
    supplier_email_draft = Column(Text, nullable=True)
    auto_ewaste_triggered = Column(Boolean, default=False)

    asset = relationship("Asset", back_populates="fault_reports")
    bulk_item = relationship("BulkInventory", back_populates="fault_reports")
    laboratory = relationship("Laboratory")
    reported_by = relationship("User", foreign_keys=[reported_by_id], back_populates="reported_faults")
    repair_job = relationship("RepairJob", back_populates="fault_report", uselist=False, cascade="all, delete-orphan")
    status_history = relationship("FaultStatusHistory", back_populates="fault_report", cascade="all, delete-orphan")

class RepairJob(Base):
    __tablename__ = "repair_jobs"

    id = Column(Integer, primary_key=True, index=True)
    fault_id = Column(Integer, ForeignKey("fault_reports.id"), unique=True, nullable=False)
    technician_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    assigned_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    status = Column(Enum(FaultStatus), default=FaultStatus.ASSIGNED, nullable=False)
    due_date = Column(DateTime, nullable=True)
    assignment_notes = Column(Text, nullable=True)
    
    diagnosis = Column(Text, nullable=True)
    troubleshooting_steps = Column(Text, nullable=True)
    work_performed = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    parts_requested = Column(Text, nullable=True)
    repair_cost = Column(Float, default=0.0)
    completion_time = Column(DateTime, nullable=True)
    replacement_recommended = Column(Boolean, default=False)
    unable_to_repair_reason = Column(Text, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    
    is_verified = Column(Boolean, default=False)
    verified_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    verified_at = Column(DateTime, nullable=True)
    verification_notes = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    fault_report = relationship("FaultReport", back_populates="repair_job")
    technician = relationship("User", foreign_keys=[technician_id], back_populates="assigned_repairs")
    assigned_by = relationship("User", foreign_keys=[assigned_by_id])
    verified_by = relationship("User", foreign_keys=[verified_by_id])
    parts_used = relationship("RepairPartItem", back_populates="repair_job", cascade="all, delete-orphan")

class FaultStatusHistory(Base):
    __tablename__ = "fault_status_history"

    id = Column(Integer, primary_key=True, index=True)
    fault_id = Column(Integer, ForeignKey("fault_reports.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    previous_status = Column(String(80), nullable=True)
    new_status = Column(String(80), nullable=False)
    action = Column(String(80), nullable=True)
    reason = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    fault_report = relationship("FaultReport", back_populates="status_history")
    user = relationship("User")

class RepairPartItem(Base):
    __tablename__ = "repair_parts_used"

    id = Column(Integer, primary_key=True, index=True)
    repair_id = Column(Integer, ForeignKey("repair_jobs.id", ondelete="CASCADE"), nullable=False)
    part_name = Column(String(150), nullable=False)
    part_number = Column(String(100), nullable=True)
    quantity = Column(Integer, default=1, nullable=False)
    unit_cost = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    repair_job = relationship("RepairJob", back_populates="parts_used")

class TransferRequest(Base):
    __tablename__ = "transfer_requests"

    id = Column(Integer, primary_key=True, index=True)
    request_number = Column(String(50), unique=True, index=True, nullable=False)
    source_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    destination_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    bulk_id = Column(Integer, ForeignKey("bulk_inventory.id"), nullable=True)
    quantity = Column(Integer, default=1, nullable=False)
    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    reason = Column(Text, nullable=False)
    priority = Column(String(50), default="Normal", nullable=False)
    notes = Column(Text, nullable=True)
    
    status = Column(Enum(TransferStatus), default=TransferStatus.PENDING_APPROVAL, nullable=False)
    
    requires_hod_approval = Column(Boolean, default=True)
    hod_approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    hod_approval_status = Column(String(50), default="Pending")  # Pending, Approved, Rejected
    hod_remarks = Column(Text, nullable=True)
    
    requires_principal_approval = Column(Boolean, default=False)
    principal_approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    principal_approval_status = Column(String(50), default="Pending")
    principal_remarks = Column(Text, nullable=True)
    
    dispatched_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    dispatched_at = Column(DateTime, nullable=True)
    dispatch_notes = Column(Text, nullable=True)

    received_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    received_at = Column(DateTime, nullable=True)
    receipt_condition = Column(String(80), nullable=True) # Good, Damaged, Discrepancy
    receipt_discrepancy_notes = Column(Text, nullable=True)
    
    rejection_reason = Column(Text, nullable=True)
    cancellation_reason = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    source_lab = relationship("Laboratory", foreign_keys=[source_lab_id])
    destination_lab = relationship("Laboratory", foreign_keys=[destination_lab_id])
    asset = relationship("Asset")
    bulk_item = relationship("BulkInventory")
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    hod_approver = relationship("User", foreign_keys=[hod_approved_by_id])
    principal_approver = relationship("User", foreign_keys=[principal_approved_by_id])
    dispatched_by = relationship("User", foreign_keys=[dispatched_by_id])
    received_by = relationship("User", foreign_keys=[received_by_id])

    approval_decisions = relationship("TransferApprovalDecision", back_populates="transfer", cascade="all, delete-orphan")
    status_history = relationship("TransferStatusHistory", back_populates="transfer", cascade="all, delete-orphan")

class TransferApprovalDecision(Base):
    __tablename__ = "transfer_approval_decisions"

    id = Column(Integer, primary_key=True, index=True)
    transfer_id = Column(Integer, ForeignKey("transfer_requests.id", ondelete="CASCADE"), nullable=False)
    approver_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role_at_approval = Column(String(50), nullable=False)
    stage = Column(String(80), nullable=False)
    decision = Column(String(50), nullable=False) # Approved, Rejected, More Info Requested
    comments = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    transfer = relationship("TransferRequest", back_populates="approval_decisions")
    approver = relationship("User")

class TransferStatusHistory(Base):
    __tablename__ = "transfer_status_history"

    id = Column(Integer, primary_key=True, index=True)
    transfer_id = Column(Integer, ForeignKey("transfer_requests.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    previous_status = Column(String(80), nullable=True)
    new_status = Column(String(80), nullable=False)
    action = Column(String(80), nullable=True)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    transfer = relationship("TransferRequest", back_populates="status_history")
    user = relationship("User")

class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"

    id = Column(Integer, primary_key=True, index=True)
    request_number = Column(String(50), unique=True, index=True, nullable=False)
    request_type = Column(Enum(PurchaseRequestType), default=PurchaseRequestType.NEW_PURCHASE, nullable=False)
    item_name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(80), nullable=False)
    lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    unit = Column(String(50), default="Units", nullable=False)
    estimated_unit_cost = Column(Float, nullable=True)
    estimated_total_cost = Column(Float, nullable=True)
    estimated_cost = Column(Float, nullable=True)  # Backward compatibility
    justification = Column(Text, nullable=False)
    
    linked_fault_id = Column(Integer, ForeignKey("fault_reports.id"), nullable=True)
    linked_asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    supplier_name = Column(String(150), nullable=True)
    supplier_contact = Column(String(150), nullable=True)
    quotation_ref = Column(String(100), nullable=True)
    attachment_url = Column(String(255), nullable=True)

    status = Column(Enum(PurchaseStatus), default=PurchaseStatus.PENDING_APPROVAL, nullable=False)
    
    hod_approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    hod_approval_status = Column(String(50), default="Pending")
    hod_remarks = Column(Text, nullable=True)
    
    principal_approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    principal_approval_status = Column(String(50), default="Pending")
    principal_remarks = Column(Text, nullable=True)

    rejection_reason = Column(Text, nullable=True)
    more_info_notes = Column(Text, nullable=True)

    # Order Details
    po_number = Column(String(100), nullable=True)
    ordered_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    ordered_at = Column(DateTime, nullable=True)
    ordered_cost = Column(Float, nullable=True)
    expected_delivery_date = Column(DateTime, nullable=True)
    order_notes = Column(Text, nullable=True)

    # Receiving stats
    quantity_received = Column(Integer, default=0, nullable=False)
    quantity_outstanding = Column(Integer, default=1, nullable=False)

    # Backward compatibility
    procured_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    procured_at = Column(DateTime, nullable=True)

    # Extended Supplier Delivery & Commissioning Tracking
    funding_proposal_id = Column(Integer, nullable=True)
    delivery_status = Column(String(80), nullable=True)  # Purchase Approval Pending, Approved for Purchase, Order Placed, Supplier Processing, Dispatched by Supplier, In Transit, Out for Delivery, Delivered to Institution, Partially Received, Awaiting Inspection, Inspection Completed, Installation Pending, Installed, Assigned to Laboratory
    supplier_dispatch_date = Column(String(50), nullable=True)
    tracking_number = Column(String(120), nullable=True)
    tracking_url = Column(String(255), nullable=True)
    courier_details = Column(String(200), nullable=True)
    actual_arrival_date = Column(DateTime, nullable=True)
    inspection_status = Column(String(80), nullable=True)
    installation_status = Column(String(80), nullable=True)
    warranty_duration = Column(String(80), nullable=True)
    guarantee_duration = Column(String(80), nullable=True)
    specifications = Column(Text, nullable=True)
    is_high_value = Column(Boolean, default=False)
    purchase_report_snapshot = Column(Text, nullable=True)
    invoice_number = Column(String(100), nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    laboratory = relationship("Laboratory")
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    hod_approver = relationship("User", foreign_keys=[hod_approved_by_id])
    principal_approver = relationship("User", foreign_keys=[principal_approved_by_id])
    ordered_by = relationship("User", foreign_keys=[ordered_by_id])
    linked_fault = relationship("FaultReport", foreign_keys=[linked_fault_id])
    linked_asset = relationship("Asset", foreign_keys=[linked_asset_id])

    approval_decisions = relationship("PurchaseApprovalDecision", back_populates="purchase", cascade="all, delete-orphan")
    goods_receipts = relationship("GoodsReceiptRecord", back_populates="purchase", cascade="all, delete-orphan")
    status_history = relationship("PurchaseStatusHistory", back_populates="purchase", cascade="all, delete-orphan")

class PurchaseApprovalDecision(Base):
    __tablename__ = "purchase_approval_decisions"

    id = Column(Integer, primary_key=True, index=True)
    purchase_id = Column(Integer, ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False)
    approver_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role_at_approval = Column(String(50), nullable=False)
    stage = Column(String(80), nullable=False)
    decision = Column(String(50), nullable=False) # Approved, Rejected, More Info Requested
    comments = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    purchase = relationship("PurchaseRequest", back_populates="approval_decisions")
    approver = relationship("User")

class GoodsReceiptRecord(Base):
    __tablename__ = "goods_receipt_records"

    id = Column(Integer, primary_key=True, index=True)
    purchase_id = Column(Integer, ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False)
    received_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    quantity_received = Column(Integer, default=1, nullable=False)
    condition_received = Column(String(80), default="Satisfactory / Working", nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    purchase = relationship("PurchaseRequest", back_populates="goods_receipts")
    received_by = relationship("User")

class PurchaseStatusHistory(Base):
    __tablename__ = "purchase_status_history"

    id = Column(Integer, primary_key=True, index=True)
    purchase_id = Column(Integer, ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    previous_status = Column(String(80), nullable=True)
    new_status = Column(String(80), nullable=False)
    action = Column(String(80), nullable=True)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    purchase = relationship("PurchaseRequest", back_populates="status_history")
    user = relationship("User")

class StockMovementLedger(Base):
    __tablename__ = "stock_movement_ledger"

    id = Column(Integer, primary_key=True, index=True)
    item_type = Column(String(50), nullable=False)  # "Asset" or "Bulk"
    item_id = Column(Integer, nullable=False)
    item_name = Column(String(150), nullable=False)
    from_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)
    to_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)
    quantity = Column(Integer, default=1, nullable=False)
    reference_type = Column(String(80), nullable=False)  # "Transfer", "Procurement", "Adjustment", "Fault"
    reference_id = Column(String(80), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    notes = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    from_lab = relationship("Laboratory", foreign_keys=[from_lab_id])
    to_lab = relationship("Laboratory", foreign_keys=[to_lab_id])
    user = relationship("User")

class TimetableSlot(Base):
    __tablename__ = "timetable_slots"

    id = Column(Integer, primary_key=True, index=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    day_of_week = Column(String(20), nullable=False)  # Monday, Tuesday, etc.
    start_time = Column(String(10), nullable=False)    # "09:00"
    end_time = Column(String(10), nullable=False)      # "11:00"
    subject = Column(String(150), nullable=False)
    batch_or_class = Column(String(100), nullable=False) # "AIDS 3rd Year - Batch A"
    instructor_name = Column(String(100), nullable=False)
    is_maintenance = Column(Boolean, default=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    laboratory = relationship("Laboratory", back_populates="timetable_slots")

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Specific user or role-wide
    role = Column(USER_ROLE_DB_ENUM, nullable=True)                     # If role-wide broadcast
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    link = Column(String(255), nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

user     = relationship("User")

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_email = Column(String(120), nullable=True)
    action = Column(String(100), nullable=False)
    entity_type = Column(String(80), nullable=False)
    entity_id = Column(String(80), nullable=True)
    asset_code = Column(String(100), nullable=True)
    lab_name = Column(String(150), nullable=True)
    department_name = Column(String(150), nullable=True)
    details = Column(Text, nullable=True)
    ip_address = Column(String(50), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)


class ExchangeType(str, enum.Enum):
    INTERNAL = "INTERNAL"
    EXTERNAL = "EXTERNAL"


class ExchangeStatus(str, enum.Enum):
    NEW_REQUEST = "New Request"
    UNDER_HOD_REVIEW = "Under HOD Review"
    FORWARDED_TO_PRINCIPAL = "Forwarded to Principal"
    PENDING_PRINCIPAL_APPROVAL = "Pending Principal Approval"
    ADDITIONAL_INFO_REQUIRED = "Additional Information Required"
    APPROVED_BY_PRINCIPAL = "Approved by Principal"
    REJECTED_BY_PRINCIPAL = "Rejected by Principal"
    REJECTED_BY_HOD = "Rejected by HOD"
    FORWARDED_TO_LAB_INSTRUCTOR = "Forwarded to Lab Instructor"
    INSTRUCTOR_CONFIRMATION_PENDING = "Instructor Confirmation Pending"
    EXCHANGE_CONFIRMED = "Exchange Confirmed"
    EXCHANGE_IN_PROGRESS = "Exchange In Progress"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class LabExchangeRequest(Base):
    __tablename__ = "lab_exchange_requests"

    id = Column(Integer, primary_key=True, index=True)
    request_number = Column(String(50), unique=True, index=True, nullable=False)
    exchange_type = Column(Enum(ExchangeType), nullable=False)

    # Sender / External vs Internal Origin
    sender_hod_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    sender_hod_name = Column(String(150), nullable=False)

    # Internal Exchange Fields
    sending_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)
    receiving_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)
    receiving_hod_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    receiving_hod_decision = Column(String(50), default="Pending")  # Pending, Accepted, Rejected, Clarification Requested
    receiving_hod_remarks = Column(Text, nullable=True)
    requires_principal_approval = Column(Boolean, default=False)

    # External Exchange Fields
    external_institution_name = Column(String(200), nullable=True)
    external_department_or_lab = Column(String(200), nullable=True)
    external_hod_name = Column(String(150), nullable=True)
    external_contact_info = Column(String(200), nullable=True)
    our_hod_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    purpose = Column(Text, nullable=True)
    origin_scope = Column(String(80), nullable=True)  # Within Same Lab/Dept, Other Dept Within College, External Institution

    # Equipment & Request Details
    equipment_name = Column(String(200), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    reason = Column(Text, nullable=False)
    additional_message = Column(Text, nullable=True)
    required_date = Column(String(50), nullable=False)

    # Status Tracking
    status = Column(Enum(ExchangeStatus), default=ExchangeStatus.NEW_REQUEST, nullable=False)

    # Principal Forwarding & Decision
    forwarded_to_principal_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    forwarded_to_principal_at = Column(DateTime, nullable=True)
    hod_recommendation = Column(Text, nullable=True)

    principal_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    principal_decision = Column(String(50), default="Pending")  # Pending, Approved, Rejected, Additional Info Required
    principal_decision_message = Column(Text, nullable=True)
    principal_decided_at = Column(DateTime, nullable=True)
    decision_communicated_at = Column(DateTime, nullable=True)

    # Lab Instructor Forwarding & Execution
    assigned_instructor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    forwarded_to_instructor_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    forwarded_to_instructor_at = Column(DateTime, nullable=True)
    hod_instructions = Column(Text, nullable=True)

    instructor_availability = Column(String(50), default="Pending")  # Pending, Available, Unavailable
    instructor_notes = Column(Text, nullable=True)
    instructor_confirmed_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    rejection_reason = Column(Text, nullable=True)
    cancellation_reason = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    sender_hod = relationship("User", foreign_keys=[sender_hod_id])
    receiving_hod = relationship("User", foreign_keys=[receiving_hod_id])
    our_hod = relationship("User", foreign_keys=[our_hod_id])
    forwarded_to_principal_by = relationship("User", foreign_keys=[forwarded_to_principal_by_id])
    principal = relationship("User", foreign_keys=[principal_id])
    assigned_instructor = relationship("User", foreign_keys=[assigned_instructor_id])
    forwarded_to_instructor_by = relationship("User", foreign_keys=[forwarded_to_instructor_by_id])
    sending_lab = relationship("Laboratory", foreign_keys=[sending_lab_id])
    receiving_lab = relationship("Laboratory", foreign_keys=[receiving_lab_id])

    messages = relationship("ExchangeMessage", back_populates="exchange", cascade="all, delete-orphan")
    status_history = relationship("ExchangeStatusHistory", back_populates="exchange", cascade="all, delete-orphan")


class ExchangeMessage(Base):
    __tablename__ = "lab_exchange_messages"

    id = Column(Integer, primary_key=True, index=True)
    exchange_id = Column(Integer, ForeignKey("lab_exchange_requests.id", ondelete="CASCADE"), nullable=False)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    sender_name = Column(String(150), nullable=False)
    sender_role = Column(String(50), nullable=False)
    recipient_role = Column(String(50), nullable=True)
    action_tag = Column(String(80), nullable=True)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    exchange = relationship("LabExchangeRequest", back_populates="messages")
    sender = relationship("User")


class ExchangeStatusHistory(Base):
    __tablename__ = "lab_exchange_status_history"

    id = Column(Integer, primary_key=True, index=True)
    exchange_id = Column(Integer, ForeignKey("lab_exchange_requests.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_name = Column(String(150), nullable=True)
    user_role = Column(String(50), nullable=True)
    previous_status = Column(String(80), nullable=True)
    new_status = Column(String(80), nullable=False)
    action = Column(String(120), nullable=False)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    exchange = relationship("LabExchangeRequest", back_populates="status_history")
    user = relationship("User")


# ==============================================================================
# EQUIPMENT DOCUMENTS, COST COMPARISONS, FUNDING PROPOSALS & TRACKING
# ==============================================================================
class EquipmentDocument(Base):
    __tablename__ = "equipment_documents"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    document_type = Column(String(80), nullable=False)  # Purchase Invoice, Warranty Certificate, Guarantee Certificate, Supplier Quotation, Repair Estimate, Service Report, Maintenance Record, Replacement Document, Approval Document, Equipment Photograph
    title = Column(String(150), nullable=False)
    file_url = Column(String(255), nullable=False)
    notes = Column(Text, nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    asset = relationship("Asset", back_populates="documents")
    uploaded_by = relationship("User")


class RepairPurchaseComparison(Base):
    __tablename__ = "repair_vs_purchase_comparisons"

    id = Column(Integer, primary_key=True, index=True)
    comparison_number = Column(String(50), unique=True, index=True, nullable=False)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    fault_id = Column(Integer, ForeignKey("fault_reports.id"), nullable=True)
    prepared_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # A. Repair Cost Evaluation
    current_condition = Column(String(80), nullable=True)
    original_purchase_price = Column(Float, nullable=True)
    purchase_date_str = Column(String(50), nullable=True)
    equipment_age_str = Column(String(80), nullable=True)
    warranty_status_str = Column(String(120), nullable=True)
    previous_repair_expenses = Column(Float, default=0.0)
    current_repair_quotation = Column(Float, default=0.0)
    spare_parts_cost = Column(Float, default=0.0)
    service_charges = Column(Float, default=0.0)
    transport_charges = Column(Float, default=0.0)
    total_repair_cost = Column(Float, default=0.0)
    estimated_repair_days = Column(Integer, nullable=True)
    expected_usable_life_repair = Column(String(80), nullable=True)
    repair_warranty = Column(String(80), nullable=True)
    repair_notes = Column(Text, nullable=True)

    # B. New Equipment Purchase Evaluation
    new_equipment_name = Column(String(200), nullable=False)
    new_brand_model = Column(String(150), nullable=True)
    new_supplier_name = Column(String(150), nullable=True)
    new_supplier_contact = Column(String(150), nullable=True)
    new_quotation_amount = Column(Float, default=0.0)
    new_additional_costs = Column(Float, default=0.0)
    new_installation_cost = Column(Float, default=0.0)
    total_new_cost = Column(Float, default=0.0)
    expected_delivery_days = Column(Integer, nullable=True)
    new_warranty_duration = Column(String(80), nullable=True)
    new_guarantee_duration = Column(String(80), nullable=True)
    new_specs = Column(Text, nullable=True)
    new_benefits = Column(Text, nullable=True)
    expected_usable_life_new = Column(String(80), nullable=True)
    new_quotes_json = Column(Text, nullable=True)  # Optional JSON array of additional supplier quotes
    quotation_doc_url = Column(String(255), nullable=True)

    # C & D. Comparison & Recommendation
    cost_difference = Column(Float, default=0.0)
    recommended_option = Column(String(80), nullable=False)  # Repair Existing Equipment, Purchase New Equipment, Replace Existing Equipment, Further Inspection Required
    reason_for_recommendation = Column(Text, nullable=False)
    technical_justification = Column(Text, nullable=True)
    financial_justification = Column(Text, nullable=True)
    risk_of_continued_repair = Column(Text, nullable=True)
    benefits_of_new = Column(Text, nullable=True)
    supporting_doc_url = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    asset = relationship("Asset")
    fault = relationship("FaultReport")
    prepared_by = relationship("User")


class FundingProposal(Base):
    __tablename__ = "funding_proposals"

    id = Column(Integer, primary_key=True, index=True)
    proposal_number = Column(String(50), unique=True, index=True, nullable=False)
    comparison_id = Column(Integer, ForeignKey("repair_vs_purchase_comparisons.id"), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    fault_id = Column(Integer, ForeignKey("fault_reports.id"), nullable=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)
    prepared_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    equipment_name = Column(String(200), nullable=False)
    reason = Column(Text, nullable=False)
    existing_condition = Column(String(80), nullable=True)
    original_purchase_info = Column(Text, nullable=True)
    supplier_manufacturer_info = Column(Text, nullable=True)
    warranty_guarantee_status = Column(String(150), nullable=True)
    repair_cost_estimate = Column(Float, nullable=True)
    new_purchase_estimate = Column(Float, nullable=True)
    recommended_option = Column(String(80), nullable=False)
    amount_requested = Column(Float, nullable=False)
    store_recommendation = Column(Text, nullable=False)
    hod_comments = Column(Text, nullable=True)
    supporting_doc_url = Column(String(255), nullable=True)

    status = Column(String(80), default="Pending Principal Approval", nullable=False)
    principal_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_option = Column(String(80), nullable=True)
    approved_amount = Column(Float, nullable=True)
    principal_remarks = Column(Text, nullable=True)
    decided_at = Column(DateTime, nullable=True)

    executed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actual_expenditure = Column(Float, nullable=True)
    final_invoice_url = Column(String(255), nullable=True)
    execution_notes = Column(Text, nullable=True)
    executed_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    comparison = relationship("RepairPurchaseComparison")
    asset = relationship("Asset")
    fault = relationship("FaultReport")
    laboratory = relationship("Laboratory")
    prepared_by = relationship("User", foreign_keys=[prepared_by_id])
    principal = relationship("User", foreign_keys=[principal_id])
    executed_by = relationship("User", foreign_keys=[executed_by_id])


class EquipmentMovement(Base):
    __tablename__ = "equipment_movements"

    id = Column(Integer, primary_key=True, index=True)
    tracking_id = Column(String(50), unique=True, index=True, nullable=False)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    movement_type = Column(String(80), nullable=False)  # Service Handover, Warranty Service, Paid Repair, Lab Transfer, Supplier Delivery, Store Assignment
    from_location = Column(String(150), nullable=False)
    to_location = Column(String(150), nullable=False)
    from_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)
    to_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)
    responsible_person = Column(String(150), nullable=True)
    handed_over_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    handed_over_by_name = Column(String(150), nullable=True)
    received_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    received_by_name = Column(String(150), nullable=True)

    # Service / Technician Handover Details
    fault_id = Column(Integer, ForeignKey("fault_reports.id"), nullable=True)
    technician_name = Column(String(150), nullable=True)
    service_centre_name = Column(String(150), nullable=True)
    service_contact_person = Column(String(150), nullable=True)
    service_address = Column(Text, nullable=True)
    service_phone = Column(String(50), nullable=True)
    handover_reason = Column(Text, nullable=False)
    fault_description = Column(Text, nullable=True)
    quotation_ref = Column(String(100), nullable=True)
    approval_ref = Column(String(100), nullable=True)
    condition_at_handover = Column(String(80), nullable=True)
    handover_doc_url = Column(String(255), nullable=True)
    handover_notes = Column(Text, nullable=True)

    handover_at = Column(DateTime, default=datetime.utcnow)
    expected_return_date = Column(DateTime, nullable=True)
    original_expected_return_date = Column(DateTime, nullable=True)
    return_date_revision_reason = Column(Text, nullable=True)
    actual_return_at = Column(DateTime, nullable=True)

    service_stage = Column(String(80), default="Handed Over")
    condition_after_return = Column(String(80), nullable=True)
    work_completed = Column(Text, nullable=True)
    actual_repair_cost = Column(Float, nullable=True)
    service_report_url = Column(String(255), nullable=True)
    repair_warranty = Column(String(100), nullable=True)
    is_working_confirmed = Column(Boolean, default=False)
    return_confirmed = Column(Boolean, default=False)
    status = Column(String(80), default="Sent for Repair", nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    asset = relationship("Asset", back_populates="movements")
    from_lab = relationship("Laboratory", foreign_keys=[from_lab_id])
    to_lab = relationship("Laboratory", foreign_keys=[to_lab_id])
    fault = relationship("FaultReport")
    handed_over_by = relationship("User", foreign_keys=[handed_over_by_id])
    received_by = relationship("User", foreign_keys=[received_by_id])
    updates = relationship("EquipmentMovementUpdate", back_populates="movement", cascade="all, delete-orphan")


class EquipmentMovementUpdate(Base):
    __tablename__ = "equipment_movement_updates"

    id = Column(Integer, primary_key=True, index=True)
    movement_id = Column(Integer, ForeignKey("equipment_movements.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_name = Column(String(150), nullable=True)
    stage = Column(String(80), nullable=False)
    notes = Column(Text, nullable=True)
    attachment_url = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    movement = relationship("EquipmentMovement", back_populates="updates")
    user = relationship("User")


class EquipmentAllocationRecord(Base):
    """Individual item-level allocation and return records (e.g., 5 allocated units out of 7 total keyboards)."""
    __tablename__ = "equipment_allocations"

    id = Column(Integer, primary_key=True, index=True)
    allocation_code = Column(String(60), unique=True, index=True, nullable=False)
    equipment_id_code = Column(String(100), index=True, nullable=False)
    equipment_name = Column(String(150), nullable=False)
    bulk_id = Column(Integer, ForeignKey("bulk_inventory.id", ondelete="SET NULL"), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)

    assigned_to_person = Column(String(150), nullable=False)
    assigned_department = Column(String(150), nullable=True)
    assigned_location = Column(String(200), nullable=False)
    allocated_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    returned_date = Column(DateTime, nullable=True)
    condition = Column(String(80), default="Working", nullable=False)
    availability_status = Column(String(50), default="In Use", nullable=False)  # In Use, Returned, Available, E-Waste
    notes = Column(Text, nullable=True)

    allocated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    returned_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    bulk_item = relationship("BulkInventory")
    asset = relationship("Asset")
    laboratory = relationship("Laboratory")
    allocated_by = relationship("User", foreign_keys=[allocated_by_id])
    returned_by = relationship("User", foreign_keys=[returned_by_id])


class ComponentReplacementHistory(Base):
    """Preserves full component exchange history across Computer Sets (e.g., PC-001 mouse swap)."""
    __tablename__ = "component_replacements"

    id = Column(Integer, primary_key=True, index=True)
    computer_set_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    computer_set_code = Column(String(80), index=True, nullable=False)
    component_role = Column(String(80), nullable=False)
    old_component_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    old_component_code = Column(String(100), nullable=False)
    old_component_name = Column(String(150), nullable=True)
    old_component_new_condition = Column(String(80), default="Damaged", nullable=False)
    new_component_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    new_component_code = Column(String(100), nullable=False)
    new_component_name = Column(String(150), nullable=True)
    source_set_code = Column(String(80), nullable=True)
    previous_set_code = Column(String(80), nullable=True)
    new_set_code = Column(String(80), nullable=True)
    replacement_source = Column(String(100), nullable=True)  # Newly Purchased, Existing College Inventory, Transferred from Another Computer Set, Repaired and Returned, Other
    photo_url = Column(String(255), nullable=True)
    approval_notes = Column(Text, nullable=True)
    reason = Column(Text, nullable=False)
    replaced_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    replaced_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    replaced_by = relationship("User", foreign_keys=[replaced_by_id])


class OnlinePriceCheck(Base):
    """Verifiable online marketplace product & INR price checks (never invented estimates)."""
    __tablename__ = "online_price_checks"

    id = Column(Integer, primary_key=True, index=True)
    search_query = Column(String(200), nullable=False)
    product_name = Column(String(220), nullable=False)
    manufacturer = Column(String(120), nullable=True)
    source_platform = Column(String(80), nullable=False)  # Amazon India, Flipkart, Web Search
    price_inr = Column(Float, nullable=True)
    currency = Column(String(10), default="INR", nullable=False)
    product_url = Column(String(500), nullable=False)
    specs_summary = Column(Text, nullable=True)
    warranty_info = Column(String(200), nullable=True)
    is_live_verified = Column(Boolean, default=True, nullable=False)
    linked_asset_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    checked_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    checked_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    checked_by = relationship("User", foreign_keys=[checked_by_id])


class NetworkDeviceSession(Base):
    """Centralized Server Room & Managed Campus Wi-Fi Device Session Registry."""
    __tablename__ = "network_device_sessions"

    id = Column(Integer, primary_key=True, index=True)
    device_code = Column(String(80), unique=True, index=True, nullable=False)  # e.g., NET-PC-01, WIFI-DEV-101
    device_name = Column(String(150), nullable=False)
    device_type = Column(String(60), default="Lab Workstation", nullable=False)  # Lab Workstation, Wi-Fi Client, Access Point, Switch
    connection_type = Column(String(40), default="Ethernet", nullable=False)  # Ethernet, Wi-Fi
    mac_address = Column(String(60), nullable=True)
    ip_address = Column(String(60), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), nullable=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id", ondelete="SET NULL"), nullable=True)
    account_identifier = Column(String(150), nullable=True)  # Roll No / Institutional Email
    account_name = Column(String(150), nullable=True)
    account_role = Column(String(60), default="Student", nullable=False)  # Student, Staff, Guest
    ap_or_switch_name = Column(String(120), nullable=True)  # Managed AP / Firewall host
    is_online = Column(Boolean, default=True, nullable=False)
    bandwidth_mbps = Column(Float, default=0.0, nullable=False)
    duration_minutes = Column(Integer, default=0, nullable=False)
    current_activity = Column(String(200), nullable=True)
    policy_status = Column(String(60), default="Compliant", nullable=False)  # Compliant, Violation Detected, Restricted
    connected_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_seen_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    asset = relationship("Asset")
    laboratory = relationship("Laboratory")


class NetworkPolicyViolation(Base):
    """Firewall / AP Policy Violation Incidents & Exam-Time Network Audits."""
    __tablename__ = "network_policy_violations"

    id = Column(Integer, primary_key=True, index=True)
    incident_code = Column(String(60), unique=True, index=True, nullable=False)
    session_id = Column(Integer, ForeignKey("network_device_sessions.id", ondelete="SET NULL"), nullable=True)
    device_code = Column(String(80), nullable=False)
    device_name = Column(String(150), nullable=False)
    ip_address = Column(String(60), nullable=True)
    account_identifier = Column(String(150), nullable=True)
    account_name = Column(String(150), nullable=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id", ondelete="SET NULL"), nullable=True)
    violation_category = Column(String(100), nullable=False)  # Restricted Gaming, Prohibited Streaming, Exam Policy Breach, Unauthorized Access
    detected_service_or_domain = Column(String(200), nullable=False)
    severity = Column(String(40), default="High", nullable=False)  # Low, Medium, High, Critical
    exam_mode_active = Column(Boolean, default=False, nullable=False)
    bandwidth_mbps = Column(Float, nullable=True)
    investigation_status = Column(String(60), default="Open Alert", nullable=False)  # Open Alert, Under Investigation, Resolved, Escalated
    investigation_notes = Column(Text, nullable=True)
    investigated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    detected_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    # AI-assisted evidence & scoring (advisory only, never auto-punitive)
    source_of_evidence = Column(String(120), default="Network Policy Log", nullable=True)
    detection_reason = Column(Text, nullable=True)
    is_verified_event = Column(Boolean, default=False, nullable=False)
    ai_confidence = Column(Float, nullable=True)
    ai_explanation = Column(Text, nullable=True)
    network_mode_at_event = Column(String(50), default="NORMAL_LAB", nullable=True)
    resolution_decision = Column(String(100), nullable=True)

    investigated_by = relationship("User", foreign_keys=[investigated_by_id])
    laboratory = relationship("Laboratory")


class NetworkPolicyConfig(Base):
    """Managed College Network & Examination Restriction Policy State."""
    __tablename__ = "network_policy_configs"

    id = Column(Integer, primary_key=True, index=True)
    exam_mode_enabled = Column(Boolean, default=False, nullable=False)
    exam_session_name = Column(String(150), nullable=True)
    blocked_categories_json = Column(Text, nullable=False)  # JSON list of categories
    firewall_source_note = Column(String(255), default="Managed College AP & Firewall Log Integration", nullable=False)
    updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class MonitoringAgent(Base):
    """Authorized endpoint monitoring agent credentials (hashed token only, never plaintext)."""
    __tablename__ = "monitoring_agents"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"), unique=True, index=True, nullable=False)
    device_code = Column(String(80), unique=True, index=True, nullable=False)
    token_hash = Column(String(255), nullable=False)
    hostname = Column(String(150), nullable=True)
    mac_address = Column(String(60), nullable=True)
    agent_version = Column(String(40), default="1.0.0", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    registered_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    last_heartbeat_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    asset = relationship("Asset")
    registered_by = relationship("User")


class ComputerHeartbeat(Base):
    """Heartbeat logs received from authorized monitoring agents, SNMP, or clearly labeled demo source."""
    __tablename__ = "computer_heartbeats"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey("monitoring_agents.id", ondelete="SET NULL"), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"), index=True, nullable=False)
    ip_address = Column(String(60), nullable=True)
    connection_state = Column(String(50), default="Connected", nullable=False)
    logged_in_user_id = Column(String(150), nullable=True)
    identity_verified = Column(Boolean, default=False, nullable=False)
    source = Column(String(40), default="agent", nullable=False)  # agent, snmp, demo
    received_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)

    agent = relationship("MonitoringAgent")
    asset = relationship("Asset")


class NetworkAuthenticationSession(Base):
    """Verified or unverified user-to-computer network session history (defaults to 'Unknown User')."""
    __tablename__ = "network_auth_sessions"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="SET NULL"), index=True, nullable=True)
    device_code = Column(String(80), index=True, nullable=False)
    user_identifier = Column(String(150), default="Unknown User", nullable=False)
    user_name = Column(String(150), default="Unknown User", nullable=False)
    role_label = Column(String(60), default="Unknown", nullable=False)
    auth_source = Column(String(60), default="Demo", nullable=False)  # RADIUS, Active Directory, OS-Agent, Demo
    auth_status = Column(String(60), default="Connected", nullable=False)
    lab_id = Column(Integer, ForeignKey("laboratories.id", ondelete="SET NULL"), nullable=True)
    login_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    logout_at = Column(DateTime, nullable=True)
    bytes_sent = Column(Float, default=0.0, nullable=False)
    bytes_received = Column(Float, default=0.0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    asset = relationship("Asset")
    laboratory = relationship("Laboratory")


class NetworkModePolicy(Base):
    """Per-laboratory 3-mode network policy (Normal Lab, Examination, Restricted/Offline)."""
    __tablename__ = "network_mode_policies"

    id = Column(Integer, primary_key=True, index=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id", ondelete="CASCADE"), unique=True, index=True, nullable=True)
    mode = Column(String(40), default="NORMAL_LAB", nullable=False)  # NORMAL_LAB, EXAMINATION, RESTRICTED_OFFLINE
    session_name = Column(String(150), default="Regular Academic Lab Schedule", nullable=False)
    exam_start_at = Column(DateTime, nullable=True)
    exam_end_at = Column(DateTime, nullable=True)
    allowed_services_json = Column(Text, default='["Educational Websites", "College Email", "Programming Docs"]', nullable=False)
    blocked_categories_json = Column(Text, default='["Gaming", "Streaming", "Social Media", "Unauthorized VPN"]', nullable=False)
    heartbeat_interval_sec = Column(Integer, default=30, nullable=False)
    offline_threshold_sec = Column(Integer, default=120, nullable=False)
    adapter_mode = Column(String(40), default="demonstration", nullable=False)  # demonstration, read_only, live_enforced
    enforcement_status = Column(String(80), default="Simulated (Demo Mode â€” Not Enforced on Firewall)", nullable=False)
    last_error = Column(Text, nullable=True)
    updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    laboratory = relationship("Laboratory")
    updated_by = relationship("User")


class NetworkAuditLog(Base):
    """Append-oriented audit history for all network administration and enforcement actions."""
    __tablename__ = "network_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_email = Column(String(150), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    target_type = Column(String(80), nullable=False)
    target_id = Column(String(100), nullable=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id", ondelete="SET NULL"), nullable=True)
    previous_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    result = Column(String(60), default="Success", nullable=False)
    source_of_event = Column(String(100), default="Web Dashboard", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)

    user = relationship("User")
    laboratory = relationship("Laboratory")


class ComponentEventLog(Base):
    """Complete immutable lifecycle history for individual Computer Set components."""
    __tablename__ = "component_event_logs"

    id = Column(Integer, primary_key=True, index=True)
    component_id = Column(Integer, ForeignKey("assets.id", ondelete="CASCADE"), index=True, nullable=False)
    component_code = Column(String(100), index=True, nullable=False)
    event_type = Column(String(80), nullable=False)  # Created, Assigned, Removed, Transferred, Damaged, Repaired, Replaced
    from_set_code = Column(String(80), nullable=True)
    to_set_code = Column(String(80), nullable=True)
    condition_before = Column(String(80), nullable=True)
    condition_after = Column(String(80), nullable=True)
    acquisition_source = Column(String(100), nullable=True)
    reason = Column(Text, nullable=True)
    repair_cost = Column(Float, nullable=True)
    photo_url = Column(String(255), nullable=True)
    performed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)

    component = relationship("Asset", foreign_keys=[component_id])
    performed_by = relationship("User")


class LabCapacityHistory(Base):
    """Audit trail for Lab Equipment Capacity and Student Seating Capacity edits."""
    __tablename__ = "lab_capacity_history"

    id = Column(Integer, primary_key=True, index=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id", ondelete="CASCADE"), index=True, nullable=False)
    capacity_kind = Column(String(40), nullable=False)  # EQUIPMENT, SEATING
    action = Column(String(100), nullable=False)
    previous_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    reason = Column(Text, nullable=True)
    changed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    result = Column(String(60), default="Success", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)

    laboratory = relationship("Laboratory")
    changed_by = relationship("User")


class LabEquipmentItemCapacity(Base):
    """Per-equipment-type capacity tracker for a laboratory (e.g., Computers, Chairs, Fans, ACs)."""
    __tablename__ = "lab_equipment_item_capacities"

    id = Column(Integer, primary_key=True, index=True)
    lab_id = Column(Integer, ForeignKey("laboratories.id", ondelete="CASCADE"), index=True, nullable=False)
    equipment_name = Column(String(150), nullable=False)
    category = Column(String(100), default="IT and Computing Assets", nullable=False)
    max_count = Column(Integer, default=0, nullable=False)
    used_count = Column(Integer, default=0, nullable=False)
    location_place = Column(String(200), nullable=True)  # e.g., Row 1-4, Left Wall
    condition_type = Column(String(60), default="New", nullable=False)  # New, Old, Mixed, Working, Needs Maintenance
    notes = Column(Text, nullable=True)
    updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    laboratory = relationship("Laboratory")
    updated_by = relationship("User")


class LabEquipmentTransfer(Base):
    """
    Strict state-machine Internal & External Lab Equipment Exchange Management.
    - INTERNAL (same dept): Instructor -> Req HOD -> Recv Instructor -> Recv HOD -> Handover & Receipt -> COMPLETED (NO Principal!)
    - EXTERNAL (diff dept): Instructor -> Req HOD -> Recv HOD -> Principal (Mandatory!) -> Recv Instructor -> Handover & Receipt -> COMPLETED
    """
    __tablename__ = "lab_equipment_transfers"

    id = Column(Integer, primary_key=True, index=True)
    transfer_code = Column(String(60), unique=True, index=True, nullable=False)
    transfer_type = Column(String(20), index=True, nullable=False)  # INTERNAL | EXTERNAL

    asset_id = Column(Integer, ForeignKey("assets.id", ondelete="RESTRICT"), index=True, nullable=False)
    equipment_name = Column(String(200), nullable=False)
    equipment_code = Column(String(100), nullable=False)

    source_department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    source_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)
    destination_department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    destination_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=False)

    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    reason = Column(Text, nullable=False)
    remarks = Column(Text, nullable=True)
    status = Column(String(60), index=True, nullable=False)

    # External Lab Exchange extensions (unused / default for INTERNAL transfers)
    exchange_type = Column(String(30), default="PERMANENT_TRANSFER", nullable=False)  # PERMANENT_TRANSFER | TEMPORARY_BORROWING
    expected_return_date = Column(DateTime, nullable=True)

    # Configurable Principal Approval (either HOD can mark required; cannot be downgraded once required)
    requires_principal_approval = Column(Boolean, default=False, nullable=False)
    principal_req_source = Column(String(120), nullable=True)
    principal_req_set_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    principal_req_set_at = Column(DateTime, nullable=True)

    # Ownership vs. physical location tracking for TEMPORARY_BORROWING
    original_owner_department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    original_owner_lab_id = Column(Integer, ForeignKey("laboratories.id"), nullable=True)
    borrowing_department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)

    # Return workflow tracking for TEMPORARY_BORROWING
    return_requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    return_requested_at = Column(DateTime, nullable=True)
    return_handover_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    return_handover_at = Column(DateTime, nullable=True)
    return_receipt_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    return_receipt_at = Column(DateTime, nullable=True)
    return_condition = Column(String(80), nullable=True)
    return_remarks = Column(Text, nullable=True)
    returned_at = Column(DateTime, nullable=True)

    requesting_hod_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    receiving_instructor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    receiving_hod_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    principal_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    rejection_reason = Column(Text, nullable=True)

    sender_confirmed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    sender_confirmed_at = Column(DateTime, nullable=True)
    receiver_confirmed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    receiver_confirmed_at = Column(DateTime, nullable=True)

    completed_at = Column(DateTime, default=None, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    asset = relationship("Asset")
    source_department = relationship("Department", foreign_keys=[source_department_id])
    destination_department = relationship("Department", foreign_keys=[destination_department_id])
    source_lab = relationship("Laboratory", foreign_keys=[source_lab_id])
    destination_lab = relationship("Laboratory", foreign_keys=[destination_lab_id])
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    requesting_hod = relationship("User", foreign_keys=[requesting_hod_id])
    receiving_instructor = relationship("User", foreign_keys=[receiving_instructor_id])
    receiving_hod = relationship("User", foreign_keys=[receiving_hod_id])
    principal = relationship("User", foreign_keys=[principal_id])
    principal_req_set_by = relationship("User", foreign_keys=[principal_req_set_by_id])
    sender_confirmed_by = relationship("User", foreign_keys=[sender_confirmed_by_id])
    receiver_confirmed_by = relationship("User", foreign_keys=[receiver_confirmed_by_id])
    return_requested_by = relationship("User", foreign_keys=[return_requested_by_id])
    return_handover_by = relationship("User", foreign_keys=[return_handover_by_id])
    return_receipt_by = relationship("User", foreign_keys=[return_receipt_by_id])
    history = relationship("LabEquipmentTransferHistory", back_populates="transfer", cascade="all, delete-orphan")


class LabEquipmentTransferHistory(Base):
    """Immutable audit timeline for Internal & External Lab Equipment Transfers."""
    __tablename__ = "lab_equipment_transfer_history"

    id = Column(Integer, primary_key=True, index=True)
    transfer_id = Column(Integer, ForeignKey("lab_equipment_transfers.id", ondelete="CASCADE"), index=True, nullable=False)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    actor_role = Column(String(40), nullable=False)
    action = Column(String(120), nullable=False)
    from_status = Column(String(60), nullable=True)
    to_status = Column(String(60), nullable=False)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    transfer = relationship("LabEquipmentTransfer", back_populates="history")
    actor = relationship("User")

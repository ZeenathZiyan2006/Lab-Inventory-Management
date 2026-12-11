import logging
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger("migrations")

COLUMN_MIGRATIONS = {
    "assets": [
        ("brand", "VARCHAR(100)"),
        ("technical_specs", "TEXT"),
        ("quantity", "INTEGER DEFAULT 1"),
        ("condition", "VARCHAR(80)"),
        ("location_status", "VARCHAR(80)"),
        ("current_custodian", "VARCHAR(150)"),
        ("previous_location", "VARCHAR(150)"),
        ("last_movement_at", "DATETIME"),
        ("expected_return_date", "DATETIME"),
        ("po_or_invoice_number", "VARCHAR(100)"),
        ("total_purchase_cost", "FLOAT"),
        ("purchase_ref_number", "VARCHAR(100)"),
        ("installation_date", "DATETIME"),
        ("supplier_name", "VARCHAR(150)"),
        ("supplier_address", "TEXT"),
        ("supplier_contact_person", "VARCHAR(120)"),
        ("supplier_phone", "VARCHAR(50)"),
        ("supplier_email", "VARCHAR(120)"),
        ("supplier_website", "VARCHAR(200)"),
        ("manufacturer_contact", "VARCHAR(200)"),
        ("service_centre_details", "TEXT"),
        ("service_provider_contact", "VARCHAR(200)"),
        ("warranty_available", "BOOLEAN"),
        ("warranty_start_date", "DATETIME"),
        ("warranty_duration", "VARCHAR(80)"),
        ("warranty_terms", "TEXT"),
        ("warranty_covered_parts", "TEXT"),
        ("extended_warranty_info", "TEXT"),
        ("guarantee_available", "BOOLEAN"),
        ("guarantee_start_date", "DATETIME"),
        ("guarantee_end_date", "DATETIME"),
        ("guarantee_duration", "VARCHAR(80)"),
        ("defect_count", "INTEGER DEFAULT 0"),
    ],
    "ewaste_records": [
        ("recommended_by_id", "INTEGER"),
        ("recommended_date", "DATETIME"),
        ("damage_details", "TEXT"),
        ("condition_at_recommendation", "VARCHAR(80)"),
        ("photo_url", "VARCHAR(255)"),
        ("store_reviewed_by_id", "INTEGER"),
        ("store_review_notes", "TEXT"),
        ("store_reviewed_at", "DATETIME"),
        ("requires_principal_approval", "BOOLEAN DEFAULT 1"),
        ("forwarded_to_principal_at", "DATETIME"),
        ("original_cost", "FLOAT"),
        ("purchase_date_str", "VARCHAR(50)"),
        ("disposal_method", "VARCHAR(120)"),
        ("responsible_person", "VARCHAR(150)"),
    ],
    "fault_reports": [
        ("condition_reported", "VARCHAR(80)"),
        ("warranty_verified", "BOOLEAN DEFAULT 0"),
        ("warranty_covered", "BOOLEAN"),
        ("warranty_verification_notes", "TEXT"),
        ("service_provider_name", "VARCHAR(150)"),
        ("service_provider_contact", "VARCHAR(150)"),
        ("repair_quotation_ref", "VARCHAR(100)"),
        ("estimated_repair_cost", "FLOAT"),
        ("estimated_repair_days", "INTEGER"),
        ("repair_workflow_stage", "VARCHAR(80)"),
        ("repair_warranty_info", "VARCHAR(150)"),
        ("service_report_url", "VARCHAR(255)"),
        ("defect_occurrence_number", "INTEGER"),
        ("auto_warranty_status", "VARCHAR(80)"),
        ("supplier_email_draft", "TEXT"),
        ("auto_ewaste_triggered", "BOOLEAN DEFAULT 0"),
    ],
    "purchase_requests": [
        ("funding_proposal_id", "INTEGER"),
        ("delivery_status", "VARCHAR(80)"),
        ("supplier_dispatch_date", "VARCHAR(50)"),
        ("tracking_number", "VARCHAR(120)"),
        ("tracking_url", "VARCHAR(255)"),
        ("courier_details", "VARCHAR(200)"),
        ("actual_arrival_date", "DATETIME"),
        ("inspection_status", "VARCHAR(80)"),
        ("installation_status", "VARCHAR(80)"),
        ("warranty_duration", "VARCHAR(80)"),
        ("guarantee_duration", "VARCHAR(80)"),
        ("specifications", "TEXT"),
        ("is_high_value", "BOOLEAN DEFAULT 0"),
        ("purchase_report_snapshot", "TEXT"),
        ("invoice_number", "VARCHAR(100)"),
    ],
    "lab_exchange_requests": [
        ("origin_scope", "VARCHAR(80)"),
    ],
}


def run_safe_migrations(engine: Engine):
    """Safely adds any missing additive columns without modifying or deleting existing data."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    is_pg = engine.dialect.name == "postgresql"

    with engine.begin() as conn:
        for table_name, cols in COLUMN_MIGRATIONS.items():
            if table_name not in existing_tables:
                continue
            current_cols = {c["name"] for c in inspector.get_columns(table_name)}
            for col_name, col_type in cols:
                if col_name not in current_cols:
                    pg_type = col_type.replace("DATETIME", "TIMESTAMP").replace("DEFAULT 1", "DEFAULT TRUE").replace("DEFAULT 0", "DEFAULT FALSE") if is_pg else col_type
                    try:
                        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {pg_type}"))
                        logger.info(f"Safe migration: added {table_name}.{col_name}")
                    except Exception as exc:
                        logger.warning(f"Migration note on {table_name}.{col_name}: {exc}")

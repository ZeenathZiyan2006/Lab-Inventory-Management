import logging
from datetime import datetime
from sqlalchemy.orm import Session
from app.core.database import SessionLocal, Base, engine
from app.core.security import get_password_hash
from app.models.models import (
    Department, Laboratory, User, UserRole, Asset, BulkInventory,
    FaultReport, RepairJob, TransferRequest, PurchaseRequest, TimetableSlot,
    Notification, InventoryHistory, FaultStatusHistory, RepairPartItem,
    EquipmentAllocationRecord,
    AssetStatus, FaultPriority, FaultStatus, TransferStatus, PurchaseStatus
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed")

def seed_database(reset: bool = False):
    if reset:
        logger.info("Resetting all database tables with real SMVITM stock data...")
        Base.metadata.drop_all(bind=engine)
    
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()

    try:
        # Check if already seeded with genuine stock data
        existing_dept = db.query(Department).first()
        if existing_dept and not reset:
            # Check if it has real assets count (> 50)
            if db.query(Asset).count() > 50:
                logger.info("Genuine SMVITM stock database already initialized. Skipping seed.")
                return

        logger.info("Importing genuine SMVITM AI & DS Stock Verification Data...")
        # Clear existing tables to ensure clean slate
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

        # =========================================================================
        # 1. DEPARTMENTS
        # =========================================================================
        dept_aids = Department(
            name="Department of Artificial Intelligence and Data Science",
            code="AI_DS"
        )
        dept_cse = Department(
            name="Department of Computer Science and Engineering",
            code="CSE"
        )
        dept_mech = Department(
            name="Department of Mechanical Engineering",
            code="MECH"
        )
        db.add_all([dept_aids, dept_cse, dept_mech])
        db.flush()

        # =========================================================================
        # 2. LABORATORIES & CAMPUS LOCATIONS
        # =========================================================================
        lab1 = Laboratory(
            name="Core Computing Lab",
            code="AIDS-LAB-01",
            department_id=dept_aids.id,
            room_number="F106 (First Floor, Academic Block)",
            description="Lab Area: 634 sq.ft. Core computational infrastructure for AI, programming, and algorithms.",
            qr_code="LAB-AIDS-LAB-01",
            is_active=True
        )
        lab2 = Laboratory(
            name="Networks & Cloud Lab",
            code="AIDS-LAB-02",
            department_id=dept_aids.id,
            room_number="F107, F108 (First Floor, Academic Block)",
            description="Lab Area: 1482 sq.ft. Advanced laboratory equipped for Cloud Computing, Distributed Systems, and Network Simulation.",
            qr_code="LAB-AIDS-LAB-02",
            is_active=True
        )
        lab3 = Laboratory(
            name="Applied AI and Deep Learning Lab",
            code="AIDS-LAB-03",
            department_id=dept_aids.id,
            room_number="F109 (First Floor, Academic Block)",
            description="Lab Area: 773 sq.ft. Specialized environment for Deep Neural Networks, Computer Vision, and Generative AI.",
            qr_code="LAB-AIDS-LAB-03",
            is_active=True
        )
        lab4 = Laboratory(
            name="Placement Lab (Computer Lab-8)",
            code="AIDS-LAB-04",
            department_id=dept_aids.id,
            room_number="F110 (First Floor, Academic Block)",
            description="Lab Area: 835 sq.ft. Dedicated computing center for campus placement assessments and coding practice.",
            qr_code="LAB-AIDS-LAB-04",
            is_active=True
        )
        fac1 = Laboratory(
            name="Department Cabins & Facilities",
            code="AIDS-FAC-01",
            department_id=dept_aids.id,
            room_number="HOD Cabin, Office Cabin, Staff Room, Library",
            description="Faculty administration, HOD cabin, departmental staff room, and AI & DS departmental library.",
            qr_code="LAB-AIDS-FAC-01",
            is_active=True
        )
        cls1 = Laboratory(
            name="Smart Classrooms & Complex",
            code="AIDS-CLS-01",
            department_id=dept_aids.id,
            room_number="A303, A304, A306, AB02, AB03",
            description="Department smart classrooms, interactive display presentation rooms, and corridor infrastructure.",
            qr_code="LAB-AIDS-CLS-01",
            is_active=True
        )
        db.add_all([lab1, lab2, lab3, lab4, fac1, cls1])
        db.flush()

        # =========================================================================
        # 3. REAL INSTITUTIONAL USERS (Universal Password: Demo@123)
        # =========================================================================
        demo_pwd_hash = get_password_hash("Demo@123")

        u_admin = User(
            email="admin@sode-edu.in",
            full_name="Thrisha",
            hashed_password=demo_pwd_hash,
            role=UserRole.ADMIN,
            department_id=dept_aids.id,
            phone_number="+91 98450 11223"
        )
        u_instructor = User(
            email="instructor@sode-edu.in",
            full_name="Chitrakala",
            hashed_password=demo_pwd_hash,
            role=UserRole.LAB_INSTRUCTOR,
            department_id=dept_aids.id,
            phone_number="+91 98450 22334"
        )
        u_technician = User(
            email="technician@sode-edu.in",
            full_name="Technician",
            hashed_password=demo_pwd_hash,
            role=UserRole.TECHNICIAN,
            department_id=dept_aids.id,
            phone_number="+91 98450 33445"
        )
        u_hod = User(
            email="hod.aids@sode-edu.in",
            full_name="Tejaswini H",
            hashed_password=demo_pwd_hash,
            role=UserRole.HOD,
            department_id=dept_aids.id,
            phone_number="+91 98450 44556"
        )
        u_principal = User(
            email="principal@sode-edu.in",
            full_name="Dr. Nagaraj Bhat",
            hashed_password=demo_pwd_hash,
            role=UserRole.PRINCIPAL,
            department_id=dept_aids.id,
            phone_number="+91 98450 55667"
        )
        u_server = User(
            email="server@sode-edu.in",
            full_name="Server (Lab Controller)",
            hashed_password=demo_pwd_hash,
            role=UserRole.SERVER,
            department_id=dept_aids.id,
            phone_number="+91 98450 66778"
        )
        u_hod_lab2 = User(
            email="hod.lab2@sode-edu.in",
            full_name="HOD (Lab B / CSE)",
            hashed_password=demo_pwd_hash,
            role=UserRole.HOD,
            department_id=dept_cse.id,
            phone_number="+91 98450 77889"
        )
        u_external_hod = User(
            email="external.hod@sode-edu.in",
            full_name="External HOD",
            hashed_password=demo_pwd_hash,
            role=UserRole.EXTERNAL_HOD,
            department_id=None,
            phone_number="+91 98450 88990"
        )

        db.add_all([u_admin, u_instructor, u_technician, u_hod, u_principal, u_server, u_hod_lab2, u_external_hod])
        db.flush()

        # Assign all labs to Lab Instructor Chitrakala & Server; Lab 2 to Lab B HOD
        u_instructor.assigned_labs = [lab1, lab2, lab3, lab4, fac1, cls1]
        u_server.assigned_labs = [lab1, lab2, lab3, lab4, fac1, cls1]
        u_hod_lab2.assigned_labs = [lab2]
        db.flush()

        # =========================================================================
        # 4. CAPITAL ASSETS (INDIVIDUALLY TRACKED HIGH-VALUE EQUIPMENT)
        # =========================================================================
        assets = []

        # --- LAB 1: Core Computing Lab (F106) ---
        # 35 PCs: Acer Core i5 12th Gen, 16GB DDR4, 512GB NVMe SSD, Win11 Pro (SYS Comp, 06-08-2024, Total 2,013,165 => 57,519/pc)
        for i in range(1, 36):
            tag = f"SMVITM-AIDS-F106-PC-{i:02d}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Veriton Core i5 12th Gen Workstation #{i:02d}",
                category="Computing",
                serial_number=f"ACR12G{i:04d}",
                manufacturer="Acer",
                model="Veriton (Intel i5 12th Gen, 16GB DDR4, 512GB NVMe, Win 11 Pro)",
                department_id=dept_aids.id,
                lab_id=lab1.id,
                location_in_lab=f"Bench {(i-1)//4 + 1}, Terminal {(i-1)%4 + 1}",
                purchase_date=datetime(2024, 8, 6),
                purchase_cost=57519.0,
                warranty_expiry=datetime(2027, 8, 5),
                status=AssetStatus.WORKING,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 1 Projector: Epson Full HD (SHRI MAHALASA AGENCIES, 19-06-2024, 34,560)
        p1 = Asset(
            asset_id="SMVITM-AIDS-F106-PRJ-01",
            name="Epson Full HD Ceiling Digital Projector",
            category="Peripherals",
            serial_number="EPSON-PJ-F106-01",
            manufacturer="Epson",
            model="EB-E01 3300 Lumens XGA",
            department_id=dept_aids.id,
            lab_id=lab1.id,
            location_in_lab="Ceiling Center Mount",
            purchase_date=datetime(2024, 6, 19),
            purchase_cost=34560.0,
            warranty_expiry=datetime(2026, 6, 18),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-F106-PRJ-01"
        )
        assets.append(p1)

        # --- LAB 2: Networks & Cloud Lab (F107, F108) ---
        # 36 PCs: Acer M200 Core i5 12th Gen (SYS Comp, 08-07-2025, Total 2,039,040 => 56,640/pc)
        for i in range(1, 37):
            tag = f"SMVITM-AIDS-F107-M200-{i:02d}"
            a = Asset(
                asset_id=tag,
                name=f"Acer M200 Core i5 12th Gen PC #{i:02d}",
                category="Computing",
                serial_number=f"M200-25-{i:04d}",
                manufacturer="Acer",
                model="M200 (Core i5 12th Gen, 16GB DDR4, 512GB SSD, Win 11 Pro)",
                department_id=dept_aids.id,
                lab_id=lab2.id,
                location_in_lab=f"Row {(i-1)//6 + 1}, Terminal {(i-1)%6 + 1}",
                purchase_date=datetime(2025, 7, 8),
                purchase_cost=56640.0,
                warranty_expiry=datetime(2028, 7, 7),
                status=AssetStatus.WORKING,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 30 PCs: Acer Core i5 11th Gen (Shifted from CSE F102 on 09-07-2025, 2022-08-20, Total 1,812,480 => 60,416/pc)
        # Note from stock verification: 2 PCs in server room repair work!
        for i in range(1, 31):
            tag = f"SMVITM-AIDS-F107-I5-F102-{i:02d}"
            is_repair = (i in [29, 30])  # 2 PCs under server room repair
            status = AssetStatus.UNDER_REPAIR if is_repair else AssetStatus.WORKING
            loc = "Server Room (Diagnostic Bench)" if is_repair else f"F102 Cluster, Station {i}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Core i5 11th Gen Workstation #{i:02d} (ex-F102)",
                category="Computing",
                serial_number=f"ACR11-F102-{i:04d}",
                manufacturer="Acer",
                model="Core i5 11th Gen, 16GB DDR4, 500GB SSD, Win 11 Pro",
                department_id=dept_aids.id,
                lab_id=lab2.id,
                location_in_lab=loc,
                purchase_date=datetime(2022, 8, 20),
                purchase_cost=60416.0,
                warranty_expiry=datetime(2025, 8, 19),
                status=status,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 5 PCs: Acer Core i5 11th Gen (Shifted from CSE F101/A309 on 09-07-2025, 2022-03-03, Total 262,255 => 52,451/pc)
        for i in range(1, 6):
            tag = f"SMVITM-AIDS-F107-I5-F101-{i:02d}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Core i5 11th Gen Workstation #{i:02d} (ex-F101)",
                category="Computing",
                serial_number=f"ACR11-F101-{i:04d}",
                manufacturer="Acer",
                model="Core i5 11th Gen, 16GB DDR4, 500GB SSD, Win 11 Pro",
                department_id=dept_aids.id,
                lab_id=lab2.id,
                location_in_lab=f"Auxiliary Row, Station {i}",
                purchase_date=datetime(2022, 3, 3),
                purchase_cost=52451.0,
                warranty_expiry=datetime(2025, 3, 2),
                status=AssetStatus.WORKING,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 1 Interactive Display 75" (SYS Comp, 30-07-2025, Cost: 166,400)
        disp1 = Asset(
            asset_id="SMVITM-AIDS-F107-DISP-01",
            name="Interactive Touch Smart Display 75-inch",
            category="Peripherals",
            serial_number="IDISP-75-F107-01",
            manufacturer="Maxhub",
            model="75-inch 4K UHD Anti-Glare Interactive Touch Display",
            department_id=dept_aids.id,
            lab_id=lab2.id,
            location_in_lab="Front Presentation Stage",
            purchase_date=datetime(2025, 7, 30),
            purchase_cost=166400.0,
            warranty_expiry=datetime(2028, 7, 29),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-F107-DISP-01"
        )
        assets.append(disp1)

        # --- LAB 3: Applied AI and Deep Learning Lab (F109) ---
        # 24 PCs: Acer Core i5 11th Gen (SYS Comp, 2022-08-29, Total 1,449,984 => 60,416/pc)
        # Note from stock verification: 3 PCs in server room repair work!
        for i in range(1, 25):
            tag = f"SMVITM-AIDS-F109-I5-{i:02d}"
            is_repair = (i in [22, 23, 24])  # 3 PCs in server room repair
            status = AssetStatus.UNDER_REPAIR if is_repair else AssetStatus.WORKING
            loc = "Server Room (Diagnostic Bay)" if is_repair else f"Bay {(i-1)//4 + 1}, Terminal {(i-1)%4 + 1}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Core i5 11th Gen Deep Learning PC #{i:02d}",
                category="Computing",
                serial_number=f"DL-F109-{i:04d}",
                manufacturer="Acer",
                model="Core i5 11th Gen, 16GB DDR4, 500GB SSD, Win 11 Pro",
                department_id=dept_aids.id,
                lab_id=lab3.id,
                location_in_lab=loc,
                purchase_date=datetime(2022, 8, 29),
                purchase_cost=60416.0,
                warranty_expiry=datetime(2025, 8, 28),
                status=status,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 6 PCs: Acer Core i5 11th Gen (SYS Comp, 2022-09-01, Total 362,496 => 60,416/pc)
        for i in range(1, 7):
            tag = f"SMVITM-AIDS-F109-B2-{i:02d}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Core i5 11th Gen Deep Learning PC (Batch 2) #{i:02d}",
                category="Computing",
                serial_number=f"DL-B2-F109-{i:04d}",
                manufacturer="Acer",
                model="Core i5 11th Gen, 16GB DDR4, 500GB SSD, Win 11 Pro",
                department_id=dept_aids.id,
                lab_id=lab3.id,
                location_in_lab=f"Bay 7, Terminal {i}",
                purchase_date=datetime(2022, 9, 1),
                purchase_cost=60416.0,
                warranty_expiry=datetime(2025, 8, 31),
                status=AssetStatus.WORKING,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 6 PCs: Acer Core i5 11th Gen (Shifted from CSE A307 on 09-07-2025, 2022-08-20, Total 314,706 => 52,451/pc)
        for i in range(1, 7):
            tag = f"SMVITM-AIDS-F109-CSE-{i:02d}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Core i5 11th Gen PC (ex-CSE A307) #{i:02d}",
                category="Computing",
                serial_number=f"DL-CSE-A307-{i:04d}",
                manufacturer="Acer",
                model="Core i5 11th Gen, 16GB DDR4, 500GB SSD, Win 11 Pro",
                department_id=dept_aids.id,
                lab_id=lab3.id,
                location_in_lab=f"Bay 8, Terminal {i}",
                purchase_date=datetime(2022, 8, 20),
                purchase_cost=52451.0,
                warranty_expiry=datetime(2025, 8, 19),
                status=AssetStatus.WORKING,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 1 Projector: Full HD (SHRI MAHALASA AGENCIES, 19-06-2024, 34,560)
        p2 = Asset(
            asset_id="SMVITM-AIDS-F109-PRJ-01",
            name="Ceiling Mounted Digital Projector",
            category="Peripherals",
            serial_number="PRJ-F109-01",
            manufacturer="Epson",
            model="EB-E01 3300 Lumens XGA",
            department_id=dept_aids.id,
            lab_id=lab3.id,
            location_in_lab="Ceiling Center Mount",
            purchase_date=datetime(2024, 6, 19),
            purchase_cost=34560.0,
            warranty_expiry=datetime(2026, 6, 18),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-F109-PRJ-01"
        )
        assets.append(p2)

        # --- LAB 4: Placement Lab Computer Lab-8 (F110) ---
        # 16 PCs: Acer Core i3 10th Gen (Shifted from AIDS F107, F108 on 09-07-2025, 2022-09-27, Total 671,745 => 41,984/pc)
        # Note: 1 PC shifted to AIML HOD on 20-03-2026
        for i in range(1, 17):
            tag = f"SMVITM-AIDS-F110-I3-{i:02d}"
            is_transferred = (i == 16)
            loc = "AIML HOD Cabin" if is_transferred else f"Row {(i-1)//4 + 1}, Terminal {(i-1)%4 + 1}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Core i3 10th Gen PC #{i:02d}" + (" (Shifted to AIML HOD)" if is_transferred else ""),
                category="Computing",
                serial_number=f"I3-F110-{i:04d}",
                manufacturer="Acer",
                model="Core i3 10th Gen, 8GB DDR4, 500GB SSD, Win 11 Pro",
                department_id=dept_aids.id,
                lab_id=lab4.id,
                location_in_lab=loc,
                purchase_date=datetime(2022, 9, 27),
                purchase_cost=41984.0,
                warranty_expiry=datetime(2025, 9, 26),
                status=AssetStatus.WORKING,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 5 PCs: Acer Core 2 Duo (Shifted from CSE F110 on 09-07-2025)
        for i in range(1, 6):
            tag = f"SMVITM-AIDS-F110-C2D-CSE-{i:02d}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Core 2 Duo Legacy PC (ex-CSE) #{i:02d}",
                category="Computing",
                serial_number=f"C2D-CSE-{i:04d}",
                manufacturer="Acer",
                model="Core 2 Duo, 2GB RAM, 500GB HDD",
                department_id=dept_aids.id,
                lab_id=lab4.id,
                location_in_lab=f"Row 5, Station {i}",
                purchase_date=datetime(2019, 1, 15),
                purchase_cost=18000.0,
                warranty_expiry=datetime(2022, 1, 14),
                status=AssetStatus.WORKING,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 3 PCs: Acer Core 2 Duo (Shifted from AIML F109 on 09-07-2025)
        for i in range(1, 4):
            tag = f"SMVITM-AIDS-F110-C2D-AIML-{i:02d}"
            a = Asset(
                asset_id=tag,
                name=f"Acer Core 2 Duo Legacy PC (ex-AIML) #{i:02d}",
                category="Computing",
                serial_number=f"C2D-AIML-{i:04d}",
                manufacturer="Acer",
                model="Core 2 Duo, 2GB RAM, 500GB HDD",
                department_id=dept_aids.id,
                lab_id=lab4.id,
                location_in_lab=f"Row 6, Station {i}",
                purchase_date=datetime(2019, 1, 15),
                purchase_cost=18000.0,
                warranty_expiry=datetime(2022, 1, 14),
                status=AssetStatus.WORKING,
                qr_code=f"ASSET:{tag}"
            )
            assets.append(a)

        # 1 Projector: Placement Lab (SHRI MAHALASA AGENCIES, 19-06-2024, 34,560)
        p3 = Asset(
            asset_id="SMVITM-AIDS-F110-PRJ-01",
            name="Placement Lab Ceiling Projector",
            category="Peripherals",
            serial_number="PRJ-F110-01",
            manufacturer="Epson",
            model="EB-E01 3300 Lumens XGA",
            department_id=dept_aids.id,
            lab_id=lab4.id,
            location_in_lab="Ceiling Center Mount",
            purchase_date=datetime(2024, 6, 19),
            purchase_cost=34560.0,
            warranty_expiry=datetime(2026, 6, 18),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-F110-PRJ-01"
        )
        assets.append(p3)

        # 1 Printer: Laser Printer (SYS COMP, 2023-04-14, 17,346)
        prn1 = Asset(
            asset_id="SMVITM-AIDS-F110-PRN-01",
            name="HP LaserJet Network Printer",
            category="Peripherals",
            serial_number="PRN-F110-01",
            manufacturer="HP",
            model="LaserJet Pro M404dn",
            department_id=dept_aids.id,
            lab_id=lab4.id,
            location_in_lab="Instructor Master Desk",
            purchase_date=datetime(2023, 4, 14),
            purchase_cost=17346.0,
            warranty_expiry=datetime(2025, 4, 13),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-F110-PRN-01"
        )
        assets.append(prn1)

        # --- DEPARTMENTAL CABINS & SMART CLASSROOMS ---
        # HOD PC
        hod_pc = Asset(
            asset_id="SMVITM-AIDS-HOD-PC-01",
            name="HOD Executive Workstation (Shifted from F110)",
            category="Computing",
            serial_number="ACR11-HOD-01",
            manufacturer="Acer",
            model="Core i5 11th Gen, 16GB DDR4, 500GB SSD, Win 11 Pro",
            department_id=dept_aids.id,
            lab_id=fac1.id,
            location_in_lab="HOD Cabin - Executive Desk",
            purchase_date=datetime(2022, 3, 3),
            purchase_cost=52451.0,
            warranty_expiry=datetime(2025, 3, 2),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-HOD-PC-01"
        )
        assets.append(hod_pc)

        # Office Cabin PC
        off_pc = Asset(
            asset_id="SMVITM-AIDS-OFF-PC-01",
            name="Office Administration Desktop PC",
            category="Computing",
            serial_number="DELL-OFF-PC-01",
            manufacturer="Dell",
            model="OptiPlex 3080 Core i5 10th Gen",
            department_id=dept_aids.id,
            lab_id=fac1.id,
            location_in_lab="Office Cabin - Staff Desk",
            purchase_date=datetime(2021, 10, 10),
            purchase_cost=48000.0,
            warranty_expiry=datetime(2024, 10, 9),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-OFF-PC-01"
        )
        assets.append(off_pc)

        # Classrooms Displays & Projectors
        disp_a304 = Asset(
            asset_id="SMVITM-AIDS-A304-DISP-01",
            name="Interactive Touch Smart Display 75-inch (A304)",
            category="Peripherals",
            serial_number="DISP-A304-01",
            manufacturer="Maxhub",
            model="75-inch Interactive Smart Board",
            department_id=dept_aids.id,
            lab_id=cls1.id,
            location_in_lab="Class Room A304 - Front Wall",
            purchase_date=datetime(2024, 8, 1),
            purchase_cost=166400.0,
            warranty_expiry=datetime(2027, 7, 31),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-A304-DISP-01"
        )
        assets.append(disp_a304)

        disp_a306 = Asset(
            asset_id="SMVITM-AIDS-A306-DISP-01",
            name="Interactive Touch Smart Display 75-inch (A306)",
            category="Peripherals",
            serial_number="DISP-A306-01",
            manufacturer="Maxhub",
            model="75-inch Interactive Smart Board",
            department_id=dept_aids.id,
            lab_id=cls1.id,
            location_in_lab="Class Room A306 - Front Wall",
            purchase_date=datetime(2024, 8, 1),
            purchase_cost=166400.0,
            warranty_expiry=datetime(2027, 7, 31),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-A306-DISP-01"
        )
        assets.append(disp_a306)

        prj_a303 = Asset(
            asset_id="SMVITM-AIDS-A303-PRJ-01",
            name="Ceiling Mounted Digital Projector (A303)",
            category="Peripherals",
            serial_number="PRJ-A303-01",
            manufacturer="Epson",
            model="EB-E01 3300 Lumens",
            department_id=dept_aids.id,
            lab_id=cls1.id,
            location_in_lab="Class Room A303 - Ceiling Center",
            purchase_date=datetime(2024, 6, 19),
            purchase_cost=34560.0,
            warranty_expiry=datetime(2026, 6, 18),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-A303-PRJ-01"
        )
        assets.append(prj_a303)

        prj_ab02 = Asset(
            asset_id="SMVITM-AIDS-AB02-PRJ-01",
            name="Ceiling Mounted Digital Projector (AB02)",
            category="Peripherals",
            serial_number="PRJ-AB02-01",
            manufacturer="Epson",
            model="EB-E01 3300 Lumens",
            department_id=dept_aids.id,
            lab_id=cls1.id,
            location_in_lab="Class Room AB02 - Ceiling Center",
            purchase_date=datetime(2024, 6, 19),
            purchase_cost=34560.0,
            warranty_expiry=datetime(2026, 6, 18),
            status=AssetStatus.WORKING,
            qr_code="ASSET:SMVITM-AIDS-AB02-PRJ-01"
        )
        assets.append(prj_ab02)

        db.add_all(assets)
        db.flush()

        # =========================================================================
        # 5. BULK INVENTORY (FURNITURE, FIXTURES, NETWORK, ELECTRICAL)
        # =========================================================================
        bulk_data = [
            # --- LAB 1: Core Computing Lab (F106) ---
            ("Chairs", "Furniture", lab1.id, 38, 38, 0, 0, 0, 5, "BULK-F106-CHR"),
            ("Working Tables", "Furniture", lab1.id, 11, 11, 0, 0, 0, 2, "BULK-F106-WTB"),
            ("Faculty Table & Chairs", "Furniture", lab1.id, 3, 3, 0, 0, 0, 1, "BULK-F106-FTB"),
            ("Air Conditioners (AC)", "Electrical", lab1.id, 2, 2, 0, 0, 0, 1, "BULK-F106-AC"),
            ("D-Link Network Switch Rack", "Networking", lab1.id, 1, 1, 0, 0, 0, 1, "BULK-F106-DLINK"),
            ("CCTV Surveillance Camera", "Security", lab1.id, 1, 1, 0, 0, 0, 1, "BULK-F106-CCTV"),
            ("Ceiling Fans", "Electrical", lab1.id, 8, 8, 0, 0, 0, 2, "BULK-F106-FAN"),
            ("LED Tube Lights", "Electrical", lab1.id, 6, 6, 0, 0, 0, 2, "BULK-F106-LIGHT"),
            ("Notice & White Boards", "Fixtures", lab1.id, 3, 3, 0, 0, 0, 1, "BULK-F106-BRD"),
            ("Shoe Racks & Bag Racks", "Furniture", lab1.id, 3, 3, 0, 0, 0, 1, "BULK-F106-RCK"),
            ("Small Wooden Cupboard", "Furniture", lab1.id, 1, 1, 0, 0, 0, 1, "BULK-F106-CPB"),

            # --- LAB 2: Networks & Cloud Lab (F107, F108) ---
            ("Lab Chairs", "Furniture", lab2.id, 71, 71, 0, 0, 0, 10, "BULK-F107-CHR"),
            ("Working Tables", "Furniture", lab2.id, 18, 18, 0, 0, 0, 2, "BULK-F107-WTB"),
            ("Faculty Table & Chairs", "Furniture", lab2.id, 4, 4, 0, 0, 0, 1, "BULK-F107-FTB"),
            ("Air Conditioners (AC)", "Electrical", lab2.id, 2, 2, 0, 0, 0, 1, "BULK-F107-AC"),
            ("D-Link Box (Gigabit Switch)", "Networking", lab2.id, 2, 2, 0, 0, 0, 1, "BULK-F107-DLINK"),
            ("CCTV Security Cameras", "Security", lab2.id, 2, 2, 0, 0, 0, 1, "BULK-F107-CCTV"),
            ("Ceiling Fans", "Electrical", lab2.id, 9, 9, 0, 0, 0, 2, "BULK-F107-FAN"),
            ("LED Tube Lights", "Electrical", lab2.id, 17, 17, 0, 0, 0, 3, "BULK-F107-LIGHT"),
            ("Shoe Racks & Bag Racks", "Furniture", lab2.id, 6, 6, 0, 0, 0, 2, "BULK-F107-RCK"),
            ("Notice & White Boards", "Fixtures", lab2.id, 3, 3, 0, 0, 0, 1, "BULK-F107-BRD"),
            ("Small Wooden Cupboards", "Furniture", lab2.id, 3, 3, 0, 0, 0, 1, "BULK-F107-CPB"),

            # --- LAB 3: Applied AI and Deep Learning Lab (F109) ---
            ("Lab Chairs", "Furniture", lab3.id, 35, 35, 0, 0, 0, 5, "BULK-F109-CHR"),
            ("Working Tables", "Furniture", lab3.id, 10, 10, 0, 0, 0, 2, "BULK-F109-WTB"),
            ("Faculty Table & Chairs", "Furniture", lab3.id, 3, 3, 0, 0, 0, 1, "BULK-F109-FTB"),
            ("Air Conditioners (AC)", "Electrical", lab3.id, 2, 2, 0, 0, 0, 1, "BULK-F109-AC"),
            ("D-Link Network Box", "Networking", lab3.id, 1, 1, 0, 0, 0, 1, "BULK-F109-DLINK"),
            ("CCTV Security Camera", "Security", lab3.id, 1, 1, 0, 0, 0, 1, "BULK-F109-CCTV"),
            ("Ceiling Fans", "Electrical", lab3.id, 7, 7, 0, 0, 0, 2, "BULK-F109-FAN"),
            ("LED Tube Lights", "Electrical", lab3.id, 10, 10, 0, 0, 0, 2, "BULK-F109-LIGHT"),
            ("White & Notice Boards", "Fixtures", lab3.id, 2, 2, 0, 0, 0, 1, "BULK-F109-BRD"),
            ("Shoe Rack & Cupboard", "Furniture", lab3.id, 2, 2, 0, 0, 0, 1, "BULK-F109-FURN"),

            # --- LAB 4: Placement Lab (Computer Lab-8, F110) ---
            ("Lab Chairs", "Furniture", lab4.id, 33, 33, 0, 0, 0, 5, "BULK-F110-CHR"),
            ("Working Tables (Shifted from Mech)", "Furniture", lab4.id, 13, 13, 0, 0, 0, 2, "BULK-F110-WTB"),
            ("Faculty Table & Chairs", "Furniture", lab4.id, 3, 3, 0, 0, 0, 1, "BULK-F110-FTB"),
            ("Air Conditioners (AC)", "Electrical", lab4.id, 2, 2, 0, 0, 0, 1, "BULK-F110-AC"),
            ("D-Link Network Box", "Networking", lab4.id, 1, 1, 0, 0, 0, 1, "BULK-F110-DLINK"),
            ("CCTV Surveillance Camera", "Security", lab4.id, 1, 1, 0, 0, 0, 1, "BULK-F110-CCTV"),
            ("Ceiling Fans", "Electrical", lab4.id, 7, 7, 0, 0, 0, 2, "BULK-F110-FAN"),
            ("LED Tube Lights", "Electrical", lab4.id, 10, 10, 0, 0, 0, 2, "BULK-F110-LIGHT"),
            ("Shoe & Bag Racks", "Furniture", lab4.id, 3, 3, 0, 0, 0, 1, "BULK-F110-RCK"),
            ("Wooden Cupboards & Boards", "Furniture", lab4.id, 3, 3, 0, 0, 0, 1, "BULK-F110-CPB"),

            # --- DEPARTMENT CABINS & LIBRARY (FAC-01) ---
            ("Department Reference Books", "Books", fac1.id, 56, 56, 0, 0, 0, 10, "BULK-FAC-BOOKS"),
            ("Staff & Office Faculty Tables", "Furniture", fac1.id, 19, 19, 0, 0, 0, 3, "BULK-FAC-FTB"),
            ("Executive Cushion & Plastic Chairs", "Furniture", fac1.id, 38, 38, 0, 0, 0, 5, "BULK-FAC-CHR"),
            ("Metal & Wooden Almirahs/Cupboards", "Furniture", fac1.id, 19, 19, 0, 0, 0, 2, "BULK-FAC-CPB"),
            ("Office Side Racks", "Furniture", fac1.id, 18, 18, 0, 0, 0, 2, "BULK-FAC-RCK"),
            ("Intercom Telephones", "Peripherals", fac1.id, 4, 4, 0, 0, 0, 1, "BULK-FAC-TEL"),

            # --- CLASSROOMS & CORRIDORS (CLS-01) ---
            ("Dual & Triple Seater Student Benches", "Furniture", cls1.id, 128, 128, 0, 0, 0, 10, "BULK-CLS-BNCH"),
            ("Student Study Desks", "Furniture", cls1.id, 125, 125, 0, 0, 0, 10, "BULK-CLS-DSK"),
            ("Corridor & Classroom CCTV Cameras", "Security", cls1.id, 10, 10, 0, 0, 0, 2, "BULK-CLS-CCTV"),
            ("Classroom Ceiling Fans", "Electrical", cls1.id, 67, 67, 0, 0, 0, 5, "BULK-CLS-FAN"),
            ("Classroom LED Tube Lights", "Electrical", cls1.id, 65, 65, 0, 0, 0, 5, "BULK-CLS-LIGHT"),
            ("Central Fire Extinguishers", "Safety", cls1.id, 3, 3, 0, 0, 0, 1, "BULK-CLS-FIRE")
        ]

        bulk_objs = []
        for name, cat, lid, tot, wrk, dmg, mis, rep, thres, qrc in bulk_data:
            b = BulkInventory(
                name=name,
                category=cat,
                department_id=dept_aids.id,
                lab_id=lid,
                total_quantity=tot,
                working_quantity=wrk,
                damaged_quantity=dmg,
                missing_quantity=mis,
                under_repair_quantity=rep,
                min_threshold=thres,
                qr_code=qrc
            )
            bulk_objs.append(b)

        db.add_all(bulk_objs)
        db.flush()

        # =========================================================================
        # 6. REAL FAULTS & REPAIR JOBS (Server Room Repair PCs from Stock Register)
        # =========================================================================
        rep_f107_1 = next(a for a in assets if a.asset_id == "SMVITM-AIDS-F107-I5-F102-29")
        rep_f107_2 = next(a for a in assets if a.asset_id == "SMVITM-AIDS-F107-I5-F102-30")
        rep_f109_1 = next(a for a in assets if a.asset_id == "SMVITM-AIDS-F109-I5-22")
        rep_f109_2 = next(a for a in assets if a.asset_id == "SMVITM-AIDS-F109-I5-23")
        rep_f109_3 = next(a for a in assets if a.asset_id == "SMVITM-AIDS-F109-I5-24")

        faults_spec = [
            (rep_f107_1, lab2.id, "SMVITM-FLT-2026-F107-01", "Power Supply Unit (PSU) Failure", "System shutting down unexpectedly under GPU load during Cloud Simulation. Shifted to Server Room for diagnostic testing.", FaultPriority.HIGH),
            (rep_f107_2, lab2.id, "SMVITM-FLT-2026-F107-02", "RAM Memory Socket Intermittent Contact", "Continuous BIOS error beep codes on boot. Shifted to Server Room bench for memory channel diagnosis.", FaultPriority.MEDIUM),
            (rep_f109_1, lab3.id, "SMVITM-FLT-2026-F109-01", "NVMe SSD Read/Write Degradation", "OS fails to mount root partition during Deep Learning training session. Shifted to Server Room for sector recovery.", FaultPriority.HIGH),
            (rep_f109_2, lab3.id, "SMVITM-FLT-2026-F109-02", "CPU Cooler Fan Bearing Wear", "Excessive acoustic noise and thermal throttling during AI model compilation. Awaiting replacement cooler fan.", FaultPriority.MEDIUM),
            (rep_f109_3, lab3.id, "SMVITM-FLT-2026-F109-03", "Motherboard CMOS & Display Output Issue", "No HDMI video output signal detected on dual monitors. Transferred to Server Room repair workstation.", FaultPriority.HIGH)
        ]

        for asset_obj, lab_id, flt_num, title, desc, prio in faults_spec:
            f = FaultReport(
                report_number=flt_num,
                title=title,
                fault_category="Hardware",
                asset_id=asset_obj.id,
                lab_id=lab_id,
                reported_by_id=u_instructor.id,
                priority=prio,
                description=desc,
                status=FaultStatus.IN_PROGRESS,
                is_safety_hazard=False,
                created_at=datetime(2026, 3, 15, 10, 30)
            )
            db.add(f)
            db.flush()

            # Create corresponding Repair Job
            rj = RepairJob(
                fault_id=f.id,
                technician_id=u_technician.id,
                status=FaultStatus.IN_PROGRESS,
                diagnosis="Hardware diagnostic confirmed server room inspection required. Parts tested with multimeter and diagnostic boot disk.",
                work_performed="Unit isolated in Central Server Room repair bay. Diagnostic benchmarks conducted.",
                created_at=datetime(2026, 3, 16, 9, 0)
            )
            db.add(rj)
            db.flush()

            # Add History
            h1 = FaultStatusHistory(
                fault_id=f.id,
                user_id=u_instructor.id,
                previous_status=None,
                new_status="Reported",
                action="Reported",
                reason=f"Logged during annual stock verification: {title}"
            )
            h2 = FaultStatusHistory(
                fault_id=f.id,
                user_id=u_technician.id,
                previous_status="Reported",
                new_status="In Progress",
                action="Assigned and Started",
                reason="Workstation moved to Server Room diagnostic bench"
            )
            db.add_all([h1, h2])

        db.flush()

        # =========================================================================
        # 7. REAL COMPLETED & PENDING TRANSFER REQUESTS
        # =========================================================================
        # 1) Shifted 30 PCs from CSE (F102) to Networks & Cloud Lab (F107, F108) on 09-07-2025
        tr1 = TransferRequest(
            request_number="TRF-20250709-001",
            source_lab_id=lab2.id,
            destination_lab_id=lab2.id,
            reason="Official inter-departmental relocation: 30 PCs shifted from CSE Dept (F102) to AIDS Dept (F107, F108) on 09-07-2025.",
            status=TransferStatus.COMPLETED,
            requires_hod_approval=True,
            requested_by_id=u_instructor.id,
            hod_approved_by_id=u_hod.id,
            hod_approval_status="Approved",
            quantity=30,
            created_at=datetime(2025, 7, 9, 10, 0),
            updated_at=datetime(2025, 7, 9, 15, 0)
        )
        # 2) Shifted 5 PCs from CSE (F101/A309) to AIDS on 09-07-2025
        tr2 = TransferRequest(
            request_number="TRF-20250709-002",
            source_lab_id=lab2.id,
            destination_lab_id=lab2.id,
            reason="Relocation of 5 PCs from CSE Dept (F101 - 4 PCs, A309 - 1 PC) to Networks & Cloud Lab on 09-07-2025.",
            status=TransferStatus.COMPLETED,
            requires_hod_approval=True,
            requested_by_id=u_instructor.id,
            hod_approved_by_id=u_hod.id,
            hod_approval_status="Approved",
            quantity=5,
            created_at=datetime(2025, 7, 9, 11, 0),
            updated_at=datetime(2025, 7, 9, 16, 0)
        )
        # 3) Shifted 16 PCs from AIDS to Placement Lab F110 on 09-07-2025
        tr3 = TransferRequest(
            request_number="TRF-20250709-003",
            source_lab_id=lab2.id,
            destination_lab_id=lab4.id,
            reason="Shifted 16 Acer Core i3 PCs from F107, F108 AIDS Dept to Placement Lab F110 for campus drive prep on 09-07-2025.",
            status=TransferStatus.COMPLETED,
            requires_hod_approval=True,
            requested_by_id=u_instructor.id,
            hod_approved_by_id=u_hod.id,
            hod_approval_status="Approved",
            quantity=16,
            created_at=datetime(2025, 7, 9, 12, 0),
            updated_at=datetime(2025, 7, 9, 17, 0)
        )
        # 4) Shifted 1 PC to AIDS HOD on 11-03-2026
        tr4 = TransferRequest(
            request_number="TRF-20260311-001",
            source_lab_id=lab4.id,
            destination_lab_id=fac1.id,
            reason="Shifted 1 Acer Core i5 PC (ex-CSE A307) from Placement Lab F110 to AIDS HOD Cabin on 11-03-2026.",
            status=TransferStatus.COMPLETED,
            requires_hod_approval=True,
            requested_by_id=u_instructor.id,
            hod_approved_by_id=u_hod.id,
            hod_approval_status="Approved",
            quantity=1,
            created_at=datetime(2026, 3, 11, 14, 0),
            updated_at=datetime(2026, 3, 11, 16, 30)
        )
        # 5) Pending Relocation: 1 PC shifted from F110 to AIML HOD on 20-03-2026
        tr5 = TransferRequest(
            request_number="TRF-20260320-001",
            source_lab_id=lab4.id,
            destination_lab_id=fac1.id,
            reason="Inter-cabin allocation: 1 PC Core 2 Duo shifted from F110 to AIML HOD on 20-03-2026 awaiting final HOD sign-off.",
            status=TransferStatus.PENDING_APPROVAL,
            requires_hod_approval=True,
            requested_by_id=u_instructor.id,
            quantity=1,
            created_at=datetime(2026, 3, 20, 11, 0)
        )
        db.add_all([tr1, tr2, tr3, tr4, tr5])
        db.flush()

        # =========================================================================
        # 8. TIMETABLE SCHEDULE
        # =========================================================================
        slots = [
            TimetableSlot(
                lab_id=lab1.id,
                day_of_week="Monday",
                start_time="09:00",
                end_time="11:00",
                subject="Core Programming & DSA Lab",
                batch_or_class="AIDS 3rd Sem - Batch A",
                instructor_name="Chitrakala",
                is_maintenance=False
            ),
            TimetableSlot(
                lab_id=lab2.id,
                day_of_week="Monday",
                start_time="11:15",
                end_time="13:15",
                subject="Cloud Virtualization & Networks Lab",
                batch_or_class="AIDS 5th Sem - Batch B",
                instructor_name="Chitrakala",
                is_maintenance=False
            ),
            TimetableSlot(
                lab_id=lab3.id,
                day_of_week="Tuesday",
                start_time="09:00",
                end_time="12:00",
                subject="Deep Learning & Computer Vision Lab",
                batch_or_class="AIDS 7th Sem - Batch A",
                instructor_name="Chitrakala",
                is_maintenance=False
            ),
            TimetableSlot(
                lab_id=lab2.id,
                day_of_week="Wednesday",
                start_time="14:00",
                end_time="16:00",
                subject="Server Room Preventive Diagnostic Maintenance",
                batch_or_class="Technician Team",
                instructor_name="Technician",
                is_maintenance=True,
                notes="Diagnostic check on PSU and RAM modules in server room."
            ),
            TimetableSlot(
                lab_id=lab4.id,
                day_of_week="Thursday",
                start_time="10:00",
                end_time="13:00",
                subject="Placement Aptitude & Coding Assessment",
                batch_or_class="Final Year AI & DS",
                instructor_name="Chitrakala",
                is_maintenance=False
            )
        ]
        db.add_all(slots)
        db.flush()

        # =========================================================================
        # 9. NOTIFICATIONS
        # =========================================================================
        notifs = [
            Notification(
                user_id=u_technician.id,
                role=UserRole.TECHNICIAN,
                title="5 Workstations In Server Room Under Repair",
                message="Stock Verification Alert: 2 PCs from F107 and 3 PCs from F109 are currently undergoing repair in the server room.",
                link="/faults"
            ),
            Notification(
                user_id=u_hod.id,
                role=UserRole.HOD,
                title="Stock Verification Sign-off & Transfer Request",
                message="Transfer request TRF-20260320-001 (F110 to AIML HOD) is awaiting your institutional review.",
                link="/transfers"
            ),
            Notification(
                user_id=u_instructor.id,
                role=UserRole.LAB_INSTRUCTOR,
                title="Annual Stock Verification Records Loaded",
                message="Official stock register for F106, F107, F108, F109, and F110 successfully synchronized with the central database.",
                link="/inventory"
            )
        ]
        db.add_all(notifs)
        db.commit()

        logger.info("SMVITM genuine stock database seeding completed successfully!")

    except Exception as e:
        db.rollback()
        logger.error(f"Error seeding stock database: {e}")
        import traceback
        traceback.print_exc()
        raise e
    finally:
        db.close()


def ensure_exchange_accounts():
    """Safely adds Lab B HOD & External HOD accounts to existing DBs without modifying existing records."""
    db: Session = SessionLocal()
    try:
        demo_pwd_hash = get_password_hash("Demo@123")
        lab2 = db.query(Laboratory).filter(Laboratory.id == 2).first()
        changed = False

        if not db.query(User).filter(User.email == "hod.lab2@sode-edu.in").first():
            u_hod2 = User(
                email="hod.lab2@sode-edu.in",
                full_name="HOD (Lab B / CSE)",
                hashed_password=demo_pwd_hash,
                role=UserRole.HOD,
                department_id=2 if db.query(Department).filter(Department.id == 2).first() else 1,
                phone_number="+91 98450 77889",
                is_active=True,
                created_at=datetime.utcnow(),
            )
            if lab2:
                u_hod2.assigned_labs = [lab2]
            db.add(u_hod2)
            changed = True

        if not db.query(User).filter(User.email == "external.hod@sode-edu.in").first():
            u_ext = User(
                email="external.hod@sode-edu.in",
                full_name="External HOD",
                hashed_password=demo_pwd_hash,
                role=UserRole.EXTERNAL_HOD,
                department_id=None,
                phone_number="+91 98450 88990",
                is_active=True,
                created_at=datetime.utcnow(),
            )
            db.add(u_ext)
            changed = True

        if changed:
            db.commit()
            logger.info("Added missing Lab Exchange HOD accounts safely.")
    except Exception as e:
        db.rollback()
        logger.warning(f"Note checking exchange accounts: {e}")
    finally:
        db.close()


def ensure_master_workflow_examples():
    """
    Safely seeds realistic worked examples across ALL workflows (Master Records + Warranty/Guarantee,
    Internal & External Exchanges, Cost Comparisons, Principal Funding Proposals, Movement/Overdue Tracking,
    Supplier Delivery Tracking, and E-Waste Pipeline) ONLY if empty — preserving all existing data.
    """
    from datetime import timedelta
    from app.models.models import (
        ExchangeType, ExchangeStatus, LabExchangeRequest, ExchangeMessage, ExchangeStatusHistory,
        RepairPurchaseComparison, FundingProposal, EquipmentMovement, EquipmentMovementUpdate,
        EWasteItem, EWasteStatus, EWasteCategory,
    )

    db: Session = SessionLocal()
    try:
        now = datetime.utcnow()
        u_hod1 = db.query(User).filter(User.email == "hod.aids@sode-edu.in").first() or db.query(User).filter(User.role == UserRole.HOD).first()
        u_hod2 = db.query(User).filter(User.email == "hod.lab2@sode-edu.in").first()
        u_ext = db.query(User).filter(User.email == "external.hod@sode-edu.in").first()
        u_inst = db.query(User).filter(User.role == UserRole.LAB_INSTRUCTOR).first()
        u_prin = db.query(User).filter(User.role == UserRole.PRINCIPAL).first()
        u_srv = db.query(User).filter(User.role == UserRole.SERVER).first()
        lab1 = db.query(Laboratory).filter(Laboratory.id == 1).first()
        lab2 = db.query(Laboratory).filter(Laboratory.id == 2).first()
        assets = db.query(Asset).order_by(Asset.id.asc()).limit(5).all()

        # 1. Master Equipment Records: Supplier, Purchase, Separate Warranty & Guarantee Examples
        if len(assets) >= 3 and not assets[0].supplier_name:
            assets[0].supplier_name = "Dell Technologies India Pvt Ltd"
            assets[0].supplier_contact_person = "Rohan Kulkarni"
            assets[0].supplier_phone = "+91 80 4120 9900"
            assets[0].supplier_email = "enterprise.support@dell.example"
            assets[0].po_or_invoice_number = "PO-SMVITM-2025-101"
            assets[0].purchase_date = assets[0].purchase_date or (now - timedelta(days=180))
            assets[0].purchase_cost = assets[0].purchase_cost or 82000.0
            assets[0].warranty_available = True
            assets[0].warranty_start_date = now - timedelta(days=180)
            assets[0].warranty_expiry = now + timedelta(days=545)
            assets[0].warranty_duration = "2 Years Onsite ProSupport"
            assets[0].guarantee_available = True
            assets[0].guarantee_start_date = now - timedelta(days=180)
            assets[0].guarantee_end_date = now + timedelta(days=185)
            assets[0].guarantee_duration = "1 Year Replacement Guarantee"
            assets[0].service_centre_details = "Dell Authorized Service Partner, Udupi / Mangalore"
            assets[0].condition = assets[0].condition or "Working"
            assets[0].location_status = assets[0].location_status or "Assigned to Laboratory"
            assets[0].current_custodian = "Lab Instructor (F106)"

            assets[1].supplier_name = "HP Enterprise Solutions India"
            assets[1].supplier_phone = "+91 80 2550 4411"
            assets[1].po_or_invoice_number = "PO-SMVITM-2024-044"
            assets[1].purchase_date = assets[1].purchase_date or (now - timedelta(days=715))
            assets[1].purchase_cost = assets[1].purchase_cost or 64000.0
            assets[1].warranty_available = True
            assets[1].warranty_expiry = now + timedelta(days=12)  # Expiring Soon
            assets[1].warranty_duration = "2 Years Comprehensive"
            assets[1].guarantee_available = True
            assets[1].guarantee_end_date = now - timedelta(days=350)  # Expired Guarantee
            assets[1].guarantee_duration = "1 Year Standard Guarantee"
            assets[1].condition = assets[1].condition or "Working"
            assets[1].location_status = assets[1].location_status or "Assigned to Laboratory"

            assets[2].supplier_name = "Cisco Systems India"
            assets[2].po_or_invoice_number = "PO-SMVITM-2023-018"
            assets[2].purchase_date = assets[2].purchase_date or (now - timedelta(days=1150))
            assets[2].purchase_cost = assets[2].purchase_cost or 48500.0
            assets[2].warranty_available = True
            assets[2].warranty_expiry = now - timedelta(days=60)  # Expired Warranty
            assets[2].warranty_duration = "3 Years Hardware"
            assets[2].guarantee_available = False
            assets[2].service_centre_details = "Bantakal Authorized Tech Care"

        # 2. Sample Internal & External Lab Exchanges
        if db.query(LabExchangeRequest).count() == 0 and u_hod1 and u_hod2 and lab1 and lab2:
            ex1 = LabExchangeRequest(
                request_number="EXCH-INT-DEMO-001",
                exchange_type=ExchangeType.INTERNAL,
                sender_hod_id=u_hod1.id,
                sender_hod_name=u_hod1.full_name,
                sending_lab_id=lab1.id,
                receiving_lab_id=lab2.id,
                receiving_hod_id=u_hod2.id,
                receiving_hod_decision="Accepted",
                receiving_hod_remarks="Approved for direct internal exchange without Principal escalation.",
                requires_principal_approval=False,
                equipment_name="Dual-Band Wi-Fi 6 Access Points",
                quantity=2,
                reason="Workshop network expansion for practical examination batch.",
                additional_message="Please shift from F106 rack to F107 cabinet before 9:00 AM.",
                required_date=(now + timedelta(days=2)).strftime("%Y-%m-%d"),
                status=ExchangeStatus.COMPLETED,
                assigned_instructor_id=u_inst.id if u_inst else None,
                forwarded_to_instructor_by_id=u_hod1.id,
                forwarded_to_instructor_at=now - timedelta(days=1),
                hod_instructions="Verify MAC tags and mount cleanly in Lab 2.",
                instructor_availability="Available",
                instructor_notes="Shifted and verified connectivity in Lab 2.",
                instructor_confirmed_at=now - timedelta(hours=12),
                completed_at=now - timedelta(hours=6),
            )
            db.add(ex1)
            db.flush()
            db.add_all([
                ExchangeMessage(exchange_id=ex1.id, sender_id=u_hod1.id, sender_name=u_hod1.full_name, sender_role="HOD", recipient_role="HOD", action_tag="Internal Request", message="Requesting 2 Wi-Fi 6 APs for Cloud Lab batch."),
                ExchangeMessage(exchange_id=ex1.id, sender_id=u_hod2.id, sender_name=u_hod2.full_name, sender_role="HOD", recipient_role="LAB_INSTRUCTOR", action_tag="Forwarded Direct", message="Direct HOD transfer approved; Lab Instructor please coordinate transfer."),
                ExchangeStatusHistory(exchange_id=ex1.id, user_id=u_hod1.id, user_name=u_hod1.full_name, user_role="HOD", previous_status=None, new_status=ExchangeStatus.COMPLETED.value, action="Example Direct Internal Exchange Completed", remarks="Verified end-to-end."),
            ])

            ex2 = LabExchangeRequest(
                request_number="EXCH-EXT-DEMO-001",
                exchange_type=ExchangeType.EXTERNAL,
                sender_hod_id=u_ext.id if u_ext else u_hod2.id,
                sender_hod_name=u_ext.full_name if u_ext else "External HOD",
                external_institution_name="SMVITM CSE Department",
                external_department_or_lab="CSE Research & IoT Lab",
                external_hod_name="HOD (CSE)",
                external_contact_info="external.hod@sode-edu.in",
                our_hod_id=u_hod1.id,
                origin_scope="Other Dept Within College",
                purpose="Inter-Department AI & Robotics Hackathon",
                requires_principal_approval=True,
                equipment_name="NVIDIA Jetson Orin Nano Kits",
                quantity=2,
                reason="Required for edge-vision inference demonstration during department event.",
                additional_message="Will return within 5 working days with signed custody sheet.",
                required_date=(now + timedelta(days=4)).strftime("%Y-%m-%d"),
                status=ExchangeStatus.APPROVED_BY_PRINCIPAL,
                forwarded_to_principal_by_id=u_hod1.id,
                forwarded_to_principal_at=now - timedelta(hours=10),
                hod_recommendation="Recommended with 5-day return undertaking.",
                principal_id=u_prin.id if u_prin else None,
                principal_decision="Approved",
                principal_decision_message="Sanctioned by Principal for academic event. Our HOD may now instruct Lab Instructor.",
                principal_decided_at=now - timedelta(hours=3),
            )
            db.add(ex2)
            db.flush()
            db.add_all([
                ExchangeMessage(exchange_id=ex2.id, sender_id=ex2.sender_hod_id, sender_name=ex2.sender_hod_name, sender_role="EXTERNAL_HOD", recipient_role="HOD", action_tag="External Request", message="Requesting 2 Jetson Orin Nano kits for AI Hackathon."),
                ExchangeMessage(exchange_id=ex2.id, sender_id=u_prin.id if u_prin else u_hod1.id, sender_name=u_prin.full_name if u_prin else "Principal", sender_role="PRINCIPAL", recipient_role="HOD", action_tag="Principal Approved", message="Approved for 5 working days with equipment return custody slip."),
                ExchangeStatusHistory(exchange_id=ex2.id, user_id=u_prin.id if u_prin else u_hod1.id, user_name=u_prin.full_name if u_prin else "Principal", user_role="PRINCIPAL", previous_status=ExchangeStatus.PENDING_PRINCIPAL_APPROVAL.value, new_status=ExchangeStatus.APPROVED_BY_PRINCIPAL.value, action="Approved by Principal", remarks="Ready for HOD to instruct Lab Instructor."),
            ])

            ex3 = LabExchangeRequest(
                request_number="EXCH-EXT-DEMO-002",
                exchange_type=ExchangeType.EXTERNAL,
                sender_hod_id=u_ext.id if u_ext else u_hod2.id,
                sender_hod_name=u_ext.full_name if u_ext else "External HOD",
                external_institution_name="NMAMIT Nitte",
                external_department_or_lab="Data Science Computing Lab",
                external_hod_name="Dr. External Collaborator",
                external_contact_info="ds.lab@external.edu",
                our_hod_id=u_hod1.id,
                origin_scope="External Institution",
                purpose="Joint Faculty FDP Workshop",
                requires_principal_approval=True,
                equipment_name="High-Lumen Laser Projector",
                quantity=1,
                reason="Workshop keynote presentation backup unit.",
                additional_message="Awaiting Our HOD initial review & Principal permission decision.",
                required_date=(now + timedelta(days=7)).strftime("%Y-%m-%d"),
                status=ExchangeStatus.NEW_REQUEST,
            )
            db.add(ex3)
            db.flush()
            db.add(ExchangeStatusHistory(exchange_id=ex3.id, user_id=ex3.sender_hod_id, user_name=ex3.sender_hod_name, user_role="EXTERNAL_HOD", previous_status=None, new_status=ExchangeStatus.NEW_REQUEST.value, action="External Request Received", remarks="New request awaiting HOD review."))

        # 3. Sample Cost Comparison & Principal Funding Proposals
        if db.query(RepairPurchaseComparison).count() == 0 and u_srv and assets:
            cmp1 = RepairPurchaseComparison(
                comparison_number="CMP-DEMO-2026-01",
                asset_id=assets[2].id if len(assets) > 2 else assets[0].id,
                prepared_by_id=u_srv.id,
                current_condition="Beyond Repair",
                original_purchase_price=48500.0,
                purchase_date_str=(now - timedelta(days=1150)).strftime("%Y-%m-%d"),
                equipment_age_str="3.1 Years",
                warranty_status_str="Warranty Expired",
                previous_repair_expenses=8500.0,
                current_repair_quotation=28000.0,
                spare_parts_cost=6500.0,
                service_charges=2500.0,
                transport_charges=1000.0,
                total_repair_cost=38000.0,
                estimated_repair_days=14,
                expected_usable_life_repair="1 Year",
                repair_warranty="3 Months Service Only",
                new_equipment_name="Cisco Catalyst 2960X Managed 24-Port Switch",
                new_brand_model="Cisco WS-C2960X-24TS-L",
                new_supplier_name="Cisco Systems India",
                new_supplier_contact="+91 80 4411 2233",
                new_quotation_amount=46000.0,
                new_additional_costs=4500.0,
                new_installation_cost=1500.0,
                total_new_cost=52000.0,
                expected_delivery_days=7,
                new_warranty_duration="3 Years Hardware Replacement",
                new_guarantee_duration="1 Year Onsite",
                cost_difference=14000.0,
                recommended_option="Purchase New Equipment",
                reason_for_recommendation="Repair cost (INR 38,000) exceeds 73% of a brand-new unit with 3-year warranty.",
            )
            db.add(cmp1)
            db.flush()

            p1 = FundingProposal(
                proposal_number="PROP-DEMO-2026-01",
                comparison_id=cmp1.id,
                asset_id=cmp1.asset_id,
                department_id=1,
                lab_id=lab1.id if lab1 else 1,
                prepared_by_id=u_srv.id,
                equipment_name="Cisco Catalyst 2960X Managed Switch (Replacement)",
                reason="Core rack switch power rail damaged; out of warranty.",
                existing_condition="Beyond Repair",
                original_purchase_info="INR 48,500 (Out of Warranty)",
                supplier_manufacturer_info="Cisco Systems India",
                warranty_guarantee_status="Warranty Expired",
                repair_cost_estimate=38000.0,
                new_purchase_estimate=52000.0,
                recommended_option="Purchase New Equipment",
                amount_requested=52000.0,
                store_recommendation="Recommend new purchase (3Y warranty vs INR 38,000 short-life repair).",
                status="Pending Principal Approval",
            )
            p2 = FundingProposal(
                proposal_number="PROP-DEMO-2026-02",
                asset_id=assets[0].id,
                department_id=1,
                lab_id=lab1.id if lab1 else 1,
                prepared_by_id=u_srv.id,
                equipment_name="15kVA Online UPS Battery Bank Refresh",
                reason="Backup runtime dropped below 10 minutes during power outage drill.",
                existing_condition="Repair Required",
                repair_cost_estimate=22000.0,
                new_purchase_estimate=95000.0,
                recommended_option="Repair Existing Equipment",
                amount_requested=22000.0,
                store_recommendation="Replace 16 SMF batteries in existing healthy UPS chassis.",
                status="Executed",
                principal_id=u_prin.id if u_prin else None,
                approved_option="Approved for Repair",
                approved_amount=21500.0,
                principal_remarks="Sanctioned up to INR 21,500 with old battery buyback.",
                decided_at=now - timedelta(days=3),
                executed_by_id=u_srv.id,
                actual_expenditure=21200.0,
                execution_notes="Batteries installed and load-tested for 45 mins.",
                executed_at=now - timedelta(days=1),
            )
            db.add_all([p1, p2])

        # 4. Sample Equipment Tracking & Movement (1 Overdue Alert + 1 Confirmed Return)
        if db.query(EquipmentMovement).count() == 0 and u_srv and assets:
            mv_asset = assets[1] if len(assets) > 1 else assets[0]
            mv1 = EquipmentMovement(
                tracking_id="TRK-DEMO-OVERDUE-01",
                asset_id=mv_asset.id,
                movement_type="Paid Repair",
                from_location=mv_asset.laboratory.name if mv_asset.laboratory else "Core Computing Lab",
                to_location="Apex Authorized Hardware Centre, Udupi",
                from_lab_id=mv_asset.lab_id,
                responsible_person="Apex Service Engineer",
                handed_over_by_id=u_srv.id,
                handed_over_by_name=u_srv.full_name,
                service_centre_name="Apex Authorized Hardware Centre",
                service_phone="+91 820 252 3344",
                handover_reason="Motherboard voltage regulator diagnostics",
                condition_at_handover="Repair Required",
                handover_at=now - timedelta(days=9),
                expected_return_date=now - timedelta(days=4),  # Intentionally overdue for visibility
                original_expected_return_date=now - timedelta(days=4),
                service_stage="Awaiting Spare Parts",
                status="At Service Centre",
                return_confirmed=False,
            )
            mv_asset.location_status = "At Technician / Service Centre"
            mv_asset.expected_return_date = mv1.expected_return_date
            mv2 = EquipmentMovement(
                tracking_id="TRK-DEMO-RETURNED-01",
                asset_id=assets[0].id,
                movement_type="Warranty Service",
                from_location=assets[0].laboratory.name if assets[0].laboratory else "Core Computing Lab",
                to_location="Dell ProSupport Onsite Bench",
                from_lab_id=assets[0].lab_id,
                responsible_person="Dell ProSupport Engineer",
                handed_over_by_id=u_srv.id,
                handed_over_by_name=u_srv.full_name,
                received_by_id=u_inst.id if u_inst else u_srv.id,
                received_by_name=u_inst.full_name if u_inst else u_srv.full_name,
                service_centre_name="Dell Technologies India",
                handover_reason="Thermal paste & cooling fan warranty service",
                condition_at_handover="Working",
                handover_at=now - timedelta(days=12),
                expected_return_date=now - timedelta(days=10),
                actual_return_at=now - timedelta(days=10),
                service_stage="Returned to Lab",
                condition_after_return="Working",
                work_completed="Cooling fan module replaced free under ProSupport warranty.",
                actual_repair_cost=0.0,
                is_working_confirmed=True,
                return_confirmed=True,
                status="Returned",
            )
            db.add_all([mv1, mv2])
            db.flush()
            db.add_all([
                EquipmentMovementUpdate(movement_id=mv1.id, user_id=u_srv.id, user_name=u_srv.full_name, stage="Handed Over", notes="Logged gate pass and dispatched unit."),
                EquipmentMovementUpdate(movement_id=mv1.id, user_id=u_srv.id, user_name=u_srv.full_name, stage="Awaiting Spare Parts", notes="Vendor awaiting VRM IC shipment."),
                EquipmentMovementUpdate(movement_id=mv2.id, user_id=u_inst.id if u_inst else u_srv.id, user_name=u_inst.full_name if u_inst else "Lab Instructor", stage="Returned to Lab", notes="Confirmed working after warranty fan replacement."),
            ])

        # 5. Sample E-Waste Pipeline Items (Recommended -> Awaiting Principal -> Dispatched)
        if db.query(EWasteItem).count() == 0 and lab1 and u_inst and u_srv:
            ew1 = EWasteItem(
                batch_number="EW-2026-REC-001",
                item_name="Obsolete 17-inch LCD Monitor (F106-MON-09)",
                category=EWasteCategory.DISPLAYS,
                lab_id=lab1.id,
                serial_number="CN-0V4921-64180-89B",
                estimated_weight_kg=4.2,
                hazardous_substances="CCFL Backlight Mercury, PCB Lead",
                reason_for_condemnation="Panel vertical burnout and power board short; unserviceable.",
                damage_details="Screen cracked internally & inverter PCB burnt.",
                condition_at_recommendation="Beyond Repair",
                status=EWasteStatus.RECOMMENDED,
                recommended_by_id=u_inst.id,
                recommended_date=now - timedelta(days=2),
                requires_principal_approval=True,
            )
            ew2 = EWasteItem(
                batch_number="EW-2026-PRN-001",
                item_name="Degraded 12V 26Ah SMF UPS Batteries (Set of 4)",
                category=EWasteCategory.BATTERIES,
                lab_id=lab2.id if lab2 else lab1.id,
                estimated_weight_kg=34.0,
                hazardous_substances="Lead Plates, Sulfuric Acid Electrolyte",
                reason_for_condemnation="Zero charge retention after 4 years continuous operation.",
                damage_details="Swollen casing verified by Store In-charge.",
                condition_at_recommendation="Beyond Repair",
                status=EWasteStatus.PENDING_PRINCIPAL,
                recommended_by_id=u_inst.id,
                recommended_date=now - timedelta(days=5),
                store_reviewed_by_id=u_srv.id,
                store_review_notes="Verified swollen cells; forwarded for Principal disposal approval.",
                store_reviewed_at=now - timedelta(days=3),
                forwarded_to_principal_at=now - timedelta(days=3),
                requires_principal_approval=True,
            )
            ew3 = EWasteItem(
                batch_number="EW-2026-DSP-001",
                item_name="Condemned Core-2-Duo Desktop Chassis (2 Units)",
                category=EWasteCategory.COMPUTING,
                lab_id=lab1.id,
                estimated_weight_kg=16.5,
                hazardous_substances="Lead Solder, Capacitor Dielectrics",
                reason_for_condemnation="Legacy 10-year-old hardware condemned under Green Audit.",
                status=EWasteStatus.DISPATCHED,
                recommended_by_id=u_inst.id,
                recommended_date=now - timedelta(days=20),
                store_reviewed_by_id=u_srv.id,
                store_reviewed_at=now - timedelta(days=18),
                approved_by_id=u_prin.id if u_prin else u_srv.id,
                approval_notes="Approved in Q4 Disposal Committee",
                approval_date=now - timedelta(days=15),
                recycler_name="KSPCB Authorized E-Waste Recycler",
                recycler_license_no="KSPCB/CPCB/EW-2026/8492",
                gate_pass_number="GP-KSPCB-2026-041",
                salvage_value=1850.0,
                disposal_method="Certified KSPCB Recycling",
                responsible_person=u_srv.full_name,
                disposal_date=now - timedelta(days=12),
            )
            db.add_all([ew1, ew2, ew3])

        # 6. Sample Purchase Requests & Delivery Tracking Examples
        from app.models.models import PurchaseRequestType, PurchaseStatusHistory
        if db.query(PurchaseRequest).count() == 0 and u_srv and lab1:
            pr1 = PurchaseRequest(
                request_number="REQ-DEMO-2026-01",
                request_type=PurchaseRequestType.NEW_PURCHASE,
                item_name="27-inch IPS Full HD Lab Monitors",
                description="Anti-glare dual-input IPS displays for AI Workstation bench upgrades.",
                category="Peripherals",
                lab_id=lab1.id,
                quantity=4,
                unit="Units",
                estimated_unit_cost=14500.0,
                estimated_total_cost=58000.0,
                estimated_cost=58000.0,
                justification="Four bench monitors suffered panel flicker beyond warranty.",
                requested_by_id=u_srv.id,
                supplier_name="Dell Technologies India Pvt Ltd",
                supplier_contact="+91 80 4120 9900",
                quotation_ref="QT-DELL-2026-309",
                status=PurchaseStatus.PENDING_APPROVAL,
                quantity_outstanding=4,
            )
            pr2 = PurchaseRequest(
                request_number="REQ-DEMO-2026-02",
                request_type=PurchaseRequestType.REPLENISHMENT,
                item_name="TP-Link Omada Wi-Fi 6 Ceiling APs",
                description="High-density wireless APs for Networks & Cloud Lab.",
                category="Network",
                lab_id=lab2.id if lab2 else lab1.id,
                quantity=2,
                unit="Units",
                estimated_unit_cost=11000.0,
                estimated_total_cost=22000.0,
                estimated_cost=22000.0,
                justification="Upgrade lab wireless testbed.",
                requested_by_id=u_srv.id,
                supplier_name="NetTech Enterprise Partners",
                quotation_ref="QT-NT-2026-114",
                status=PurchaseStatus.ORDERED,
                hod_approved_by_id=u_hod1.id if u_hod1 else None,
                hod_approval_status="Approved",
                principal_approved_by_id=u_prin.id if u_prin else None,
                principal_approval_status="Approved",
                po_number="PO-SMVITM-2026-108",
                ordered_by_id=u_srv.id,
                ordered_at=now - timedelta(days=2),
                ordered_cost=22000.0,
                quantity_outstanding=2,
                delivery_status="In Transit",
                tracking_number="AWB-SMVITM-8821",
                courier_details="BlueDart Institutional Logistics",
                supplier_dispatch_date=(now - timedelta(days=1)).strftime("%Y-%m-%d"),
            )
            db.add_all([pr1, pr2])
            db.flush()
            db.add_all([
                PurchaseStatusHistory(purchase_id=pr1.id, user_id=u_srv.id, new_status=PurchaseStatus.PENDING_APPROVAL.value, action="Purchase Request Created by Store In-charge", reason="Awaiting HOD / Principal approval."),
                PurchaseStatusHistory(purchase_id=pr2.id, user_id=u_srv.id, previous_status=PurchaseStatus.APPROVED.value, new_status=PurchaseStatus.ORDERED.value, action="PO Placed & In Transit", reason="PO-SMVITM-2026-108 dispatched via BlueDart (AWB-SMVITM-8821)."),
            ])
        else:
            ordered_pr = db.query(PurchaseRequest).filter(PurchaseRequest.status == PurchaseStatus.ORDERED).first()
            if ordered_pr and not ordered_pr.delivery_status:
                ordered_pr.delivery_status = "In Transit"
                ordered_pr.tracking_number = "AWB-SMVITM-8821"
                ordered_pr.courier_details = "BlueDart Institutional Logistics"
                ordered_pr.supplier_dispatch_date = (now - timedelta(days=1)).strftime("%Y-%m-%d")

        # 7. Server Purchase Usage Breakdown (Purchased: Used vs Not Used in Store) & Detailed Repair Part Examples
        from app.models.models import GoodsReceiptRecord
        if u_srv and lab1:
            pr3 = db.query(PurchaseRequest).filter(PurchaseRequest.request_number == "REQ-DEMO-2026-03").first()
            if not pr3:
                pr3 = PurchaseRequest(
                    request_number="REQ-DEMO-2026-03",
                    request_type=PurchaseRequestType.NEW_PURCHASE,
                    item_name="HP EliteDesk 800 G9 Mini Workstation",
                    description="Compact Core i7 bench workstations received into Central Store; 1 deployed to F106 Lab, 2 held Unused in Store reserve.",
                    category="Computing",
                    lab_id=lab1.id,
                    quantity=3,
                    unit="Units",
                    estimated_unit_cost=58000.0,
                    estimated_total_cost=174000.0,
                    estimated_cost=174000.0,
                    justification="Batch procurement for AI & DS lab expansion & immediate standby reserve.",
                    requested_by_id=u_srv.id,
                    supplier_name="HP Enterprise Solutions India",
                    supplier_contact="+91 80 2550 4411",
                    quotation_ref="QT-HP-2026-508",
                    status=PurchaseStatus.RECEIVED,
                    hod_approved_by_id=u_hod1.id if u_hod1 else None,
                    hod_approval_status="Approved",
                    principal_approved_by_id=u_prin.id if u_prin else None,
                    principal_approval_status="Approved",
                    po_number="PO-SMVITM-2026-112",
                    ordered_by_id=u_srv.id,
                    ordered_at=now - timedelta(days=18),
                    ordered_cost=174000.0,
                    quantity_received=3,
                    quantity_outstanding=0,
                    delivery_status="Delivered to Institution",
                    actual_arrival_date=now - timedelta(days=8),
                    inspection_status="Passed Inspection",
                    installation_status="1 Installed in Lab / 2 Stored in Central Store",
                    warranty_duration="3 Years HP Onsite",
                    guarantee_duration="1 Year Replacement",
                )
                db.add(pr3)
                db.flush()
                db.add_all([
                    GoodsReceiptRecord(
                        purchase_id=pr3.id,
                        received_by_id=u_srv.id,
                        quantity_received=3,
                        condition_received="Satisfactory / Working",
                        notes="All 3 units inspected cleanly; 1 deployed to F106 and 2 kept unused in Central Store.",
                    ),
                    PurchaseStatusHistory(
                        purchase_id=pr3.id,
                        user_id=u_srv.id,
                        previous_status=PurchaseStatus.ORDERED.value,
                        new_status=PurchaseStatus.RECEIVED.value,
                        action="Goods Received & Inspected",
                        reason="PO-SMVITM-2026-112 received into Central Store (3 units).",
                    ),
                ])

            store_specs = [
                ("SMVITM-AIDS-STORE-PR3-01", "HP EliteDesk 800 G9 Mini #1 (Store Reserve)", "Available in Store", "Central Store", "Central Store Shelf B-04", False),
                ("SMVITM-AIDS-STORE-PR3-02", "HP EliteDesk 800 G9 Mini #2 (Awaiting Lab Setup)", "Installation Pending", "Central Store", "Central Store Bay B-05", False),
                ("SMVITM-AIDS-LAB1-PR3-03", "HP EliteDesk 800 G9 Mini #3 (F106 Bench)", "Assigned to Laboratory", "Lab Instructor (F106)", "F106 Row 1 Bench 14", True),
            ]
            for acode, aname, loc_stat, cust, spot, is_used_unit in store_specs:
                if not db.query(Asset).filter(Asset.asset_id == acode).first():
                    db.add(Asset(
                        asset_id=acode,
                        name=aname,
                        category="Computing",
                        serial_number=f"SN-{acode[-6:]}",
                        manufacturer="HP Enterprise",
                        brand="HP",
                        model="EliteDesk 800 G9 Mini",
                        department_id=lab1.department_id,
                        lab_id=lab1.id,
                        location_in_lab=spot,
                        purchase_date=now - timedelta(days=8),
                        purchase_cost=58000.0,
                        total_purchase_cost=58000.0,
                        po_or_invoice_number="PO-SMVITM-2026-112",
                        purchase_ref_number="REQ-DEMO-2026-03",
                        supplier_name="HP Enterprise Solutions India",
                        supplier_phone="+91 80 2550 4411",
                        service_centre_details="HP Authorized Enterprise Care, Mangalore",
                        warranty_available=True,
                        warranty_start_date=now - timedelta(days=8),
                        warranty_expiry=now + timedelta(days=1085),
                        warranty_duration="3 Years HP Onsite",
                        guarantee_available=True,
                        guarantee_start_date=now - timedelta(days=8),
                        guarantee_end_date=now + timedelta(days=357),
                        guarantee_duration="1 Year Replacement",
                        condition="Working",
                        location_status=loc_stat,
                        current_custodian=cust,
                        status=AssetStatus.WORKING,
                        qr_code=f"ASSET:{acode}",
                        installation_date=(now - timedelta(days=5)) if is_used_unit else None,
                    ))

            # Add rich repair history + replaced part examples so Server sees repaired parts & non-working parts clearly
            u_tech_or_srv = db.query(User).filter(User.role == UserRole.TECHNICIAN).first() or u_srv
            if assets and u_inst and not db.query(FaultReport).filter(FaultReport.report_number == "SMVITM-FLT-HIST-01").first():
                f_hist1 = FaultReport(
                    report_number="SMVITM-FLT-HIST-01",
                    title="Memory & NVMe Storage Upgrade / Replacement",
                    fault_category="Hardware",
                    asset_id=assets[0].id,
                    lab_id=assets[0].lab_id,
                    reported_by_id=u_inst.id,
                    priority=FaultPriority.MEDIUM,
                    description="Original DIMM stick failed memory stress check and SSD showed bad sectors.",
                    status=FaultStatus.CLOSED,
                    condition_reported="Repair Required",
                    warranty_verified=True,
                    warranty_covered=True,
                    service_provider_name="Dell ProSupport Partner",
                    repair_workflow_stage="Returned & Verified",
                    created_at=now - timedelta(days=45),
                )
                db.add(f_hist1)
                db.flush()
                rj1 = RepairJob(
                    fault_id=f_hist1.id,
                    technician_id=u_tech_or_srv.id,
                    status=FaultStatus.CLOSED,
                    diagnosis="Faulty 16GB RAM stick & degraded 512GB NVMe SSD confirmed via diagnostics.",
                    work_performed="Replaced 16GB DDR4 RAM Module and 512GB NVMe SSD; OS image restored cleanly.",
                    repair_cost=0.0,
                    completion_time=now - timedelta(days=42),
                    is_verified=True,
                    verified_at=now - timedelta(days=41),
                )
                db.add(rj1)
                db.flush()
                db.add_all([
                    RepairPartItem(repair_id=rj1.id, part_name="16GB DDR4-3200 RAM Module", part_number="DELL-RAM-16G", quantity=1, unit_cost=3800.0, created_at=now - timedelta(days=42)),
                    RepairPartItem(repair_id=rj1.id, part_name="512GB M.2 NVMe PCIe SSD", part_number="DELL-NVME-512", quantity=1, unit_cost=4200.0, created_at=now - timedelta(days=42)),
                ])

            f107_asset = db.query(Asset).filter(Asset.asset_id == "SMVITM-AIDS-F107-I5-F102-29").first()
            if f107_asset and u_inst and not db.query(FaultReport).filter(FaultReport.report_number == "SMVITM-FLT-HIST-02").first():
                if not f107_asset.brand:
                    f107_asset.brand = f107_asset.manufacturer or "Acer"
                if not f107_asset.supplier_name:
                    f107_asset.supplier_name = "Acer India Institutional Partners"
                f_hist2 = FaultReport(
                    report_number="SMVITM-FLT-HIST-02",
                    title="CMOS Battery & CPU Thermal Compound Service",
                    fault_category="Hardware",
                    asset_id=f107_asset.id,
                    lab_id=f107_asset.lab_id,
                    reported_by_id=u_inst.id,
                    priority=FaultPriority.LOW,
                    description="System clock resetting on cold boot; preventive thermal service performed.",
                    status=FaultStatus.RESOLVED,
                    condition_reported="Repair Required",
                    repair_workflow_stage="Completed",
                    created_at=now - timedelta(days=90),
                )
                db.add(f_hist2)
                db.flush()
                rj2 = RepairJob(
                    fault_id=f_hist2.id,
                    technician_id=u_tech_or_srv.id,
                    status=FaultStatus.RESOLVED,
                    diagnosis="Depleted CR2032 CMOS cell and dried heatsink paste.",
                    work_performed="Replaced CMOS CR2032 cell and reapplied Arctic thermal compound.",
                    repair_cost=450.0,
                    completion_time=now - timedelta(days=88),
                    is_verified=True,
                    verified_at=now - timedelta(days=88),
                )
                db.add(rj2)
                db.flush()
                db.add(RepairPartItem(repair_id=rj2.id, part_name="CR2032 CMOS Battery & Thermal Paste", part_number="CMOS-THM-01", quantity=1, unit_cost=450.0, created_at=now - timedelta(days=88)))

            open_psu_fault = db.query(FaultReport).filter(FaultReport.report_number == "SMVITM-FLT-2026-F107-01").first()
            if open_psu_fault and open_psu_fault.repair_job and not open_psu_fault.repair_job.parts_requested:
                open_psu_fault.repair_job.parts_requested = "500W 80+ Bronze PSU Power Supply Module"

        # Backfill defect_count for assets with existing historical faults (non-destructive)
        for asset_row in db.query(Asset).filter(Asset.defect_count == 0).all():
            f_cnt = db.query(FaultReport).filter(FaultReport.asset_id == asset_row.id).count()
            if f_cnt > 0:
                asset_row.defect_count = f_cnt

        # Non-destructive example pool for Equipment Usage & Individual Allocations (7 total, 5 used, 2 remaining)
        kb_bulk = db.query(BulkInventory).filter(BulkInventory.name == "USB Keyboards").first()
        if not kb_bulk and lab1:
            kb_bulk = BulkInventory(
                name="USB Keyboards",
                category="Peripherals",
                department_id=lab1.department_id or 1,
                lab_id=lab1.id,
                total_quantity=7,
                working_quantity=7,
                damaged_quantity=0,
                missing_quantity=0,
                under_repair_quantity=0,
                min_threshold=2,
                qr_code=f"BULK:{lab1.id}:USB_KEYBOARDS"
            )
            db.add(kb_bulk)
            db.flush()
            stations = [
                ("KB-UNIT-01", "Faculty Desk - Ms. Kavya R", "Bench F107-01"),
                ("KB-UNIT-02", "Student Terminal 02", "Bench F107-02"),
                ("KB-UNIT-03", "Student Terminal 03", "Bench F107-03"),
                ("KB-UNIT-04", "Student Terminal 04", "Bench F107-04"),
                ("KB-UNIT-05", "Student Terminal 05", "Bench F107-05"),
            ]
            for eq_code, person, loc in stations:
                db.add(EquipmentAllocationRecord(
                    allocation_code=f"ALLOC-SEED-{eq_code}",
                    equipment_id_code=eq_code,
                    equipment_name="USB Keyboards",
                    bulk_id=kb_bulk.id,
                    lab_id=lab1.id,
                    assigned_to_person=person,
                    assigned_department="AI & Data Science",
                    assigned_location=loc,
                    allocated_date=now - timedelta(days=12),
                    condition="Working",
                    availability_status="In Use",
                    notes="Allocated active workstation unit",
                    allocated_by_id=u_srv.id if u_srv else None,
                ))

        # Backfill Lab vs Classroom vs Facility room_type non-destructively
        for l_row in db.query(Laboratory).all():
            low_n = f"{l_row.name or ''} {l_row.code or ''}".lower()
            if "classroom" in low_n or "cls" in low_n:
                l_row.room_type = "Classroom"
            elif "cabin" in low_n or "fac" in low_n:
                l_row.room_type = "Facility"
            elif not getattr(l_row, "room_type", None):
                l_row.room_type = "Lab"

        # Seed worked example Computer Sets (PC-001 & PC-002) with linked components (Point 3)
        if lab1 and not db.query(Asset).filter(Asset.is_computer_set == True).first():
            for set_idx, set_code in enumerate(["PC-001", "PC-002"], start=1):
                parent_id_str = f"SMVITM-AIDS-LAB1-SET-{set_code}"
                if not db.query(Asset).filter(Asset.asset_id == parent_id_str).first():
                    p_set = Asset(
                        asset_id=parent_id_str,
                        name=f"Computer Set {set_code}",
                        category="IT and Computing Assets",
                        manufacturer="Dell OptiPlex 7090",
                        model="Computer Set Bundle",
                        department_id=lab1.department_id or 1,
                        lab_id=lab1.id,
                        location_in_lab=f"Row 1, {set_code}",
                        purchase_date=now - timedelta(days=400),
                        purchase_cost=58000.0,
                        warranty_expiry=now + timedelta(days=320),
                        status=AssetStatus.WORKING,
                        condition="Working",
                        location_status="Assigned to Laboratory",
                        tracking_type="Individual Asset",
                        expected_lifespan_years=5.0,
                        is_computer_set=True,
                        computer_set_code=set_code,
                        component_role="Computer Set",
                        qr_code=f"ASSET:{parent_id_str}",
                        is_active=True,
                    )
                    db.add(p_set)
                    db.flush()
                    for role_lbl, tag_lbl, comp_cost in [
                        ("PC/CPU", "CPU", 38000.0),
                        ("Monitor", "MON", 12000.0),
                        ("Keyboard", "KBD", 1200.0),
                        ("Mouse", "MSE", 800.0),
                        ("Power Cable", "PWR", 450.0),
                    ]:
                        cid = f"SMVITM-{set_code}-{tag_lbl}"
                        if not db.query(Asset).filter(Asset.asset_id == cid).first():
                            db.add(Asset(
                                asset_id=cid,
                                name=f"{set_code} {role_lbl}",
                                category="IT and Computing Assets",
                                manufacturer="Dell / Logitech",
                                department_id=lab1.department_id or 1,
                                lab_id=lab1.id,
                                location_in_lab=f"{set_code} ({role_lbl})",
                                purchase_date=now - timedelta(days=400),
                                purchase_cost=comp_cost,
                                warranty_expiry=now + timedelta(days=320),
                                status=AssetStatus.WORKING,
                                condition="Working",
                                location_status="Assigned to Laboratory",
                                tracking_type="Individual Asset",
                                expected_lifespan_years=5.0,
                                is_computer_set=False,
                                parent_asset_id=p_set.id,
                                computer_set_code=set_code,
                                component_role=role_lbl,
                                qr_code=f"ASSET:{cid}",
                                is_active=True,
                            ))

        # Ensure CSE destination laboratories exist for External Lab Exchange (idempotent, never wipes data)
        cse_dept = db.query(Department).filter(Department.code == "CSE").first()
        if cse_dept:
            for lab_code, lab_name, lab_room, lab_type, lab_desc in [
                (
                    "CSE-LAB-05",
                    "Placement Lab (Computer Lab-09)",
                    "Computer Lab-09, CSE Block",
                    "Lab",
                    "Department of Computer Science and Engineering placement & practical laboratory (CSE-LAB-05).",
                ),
                (
                    "CSE-FAC-03",
                    "Department of Computer Science",
                    "CSE Department Facility (CSE-FAC-03)",
                    "Facility",
                    "Department of Computer Science and Engineering facility & equipment center (CSE-FAC-03).",
                ),
            ]:
                if not db.query(Laboratory).filter(Laboratory.code == lab_code).first():
                    db.add(
                        Laboratory(
                            name=lab_name,
                            code=lab_code,
                            department_id=cse_dept.id,
                            room_number=lab_room,
                            room_type=lab_type,
                            description=lab_desc,
                            qr_code=f"LAB-{lab_code}",
                            is_active=True,
                        )
                    )
            db.flush()

        db.commit()
        logger.info("Master workflow example records ensured safely.")
    except Exception as e:
        db.rollback()
        logger.warning(f"Note ensuring master workflow examples: {e}")
    finally:
        db.close()

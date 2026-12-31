"""care team"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4bb2185e26d"
down_revision: str | None = "5c1d7e20ab93"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ROW_DEFAULTS = [
    ("medicines", "food_timing"),
    ("medicines", "refill_reminder_sent"),
    ("papers", "hospital"),
    ("papers", "doctor_name"),
    ("papers", "checked_by_staff"),
    ("papers", "decision_note"),
    ("users", "workplace"),
    ("users", "licence_number"),
    ("users", "is_approved"),
]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS cube")
    op.execute("CREATE EXTENSION IF NOT EXISTS earthdistance")
    op.rename_table("discharges", "papers")
    op.execute("ALTER INDEX ix_discharges_patient_id RENAME TO ix_papers_patient_id")

    op.create_table(
        "products",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("strength", sa.String(length=30), nullable=False),
        sa.Column("match_key", sa.String(length=120), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", "strength"),
    )
    op.create_index(op.f("ix_products_match_key"), "products", ["match_key"], unique=False)
    op.create_table(
        "care_tasks",
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "blood_pressure",
                "blood_sugar",
                "dressing",
                name="checkkind",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("instructions", sa.String(length=300), nullable=False),
        sa.Column("every_days", sa.Integer(), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("reminded_on", sa.Date(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("every_days >= 1", name="every_days_positive"),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_care_tasks_patient_id"), "care_tasks", ["patient_id"], unique=False)
    op.create_table(
        "health_records",
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("uploaded_by", sa.Uuid(), nullable=True),
        sa.Column(
            "kind",
            sa.Enum(
                "lab_report",
                "scan",
                "prescription",
                "other",
                name="recordkind",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=80), nullable=False),
        sa.Column("hospital", sa.String(length=120), nullable=False),
        sa.Column("taken_on", sa.Date(), nullable=False),
        sa.Column("file_key", sa.String(length=200), nullable=False),
        sa.Column("content_type", sa.String(length=50), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_health_records_patient_id"), "health_records", ["patient_id"], unique=False
    )
    op.create_table(
        "patient_profiles",
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("blood_group", sa.String(length=3), nullable=False),
        sa.Column("allergies", sa.JSON(), nullable=False),
        sa.Column("conditions", sa.JSON(), nullable=False),
        sa.Column(
            "diet",
            sa.Enum(
                "anything",
                "eggetarian",
                "vegetarian",
                "jain",
                "vegan",
                name="diet",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("emergency_name", sa.String(length=80), nullable=False),
        sa.Column("emergency_phone", sa.String(length=20), nullable=False),
        sa.Column("emergency_token", sa.String(length=64), nullable=True),
        sa.Column("breakfast_at", sa.Time(), nullable=False),
        sa.Column("lunch_at", sa.Time(), nullable=False),
        sa.Column("dinner_at", sa.Time(), nullable=False),
        sa.Column("address", sa.String(length=200), nullable=False),
        sa.Column("latitude", sa.Double(), nullable=True),
        sa.Column("longitude", sa.Double(), nullable=True),
        sa.Column("systolic_limit", sa.Integer(), nullable=True),
        sa.Column("diastolic_limit", sa.Integer(), nullable=True),
        sa.Column("sugar_low_limit", sa.Integer(), nullable=True),
        sa.Column("sugar_high_limit", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("patient_id"),
        sa.UniqueConstraint("emergency_token"),
    )
    op.create_table(
        "pharmacies",
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("address", sa.String(length=200), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("pin_code", sa.String(length=6), nullable=False),
        sa.Column("latitude", sa.Double(), nullable=False),
        sa.Column("longitude", sa.Double(), nullable=False),
        sa.Column("opens_at", sa.Time(), nullable=False),
        sa.Column("closes_at", sa.Time(), nullable=False),
        sa.Column("delivers", sa.Boolean(), nullable=False),
        sa.Column("is_listed", sa.Boolean(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("api_key_hash", sa.String(length=64), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("api_key_hash"),
        sa.UniqueConstraint("owner_id"),
    )
    op.create_index(op.f("ix_pharmacies_pin_code"), "pharmacies", ["pin_code"], unique=False)
    op.create_index(
        "ix_pharmacies_place",
        "pharmacies",
        [sa.literal_column("ll_to_earth(latitude, longitude)")],
        unique=False,
        postgresql_using="gist",
    )
    op.create_table(
        "readings",
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by", sa.Uuid(), nullable=True),
        sa.Column(
            "kind",
            sa.Enum(
                "blood_pressure",
                "blood_sugar",
                "dressing",
                name="checkkind",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("systolic", sa.Integer(), nullable=True),
        sa.Column("diastolic", sa.Integer(), nullable=True),
        sa.Column("pulse", sa.Integer(), nullable=True),
        sa.Column("sugar_mg_dl", sa.Integer(), nullable=True),
        sa.Column(
            "sugar_moment",
            sa.Enum(
                "before_food",
                "after_food",
                "any_time",
                name="sugarmoment",
                native_enum=False,
                length=20,
            ),
            nullable=True,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_readings_patient_time", "readings", ["patient_id", "measured_at"], unique=False
    )
    op.create_table(
        "dressing_changes",
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by", sa.Uuid(), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pain", sa.Integer(), nullable=False),
        sa.Column("signs", sa.JSON(), nullable=False),
        sa.Column("note", sa.String(length=300), nullable=False),
        sa.Column("photo_key", sa.String(length=200), nullable=True),
        sa.Column("photo_type", sa.String(length=50), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["care_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_dressing_changes_patient_id"), "dressing_changes", ["patient_id"], unique=False
    )
    op.create_index(
        op.f("ix_dressing_changes_task_id"), "dressing_changes", ["task_id"], unique=False
    )
    op.create_table(
        "pharmacy_orders",
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("pharmacy_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "asked",
                "ready",
                "not_available",
                "collected",
                "cancelled",
                name="orderstatus",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("lines", sa.JSON(), nullable=False),
        sa.Column("delivery_address", sa.String(length=200), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_pharmacy_orders_patient_id"), "pharmacy_orders", ["patient_id"], unique=False
    )
    op.create_index(
        op.f("ix_pharmacy_orders_pharmacy_id"), "pharmacy_orders", ["pharmacy_id"], unique=False
    )
    op.create_table(
        "pharmacy_stock",
        sa.Column("product_id", sa.BigInteger(), nullable=False),
        sa.Column("pharmacy_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("price_paise", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("product_id", "pharmacy_id"),
    )
    op.create_index(
        op.f("ix_pharmacy_stock_pharmacy_id"), "pharmacy_stock", ["pharmacy_id"], unique=False
    )
    op.create_table(
        "stock_imports",
        sa.Column("pharmacy_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("waiting", "done", "failed", name="importstatus", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("file_key", sa.String(length=200), nullable=False),
        sa.Column("rows_saved", sa.Integer(), nullable=False),
        sa.Column("rows_skipped", sa.Integer(), nullable=False),
        sa.Column("problem", sa.String(length=200), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_stock_imports_pharmacy_id"), "stock_imports", ["pharmacy_id"], unique=False
    )
    op.add_column("care_invites", sa.Column("access_days", sa.Integer(), nullable=True))
    op.add_column("care_links", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "medicines",
        sa.Column(
            "food_timing",
            sa.Enum(
                "any_time",
                "before_food",
                "with_food",
                "after_food",
                name="foodtiming",
                native_enum=False,
                length=20,
            ),
            nullable=False,
            server_default="any_time",
        ),
    )
    op.add_column("medicines", sa.Column("paper_id", sa.Uuid(), nullable=True))
    op.add_column(
        "medicines",
        sa.Column("refill_reminder_sent", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_foreign_key(
        "medicines_paper_id_fkey", "medicines", "papers", ["paper_id"], ["id"], ondelete="SET NULL"
    )
    op.execute("UPDATE medicines SET food_timing = 'with_food' WHERE with_food")
    op.drop_column("medicines", "with_food")
    op.add_column("medicines", sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True))
    op.execute(
        # The old app did not write down when a medicine stopped. The last dose is the best guess.
        "UPDATE medicines SET stopped_at = COALESCE((SELECT max(created_at) FROM dose_logs "
        "WHERE dose_logs.medicine_id = medicines.id), created_at) WHERE NOT is_active"
    )
    op.drop_index("ix_medicines_patient_active", table_name="medicines")
    op.drop_column("medicines", "is_active")
    op.create_index("ix_medicines_patient_stopped", "medicines", ["patient_id", "stopped_at"])
    op.add_column("papers", sa.Column("uploaded_by", sa.Uuid(), nullable=True))
    op.add_column(
        "papers", sa.Column("hospital", sa.String(length=120), nullable=False, server_default="")
    )
    op.add_column(
        "papers", sa.Column("doctor_name", sa.String(length=80), nullable=False, server_default="")
    )
    op.add_column(
        "papers",
        sa.Column("checked_by_staff", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "papers",
        sa.Column("decision_note", sa.String(length=300), nullable=False, server_default=""),
    )
    op.create_foreign_key(
        "papers_uploaded_by_fkey", "papers", "users", ["uploaded_by"], ["id"], ondelete="SET NULL"
    )
    op.add_column(
        "users", sa.Column("workplace", sa.String(length=120), nullable=False, server_default="")
    )
    op.add_column(
        "users",
        sa.Column("licence_number", sa.String(length=40), nullable=False, server_default=""),
    )
    op.add_column(
        "users", sa.Column("is_approved", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.alter_column("users", "email", existing_type=sa.VARCHAR(length=254), nullable=True)
    op.alter_column("users", "password_hash", existing_type=sa.VARCHAR(length=255), nullable=True)
    fill_existing_rows()


def fill_existing_rows() -> None:
    op.execute("UPDATE users SET is_approved = true WHERE role IN ('patient', 'family')")
    op.execute(
        """
        INSERT INTO patient_profiles (
            patient_id, blood_group, allergies, conditions, diet, phone, emergency_name,
            emergency_phone, breakfast_at, lunch_at, dinner_at, address
        )
        SELECT id, '', '[]', '[]', 'anything', '', '', '', '08:00', '13:00', '21:00', ''
        FROM users WHERE role = 'patient'
        """
    )
    # The app always sends these values, so the database defaults were only for old rows.
    for table, column in OLD_ROW_DEFAULTS:
        op.alter_column(table, column, server_default=None)


def downgrade() -> None:
    op.alter_column("users", "password_hash", existing_type=sa.VARCHAR(length=255), nullable=False)
    op.alter_column("users", "email", existing_type=sa.VARCHAR(length=254), nullable=False)
    op.drop_column("users", "is_approved")
    op.drop_column("users", "licence_number")
    op.drop_column("users", "workplace")
    op.drop_constraint("papers_uploaded_by_fkey", "papers", type_="foreignkey")
    op.drop_column("papers", "decision_note")
    op.drop_column("papers", "checked_by_staff")
    op.drop_column("papers", "doctor_name")
    op.drop_column("papers", "hospital")
    op.drop_column("papers", "uploaded_by")
    op.add_column(
        "medicines", sa.Column("with_food", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.add_column(
        "medicines", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true())
    )
    op.execute("UPDATE medicines SET is_active = false WHERE stopped_at IS NOT NULL")
    op.alter_column("medicines", "is_active", server_default=None)
    op.drop_index("ix_medicines_patient_stopped", table_name="medicines")
    op.drop_column("medicines", "stopped_at")
    op.create_index("ix_medicines_patient_active", "medicines", ["patient_id", "is_active"])
    op.execute("UPDATE medicines SET with_food = true WHERE food_timing = 'with_food'")
    op.alter_column("medicines", "with_food", server_default=None)
    op.drop_constraint("medicines_paper_id_fkey", "medicines", type_="foreignkey")
    op.drop_column("medicines", "refill_reminder_sent")
    op.drop_column("medicines", "paper_id")
    op.drop_column("medicines", "food_timing")
    op.drop_column("care_links", "expires_at")
    op.drop_column("care_invites", "access_days")
    op.drop_index(op.f("ix_stock_imports_pharmacy_id"), table_name="stock_imports")
    op.drop_table("stock_imports")
    op.drop_index(op.f("ix_pharmacy_stock_pharmacy_id"), table_name="pharmacy_stock")
    op.drop_table("pharmacy_stock")
    op.drop_index(op.f("ix_pharmacy_orders_pharmacy_id"), table_name="pharmacy_orders")
    op.drop_index(op.f("ix_pharmacy_orders_patient_id"), table_name="pharmacy_orders")
    op.drop_table("pharmacy_orders")
    op.drop_index(op.f("ix_dressing_changes_task_id"), table_name="dressing_changes")
    op.drop_index(op.f("ix_dressing_changes_patient_id"), table_name="dressing_changes")
    op.drop_table("dressing_changes")
    op.drop_index("ix_readings_patient_time", table_name="readings")
    op.drop_table("readings")
    op.drop_index("ix_pharmacies_place", table_name="pharmacies", postgresql_using="gist")
    op.drop_index(op.f("ix_pharmacies_pin_code"), table_name="pharmacies")
    op.drop_table("pharmacies")
    op.drop_table("patient_profiles")
    op.drop_index(op.f("ix_health_records_patient_id"), table_name="health_records")
    op.drop_table("health_records")
    op.drop_index(op.f("ix_care_tasks_patient_id"), table_name="care_tasks")
    op.drop_table("care_tasks")
    op.drop_index(op.f("ix_products_match_key"), table_name="products")
    op.drop_table("products")
    op.execute("ALTER INDEX ix_papers_patient_id RENAME TO ix_discharges_patient_id")
    op.rename_table("papers", "discharges")

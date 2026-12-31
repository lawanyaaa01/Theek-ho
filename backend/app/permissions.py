"""Role-based access control. The only place that says which role may do what."""

from enum import StrEnum

from app.models import Role


class Permission(StrEnum):
    USE_PATIENT_PAGES = "use_patient_pages"
    SEE_PATIENT_LIST = "see_patient_list"
    REGISTER_PATIENT = "register_patient"
    VIEW_PATIENT = "view_patient"
    EDIT_PROFILE = "edit_profile"
    ADD_PAPER = "add_paper"
    ADD_RECORD = "add_record"
    ADD_READING = "add_reading"
    PLAN_CARE = "plan_care"
    WRITE_NOTE = "write_note"
    SET_LIMITS = "set_limits"
    DECIDE_SERIOUS_CAUTION = "decide_serious_caution"
    MANAGE_PHARMACY = "manage_pharmacy"
    APPROVE_ACCOUNTS = "approve_accounts"


STAFF_PERMISSIONS = frozenset(
    {
        Permission.SEE_PATIENT_LIST,
        Permission.REGISTER_PATIENT,
        Permission.VIEW_PATIENT,
        Permission.EDIT_PROFILE,
        Permission.ADD_PAPER,
        Permission.ADD_RECORD,
        Permission.ADD_READING,
        Permission.PLAN_CARE,
    }
)

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.PATIENT: frozenset(
        {
            Permission.USE_PATIENT_PAGES,
            Permission.VIEW_PATIENT,
            Permission.EDIT_PROFILE,
            Permission.ADD_PAPER,
            Permission.ADD_RECORD,
            Permission.ADD_READING,
            Permission.PLAN_CARE,
        }
    ),
    Role.FAMILY: frozenset(
        {Permission.SEE_PATIENT_LIST, Permission.VIEW_PATIENT, Permission.ADD_READING}
    ),
    Role.STAFF: STAFF_PERMISSIONS,
    Role.DOCTOR: STAFF_PERMISSIONS
    | {Permission.WRITE_NOTE, Permission.SET_LIMITS, Permission.DECIDE_SERIOUS_CAUTION},
    Role.PHARMACIST: frozenset({Permission.MANAGE_PHARMACY}),
    Role.ADMIN: frozenset({Permission.APPROVE_ACCOUNTS}),
}

# These people see other people's data, so an admin checks who they are first.
NEEDS_APPROVAL = frozenset({Role.DOCTOR, Role.STAFF, Role.PHARMACIST})


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]

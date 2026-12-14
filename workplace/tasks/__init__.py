"""Task registry."""
from .monday_backlog import TASK as MONDAY_BACKLOG
from .new_hire_onboarding import TASK as NEW_HIRE_ONBOARDING
from .offsite_reschedule import TASK as OFFSITE_RESCHEDULE
from .vendor_invoice_dispute import TASK as VENDOR_INVOICE_DISPUTE

TASKS = {t.name: t for t in (OFFSITE_RESCHEDULE, VENDOR_INVOICE_DISPUTE, NEW_HIRE_ONBOARDING, MONDAY_BACKLOG)}

from enum import StrEnum


class SqlEnum(StrEnum):
    @classmethod
    def sql_list(cls) -> str:
        return "(" + ", ".join(f"'{m.value}'" for m in cls) + ")"


class LeadSource(SqlEnum):
    WEBSITE_FORM = "website_form"
    MINI_PROGRAM = "mini_program"
    EVENT = "event"
    REFERRAL = "referral"
    WALK_IN = "walk_in"
    PARTNER = "partner"
    OUTBOUND = "outbound"
    OTHER = "other"


class LeadStatus(SqlEnum):
    NEW = "new"
    ASSIGNED = "assigned"
    CONTACTING = "contacting"
    QUALIFIED = "qualified"
    CONVERTED = "converted"
    DISQUALIFIED = "disqualified"
    RECYCLED = "recycled"


class DisqualifyReason(SqlEnum):
    NO_DEMAND = "no_demand"
    UNREACHABLE = "unreachable"
    DUPLICATE = "duplicate"
    COMPETITOR = "competitor"
    OTHER = "other"

from enum import StrEnum


class SqlEnum(StrEnum):
    @classmethod
    def sql_list(cls) -> str:
        return "(" + ", ".join(f"'{m.value}'" for m in cls) + ")"


class ContractStatus(SqlEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    EXPIRED = "expired"
    TERMINATED = "terminated"


class EsignStatus(SqlEnum):
    NOT_STARTED = "not_started"
    PENDING = "pending"
    PARTIALLY_SIGNED = "partially_signed"
    SIGNED = "signed"
    REJECTED = "rejected"
    EXPIRED = "expired"
    REVOKED = "revoked"

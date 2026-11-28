from enum import StrEnum


class SqlEnum(StrEnum):
    @classmethod
    def sql_list(cls) -> str:
        return "(" + ", ".join(f"'{m.value}'" for m in cls) + ")"


class ItemType(SqlEnum):
    POLICY = "policy"
    INDUSTRY_NEWS = "industry_news"
    EVENT_NOTICE = "event_notice"
    OTHER = "other"


class ItemStatus(SqlEnum):
    EXTRACTED = "extracted"
    TAGGED = "tagged"
    SUMMARIZED = "summarized"
    IN_CHECK = "in_check"
    CHECKED = "checked"
    APPROVED = "approved"
    PUBLISHED = "published"
    REJECTED = "rejected"
    EXPIRED = "expired"
    DISCARDED = "discarded"
    PROCESSING_FAILED = "processing_failed"


class TagDimension(SqlEnum):
    POLICY_TYPE = "policy_type"
    INDUSTRY = "industry"
    REGION = "region"
    QUALIFICATION = "qualification"
    COMPANY_SIZE = "company_size"


class TagSource(SqlEnum):
    AI = "ai"
    HUMAN = "human"


class MatchStatus(SqlEnum):
    SUGGESTED = "suggested"
    CONFIRMED = "confirmed"
    REMOVED = "removed"

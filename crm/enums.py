from enum import StrEnum


class SqlEnum(StrEnum):
    @classmethod
    def sql_list(cls) -> str:
        return "(" + ", ".join(f"'{m.value}'" for m in cls) + ")"


class LifecycleStatus(SqlEnum):
    PROSPECT = "prospect"
    SIGNING = "signing"
    ACTIVE = "active"
    AT_RISK = "at_risk"
    CHURNED = "churned"


class StaffSize(SqlEnum):
    S1_20 = "s1_20"
    S21_50 = "s21_50"
    S51_200 = "s51_200"
    S201_500 = "s201_500"
    S500_PLUS = "s500_plus"

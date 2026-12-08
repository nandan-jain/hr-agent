from datetime import date

# Days per leave year, from hr_docs/leave_policy.txt and sabbatical_unpaid_leave_policy.txt
ALLOWANCES = {"casual": 8, "sick": 10, "earned": 18, "unpaid": 30}


def leave_year(day: date) -> int:
    """The leave year runs 1 April to 31 March; it's named by the year it starts in."""
    return day.year if day.month >= 4 else day.year - 1


def leave_year_range(year: int) -> tuple[date, date]:
    return date(year, 4, 1), date(year + 1, 3, 31)

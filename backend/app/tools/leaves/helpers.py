from app.schemas import LeaveRead

NO_APPLY = "This employee can't apply for leave."
NO_MANAGE = "This employee can't manage leave requests."


def describe_leave(lv: LeaveRead) -> str:
    return (
        f"{lv.leave_type} leave, {lv.start_date:%d %b %Y} to {lv.end_date:%d %b %Y} "
        f"({lv.days} day(s)): {lv.status}" + (f". Reason: {lv.reason}" if lv.reason else "")
    )

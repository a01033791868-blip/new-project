from datetime import date, timedelta

# 뉴스·보고서 등 조회 기간 최대 5년
MAX_NEWS_WINDOW_DAYS = 1825  # 5 * 365


def clamp_two_year_window(start: date, end: date) -> tuple[date, date]:
    """조회 기간을 오늘 기준 최대 5년 이내로 제한 (기능명은 호환용 유지)."""
    today = date.today()
    min_start = today - timedelta(days=MAX_NEWS_WINDOW_DAYS)
    if end > today:
        end = today
    if start < min_start:
        start = min_start
    if start > end:
        start = end
    return start, end

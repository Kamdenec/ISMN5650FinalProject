"""Business logic: turns stored reviews and snapshots into insights."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

RECENT_DAYS = 90
REVIEW_DECLINE_THRESHOLD = 0.3   # stars of difference between recent and older reviews
SNAPSHOT_DECLINE_THRESHOLD = 0.1  # stars of change in overall rating between snapshots


def parse_time(value):
    """Google timestamps look like 2025-03-01T14:22:10.123456Z. Returns naive UTC datetime."""
    return datetime.strptime(value[:19], "%Y-%m-%dT%H:%M:%S")


def _avg(values):
    return round(sum(values) / len(values), 2) if values else None


def star_breakdown(reviews):
    counts = {s: 0 for s in (5, 4, 3, 2, 1)}
    for r in reviews:
        counts[r["rating"]] = counts.get(r["rating"], 0) + 1
    total = len(reviews)
    return [
        {"stars": s, "count": c, "pct": round(c / total * 100) if total else 0}
        for s, c in counts.items()
    ]


def sample_reviews(reviews):
    """Newest review among the best (4-5 stars) and worst (1-2 stars)."""
    by_newest = sorted(reviews, key=lambda r: r["publish_time"], reverse=True)
    positive = next((r for r in sorted(by_newest, key=lambda r: -r["rating"]) if r["rating"] >= 4), None)
    negative = next((r for r in sorted(by_newest, key=lambda r: r["rating"]) if r["rating"] <= 2), None)
    return positive, negative


def monthly_review_trend(reviews):
    """Average stars of stored reviews per month, with change from the previous month."""
    buckets = defaultdict(list)
    for r in reviews:
        buckets[parse_time(r["publish_time"]).strftime("%Y-%m")].append(r["rating"])
    rows, prev = [], None
    for month in sorted(buckets):
        avg = _avg(buckets[month])
        change = round(avg - prev, 2) if prev is not None else None
        rows.append({"month": month, "avg": avg, "count": len(buckets[month]), "change": change})
        prev = avg
    return rows


def monthly_snapshot_trend(snapshots):
    """Overall Google rating at the end of each month we refreshed, with monthly change."""
    last_per_month = {}
    for s in snapshots:  # already ordered oldest -> newest
        if s["rating"] is not None:
            last_per_month[s["captured_at"][:7]] = s
    rows, prev = [], None
    for month in sorted(last_per_month):
        s = last_per_month[month]
        rating_change = round(s["rating"] - prev["rating"], 2) if prev else None
        count_change = s["review_count"] - prev["review_count"] if prev else None
        rows.append({"month": month, "rating": s["rating"], "review_count": s["review_count"],
                     "rating_change": rating_change, "count_change": count_change})
        prev = s
    return rows


def detect_trend(reviews, snapshots, now=None):
    """Decide whether a restaurant is declining, stable, or improving."""
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    cutoff = now - timedelta(days=RECENT_DAYS)
    recent = [r["rating"] for r in reviews if parse_time(r["publish_time"]) >= cutoff]
    older = [r["rating"] for r in reviews if parse_time(r["publish_time"]) < cutoff]

    if len(recent) >= 3 and len(older) >= 3:
        diff = _avg(recent) - _avg(older)
        threshold = REVIEW_DECLINE_THRESHOLD
        basis = (f"Reviews from the last {RECENT_DAYS} days average {_avg(recent)} stars "
                 f"versus {_avg(older)} for older reviews.")
    elif len(snapshots) >= 2 and snapshots[0]["rating"] is not None and snapshots[-1]["rating"] is not None:
        diff = snapshots[-1]["rating"] - snapshots[0]["rating"]
        threshold = SNAPSHOT_DECLINE_THRESHOLD
        basis = (f"The overall rating moved from {snapshots[0]['rating']} to "
                 f"{snapshots[-1]['rating']} since tracking began.")
    else:
        return {"status": "insufficient", "label": "Not enough data yet",
                "message": "Refresh this restaurant over several days or weeks to build a trend."}

    if diff <= -threshold:
        return {"status": "declining", "label": "Declining", "message": basis}
    if diff >= threshold:
        return {"status": "improving", "label": "Improving", "message": basis}
    return {"status": "stable", "label": "Stable", "message": basis}

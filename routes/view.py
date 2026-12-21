
from datetime import date, datetime, time, timedelta
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from tables.blog_view import BlogView
from tables.blog import Blog


router = APIRouter(
    prefix="/view",
    tags=["view"]
)


WEEKDAYS = [
    "شنبه",
    "یکشنبه",
    "دوشنبه",
    "سه‌شنبه",
    "چهارشنبه",
    "پنجشنبه",
    "جمعه"
]


def normalize_language(language: str) -> str:
    return (language or "all").strip().lower()


def validate_date_range(start_date, end_date):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date cannot be greater than end_date"
        )


def filter_by_weekday(views, weekday=None):
    if not weekday:
        return views

    weekday = weekday.strip()

    if weekday not in WEEKDAYS:
        raise HTTPException(
            status_code=400,
            detail="Invalid weekday. Use Persian weekday names."
        )

    return [
        view for view in views
        if WEEKDAYS[
            (view.viewed_at.weekday() + 2) % 7
        ] == weekday
    ]


def get_view_query(
    db: Session,
    start_date: date | None,
    end_date: date | None,
    language: str = "all"
):
    query = (
        db.query(BlogView)
        .join(Blog, Blog.id == BlogView.blog_id)
    )

    language = normalize_language(language)

    if language not in ("", "all"):
        query = query.filter(
            Blog.language == language
        )

    if start_date:
        query = query.filter(
            BlogView.viewed_at >= datetime.combine(
                start_date,
                time.min
            )
        )

    if end_date:
        query = query.filter(
            BlogView.viewed_at < datetime.combine(
                end_date + timedelta(days=1),
                time.min
            )
        )

    return query


def get_blog_query(db: Session, language: str):
    query = db.query(Blog)

    language = normalize_language(language)

    if language not in ("", "all"):
        query = query.filter(
            Blog.language == language
        )

    return query


def build_response(results):
    counts = [
        item["total_views"]
        for item in results
    ]

    return {
        "total_views": sum(counts),
        "highest_views": max(counts) if counts else 0,
        "lowest_views": min(counts) if counts else 0,
        "statistics": results
    }


def get_daily_data(
    db, start_date, end_date, language, weekday=None
):
    views = get_view_query(
        db, start_date, end_date, language
    ).all()

    views = filter_by_weekday(views, weekday)

    daily_counts = defaultdict(int)

    for view in views:
        view_date = view.viewed_at.date()
        daily_counts[view_date] += 1

    if start_date and end_date:
        current_date = start_date

        while current_date <= end_date:
            if (
                weekday is None
                or WEEKDAYS[(current_date.weekday() + 2) % 7] == weekday
            ):
                daily_counts[current_date] += 0

            current_date += timedelta(days=1)

    results = [
        {
            "date": str(view_date),
            "weekday": WEEKDAYS[
                (view_date.weekday() + 2) % 7
            ],
            "total_views": count
        }
        for view_date, count in sorted(daily_counts.items())
    ]

    response = build_response(results)

    response["highest_view_day"] = (
        max(results, key=lambda x: x["total_views"])
        if results else None
    )

    response["lowest_view_day"] = (
        min(results, key=lambda x: x["total_views"])
        if results else None
    )

    return response


def get_weekly_data(
    db, start_date, end_date, language, weekday=None
):
    views = get_view_query(
        db, start_date, end_date, language
    ).all()

    views = filter_by_weekday(views, weekday)

    weekly_counts = defaultdict(int)

    for view in views:
        viewed_date = view.viewed_at.date()

        days_since_saturday = (
            viewed_date.weekday() + 2
        ) % 7

        week_start = viewed_date - timedelta(
            days=days_since_saturday
        )

        weekly_counts[week_start] += 1

    if start_date and end_date:
        current_date = start_date

        while current_date <= end_date:
            if (
                weekday is None
                or WEEKDAYS[(current_date.weekday() + 2) % 7] == weekday
            ):
                days_since_saturday = (
                    current_date.weekday() + 2
                ) % 7

                week_start = current_date - timedelta(
                    days=days_since_saturday
                )

                weekly_counts[week_start] += 0

            current_date += timedelta(days=1)

    results = [
        {
            "week_start": str(week_start),
            "week_end": str(
                week_start + timedelta(days=6)
            ),
            "total_views": count
        }
        for week_start, count in sorted(weekly_counts.items())
    ]

    response = build_response(results)

    response["highest_view_week"] = (
        max(results, key=lambda x: x["total_views"])
        if results else None
    )

    response["lowest_view_week"] = (
        min(results, key=lambda x: x["total_views"])
        if results else None
    )

    return response


def get_yearly_data(
    db, start_date, end_date, language, weekday=None
):
    views = get_view_query(
        db, start_date, end_date, language
    ).all()

    views = filter_by_weekday(views, weekday)

    yearly_counts = defaultdict(int)

    for view in views:
        yearly_counts[view.viewed_at.year] += 1

    if start_date and end_date:
        for year in range(
            start_date.year,
            end_date.year + 1
        ):
            yearly_counts[year] += 0

    results = [
        {
            "year": year,
            "total_views": count
        }
        for year, count in sorted(yearly_counts.items())
    ]

    response = build_response(results)

    response["highest_view_year"] = (
        max(results, key=lambda x: x["total_views"])
        if results else None
    )

    response["lowest_view_year"] = (
        min(results, key=lambda x: x["total_views"])
        if results else None
    )

    return response


def get_blogs_statistics(
    db, start_date, end_date, language, weekday=None
):
    blogs = get_blog_query(db, language).all()

    views = get_view_query(
        db, start_date, end_date, language
    ).all()

    views = filter_by_weekday(views, weekday)

    blog_counts = defaultdict(int)

    for view in views:
        blog_counts[view.blog_id] += 1

    results = []

    for blog in blogs:
        results.append({
            "blog_id": blog.id,
            "title": blog.title,
            "language": blog.language,
            "total_views": blog_counts[blog.id]
        })

    results.sort(
        key=lambda item: item["total_views"],
        reverse=True
    )

    counts = [item["total_views"] for item in results]

    return {
        "total_blogs": len(results),
        "total_views": sum(counts),
        "average_views": (
            round(sum(counts) / len(counts), 2)
            if counts else 0
        ),
        "highest_views": max(counts) if counts else 0,
        "lowest_views": min(counts) if counts else 0,
        "most_viewed_blog": results[0] if results else None,
        "least_viewed_blog": (
            min(results, key=lambda x: x["total_views"])
            if results else None
        ),
        "blogs": results
    }


@router.get("/daily")
def get_daily_statistics(
    start_date: date | None = None,
    end_date: date | None = None,
    language: str = "all",
    weekday: str | None = None,
    db: Session = Depends(get_db)
):
    validate_date_range(start_date, end_date)

    response = get_daily_data(
        db, start_date, end_date, language, weekday
    )

    response["language"] = normalize_language(language)

    return response


@router.get("/weekly")
def get_weekly_statistics(
    start_date: date | None = None,
    end_date: date | None = None,
    language: str = "all",
    weekday: str | None = None,
    db: Session = Depends(get_db)
):
    validate_date_range(start_date, end_date)

    response = get_weekly_data(
        db, start_date, end_date, language, weekday
    )

    response["language"] = normalize_language(language)

    return response


@router.get("/yearly")
def get_yearly_statistics(
    start_date: date | None = None,
    end_date: date | None = None,
    language: str = "all",
    weekday: str | None = None,
    db: Session = Depends(get_db)
):
    validate_date_range(start_date, end_date)

    response = get_yearly_data(
        db, start_date, end_date, language, weekday
    )

    response["language"] = normalize_language(language)

    return response


@router.get("/list")
def get_view_list(
    start_date: date | None = None,
    end_date: date | None = None,
    language: str = "all",
    weekday: str | None = None,
    db: Session = Depends(get_db)
):
    validate_date_range(start_date, end_date)

    language = normalize_language(language)

    if weekday is not None:
        weekday = weekday.strip()

        if weekday not in WEEKDAYS:
            raise HTTPException(
                status_code=400,
                detail="Invalid weekday. Use Persian weekday names."
            )

    daily = get_daily_data(
        db, start_date, end_date, language, weekday
    )

    weekly = get_weekly_data(
        db, start_date, end_date, language, weekday
    )

    yearly = get_yearly_data(
        db, start_date, end_date, language, weekday
    )

    blogs = get_blogs_statistics(
        db, start_date, end_date, language, weekday
    )

    return {
        "language": language,
        "weekday": weekday,
        "daily": daily,
        "weekly": weekly,
        "yearly": yearly,
        "blogs": blogs
    }

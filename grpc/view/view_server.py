
from pathlib import Path
import sys

from concurrent import futures
from datetime import datetime, date, time, timedelta
from collections import defaultdict

import grpc

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database import SessionLocal
from tables.blog_view import BlogView
from tables.blog import Blog

import view_pb2
import view_pb2_grpc


WEEKDAYS = [
    "شنبه",
    "یکشنبه",
    "دوشنبه",
    "سه‌شنبه",
    "چهارشنبه",
    "پنجشنبه",
    "جمعه",
]


class ViewServer(view_pb2_grpc.ViewServiceServicer):

    # دریافت تاریخ میلادی
    def parse_gregorian_date(self, value):
        try:
            return date.fromisoformat(value.strip())
        except (ValueError, TypeError, AttributeError):
            raise ValueError(
                "Invalid Gregorian date. Format: YYYY-MM-DD"
            )

    # اعتبارسنجی درخواست
    def validate_request(self, request, context):

        if hasattr(request, "blog_id") and request.blog_id < 0:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "blog_id cannot be negative"
            )

        try:
            start_date = (
                self.parse_gregorian_date(request.start_date)
                if request.start_date else None
            )

            end_date = (
                self.parse_gregorian_date(request.end_date)
                if request.end_date else None
            )

            today = datetime.utcnow().date()

            if start_date and end_date and start_date > end_date:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "start_date cannot be greater than end_date"
                )

            if start_date and start_date > today:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "start_date cannot be in the future"
                )

            if end_date and end_date > today:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "end_date cannot be in the future"
                )

            return start_date, end_date

        except ValueError as error:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                str(error)
            )

    # اعتبارسنجی روز هفته
    def validate_weekday(self, request, context):

        weekday = getattr(request, "weekday", "") or ""
        weekday = weekday.strip()

        if weekday and weekday not in WEEKDAYS:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Invalid weekday. Use Persian weekday names."
            )

        return weekday

    # دریافت بازدیدها
    def get_views(self, db, request, start_date, end_date):

        query = db.query(BlogView)

        if hasattr(request, "blog_id") and request.blog_id > 0:
            query = query.filter(
                BlogView.blog_id == request.blog_id
            )

        if request.language:
            query = query.join(
                Blog,
                Blog.id == BlogView.blog_id
            ).filter(
                Blog.language == request.language.strip().lower()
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

        return query.all()

    # فقط یک بازدید برای هر بلاگ در هر روز
    def unique_daily_views(self, views):

        unique_views = {}

        for view in views:

            key = (
                view.blog_id,
                view.viewed_at.date()
            )

            if key not in unique_views:
                unique_views[key] = view

        return list(unique_views.values())

    def filter_by_weekday(self, views, weekday, context):

        weekday = (weekday or "").strip()

        if not weekday:
            return views

        if weekday not in WEEKDAYS:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "Invalid weekday. Use Persian weekday names."
            )

        return [
            view for view in views
            if WEEKDAYS[
                self.get_week_offset(view.viewed_at.date())
            ] == weekday
        ]

    def build_response(self, counts):

        response = view_pb2.ViewResponse()

        values = list(counts.values())

        if not values:
            return response

        response.total_views = sum(values)
        response.highest_views = max(values)
        response.lowest_views = min(values)
        response.average_view = sum(values) / len(values)

        return response

    def add_items(self, response, results):

        for item in results:
            response.items.add(
                date=item["date"],
                end_date=item["end_date"],
                weekday=item["weekday"],
                views=item["views"]
            )

    def get_week_offset(self, gregorian_date):
        return (gregorian_date.weekday() + 2) % 7

    def GetDailyViews(self, request, context):

        db = SessionLocal()

        try:
            start_date, end_date = self.validate_request(
                request, context
            )

            weekday = self.validate_weekday(request, context)

            views = self.get_views(
                db, request, start_date, end_date
            )

            views = self.unique_daily_views(views)

            views = self.filter_by_weekday(
                views, weekday, context
            )

            counts = defaultdict(int)

            for view in views:
                gregorian_date = view.viewed_at.date()
                counts[gregorian_date] += 1

            if start_date and end_date:
                current = start_date

                while current <= end_date:

                    if (
                        not weekday
                        or WEEKDAYS[
                            self.get_week_offset(current)
                        ] == weekday
                    ):
                        counts[current] += 0

                    current += timedelta(days=1)

            response = self.build_response(counts)

            results = []

            for day, count in counts.items():

                weekday_index = self.get_week_offset(day)

                results.append({
                    "date": day.strftime("%Y-%m-%d"),
                    "end_date": "",
                    "weekday": WEEKDAYS[weekday_index],
                    "views": count
                })

            results.sort(key=lambda x: x["date"])

            self.add_items(response, results)

            return response

        finally:
            db.close()

    def GetWeeklyViews(self, request, context):

        db = SessionLocal()

        try:
            start_date, end_date = self.validate_request(
                request, context
            )

            weekday = self.validate_weekday(request, context)

            views = self.get_views(
                db, request, start_date, end_date
            )

            views = self.unique_daily_views(views)

            views = self.filter_by_weekday(
                views, weekday, context
            )

            counts = defaultdict(int)

            for view in views:

                gregorian_date = view.viewed_at.date()

                offset = self.get_week_offset(gregorian_date)

                week_start = gregorian_date - timedelta(days=offset)

                counts[week_start] += 1

            if start_date and end_date:

                current = start_date

                while current <= end_date:

                    if (
                        not weekday
                        or WEEKDAYS[
                            self.get_week_offset(current)
                        ] == weekday
                    ):

                        offset = self.get_week_offset(current)

                        week_start = current - timedelta(days=offset)

                        counts[week_start] += 0

                    current += timedelta(days=1)

            response = self.build_response(counts)

            results = []

            for week_start, count in counts.items():

                week_end = week_start + timedelta(days=6)

                results.append({
                    "date": week_start.strftime("%Y-%m-%d"),
                    "end_date": week_end.strftime("%Y-%m-%d"),
                    "weekday": "شنبه",
                    "views": count
                })

            results.sort(key=lambda x: x["date"])

            self.add_items(response, results)

            return response

        finally:
            db.close()

    def GetYearlyViews(self, request, context):

        db = SessionLocal()

        try:
            start_date, end_date = self.validate_request(
                request, context
            )

            weekday = self.validate_weekday(request, context)

            views = self.get_views(
                db, request, start_date, end_date
            )

            views = self.unique_daily_views(views)

            views = self.filter_by_weekday(
                views, weekday, context
            )

            counts = defaultdict(int)

            for view in views:

                gregorian_date = view.viewed_at.date()

                counts[gregorian_date.year] += 1

            if start_date and end_date:

                first_year = start_date.year
                last_year = end_date.year

                for year in range(first_year, last_year + 1):
                    counts[year] += 0

            response = self.build_response(counts)

            results = []

            for year, count in counts.items():

                year_start = date(year, 1, 1)
                year_end = date(year, 12, 31)

                results.append({
                    "date": year_start.strftime("%Y-%m-%d"),
                    "end_date": year_end.strftime("%Y-%m-%d"),
                    "weekday": "",
                    "views": count
                })

            results.sort(key=lambda x: x["date"])

            self.add_items(response, results)

            return response

        finally:
            db.close()

    # آمار کلی بلاگ‌ها
    def GetBlogsStatistics(self, request, context):

        db = SessionLocal()

        try:
            start_date, end_date = self.validate_request(
                request, context
            )

            weekday = self.validate_weekday(request, context)

            today = datetime.utcnow().date()

            anchor_date = end_date or today

            if start_date and start_date > anchor_date:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "start_date cannot be greater than end_date"
                )

            week_offset = self.get_week_offset(anchor_date)

            week_start = anchor_date - timedelta(
                days=week_offset
            )

            year_start = date(anchor_date.year, 1, 1)

            blogs_query = db.query(Blog)

            if request.language:
                blogs_query = blogs_query.filter(
                    Blog.language == request.language.strip().lower()
                )

            blogs = blogs_query.order_by(Blog.id).all()

            views_query = db.query(BlogView).join(
                Blog,
                Blog.id == BlogView.blog_id
            )

            if request.language:
                views_query = views_query.filter(
                    Blog.language == request.language.strip().lower()
                )

            if start_date:
                views_query = views_query.filter(
                    BlogView.viewed_at >= datetime.combine(
                        start_date,
                        time.min
                    )
                )

            views_query = views_query.filter(
                BlogView.viewed_at < datetime.combine(
                    anchor_date + timedelta(days=1),
                    time.min
                )
            )

            views = views_query.all()

            views = self.unique_daily_views(views)

            views = self.filter_by_weekday(
                views, weekday, context
            )

            blog_views = defaultdict(list)
            daily_counts = defaultdict(int)

            for view in views:

                viewed_date = view.viewed_at.date()

                blog_views[view.blog_id].append(viewed_date)

                daily_counts[viewed_date] += 1

            response = view_pb2.BlogsStatisticsResponse()

            blog_totals = []

            # اگر تاریخ شروع وارد نشده باشد،
            # از اولین بازدید موجود در گزارش شروع می‌کنیم.
            if start_date:
                report_start = start_date

            elif views:
                report_start = min(
                    view.viewed_at.date() for view in views
                )

            else:
                report_start = anchor_date

            for blog in blogs:

                dates = blog_views.get(blog.id, [])

                total_views = len(dates)

                daily_views = sum(
                    1 for d in dates if d == anchor_date
                )

                weekly_views = sum(
                    1 for d in dates
                    if week_start <= d <= anchor_date
                )

                yearly_views = sum(
                    1 for d in dates
                    if year_start <= d <= anchor_date
                )

                # view_num برای تمام بلاگ‌ها
                # حتی بلاگ‌های بدون بازدید
                item = response.blogs.add(
                    blog_id=blog.id,
                    title=blog.title,
                    language=blog.language or "",
                    total_views=total_views,
                    daily_views=daily_views,
                    weekly_views=weekly_views,
                    yearly_views=yearly_views,
                    view_num=total_views
                )

                blog_daily_counts = defaultdict(int)

                for viewed_date in dates:
                    if report_start <= viewed_date <= anchor_date:
                        blog_daily_counts[viewed_date] += 1

                current = report_start

                while current <= anchor_date:

                    weekday_index = self.get_week_offset(current)

                    if (
                        weekday
                        and WEEKDAYS[weekday_index] != weekday
                    ):
                        current += timedelta(days=1)
                        continue

                    item.daily_statistics.add(
                        date=current.strftime("%Y-%m-%d"),
                        weekday=WEEKDAYS[weekday_index],
                        view_num=blog_daily_counts.get(
                            current, 0
                        )
                    )

                    current += timedelta(days=1)

                blog_totals.append({
                    "blog_id": blog.id,
                    "title": blog.title,
                    "language": blog.language or "",
                    "total_views": total_views
                })

            response.total_blogs = len(blogs)

            response.total_views = sum(
                item["total_views"] for item in blog_totals
            )

            if blogs:

                response.average_views = (
                    response.total_views / len(blogs)
                )

                highest = max(
                    blog_totals,
                    key=lambda x: (
                        x["total_views"],
                        -x["blog_id"]
                    )
                )

                lowest = min(
                    blog_totals,
                    key=lambda x: (
                        x["total_views"],
                        x["blog_id"]
                    )
                )

                response.highest_views = highest["total_views"]

                response.lowest_views = lowest["total_views"]

                response.most_viewed_blog.CopyFrom(
                    view_pb2.BlogStatisticsItem(
                        blog_id=highest["blog_id"],
                        title=highest["title"],
                        language=highest["language"],
                        total_views=highest["total_views"],
                        view_num=highest["total_views"]
                    )
                )

                response.least_viewed_blog.CopyFrom(
                    view_pb2.BlogStatisticsItem(
                        blog_id=lowest["blog_id"],
                        title=lowest["title"],
                        language=lowest["language"],
                        total_views=lowest["total_views"],
                        view_num=lowest["total_views"]
                    )
                )

            current = report_start

            while current <= anchor_date:

                weekday_index = self.get_week_offset(current)

                if (
                    weekday
                    and WEEKDAYS[weekday_index] != weekday
                ):
                    current += timedelta(days=1)
                    continue

                response.daily_statistics.add(
                    date=current.strftime("%Y-%m-%d"),
                    weekday=WEEKDAYS[weekday_index],
                    view_num=daily_counts.get(current, 0)
                )

                current += timedelta(days=1)

            return response

        finally:
            db.close()


def serve():

    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    view_pb2_grpc.add_ViewServiceServicer_to_server(
        ViewServer(),
        server
    )

    server.add_insecure_port("[::]:5059")

    server.start()

    print("View Server running on port 5059")

    server.wait_for_termination()


if __name__ == "__main__":
    serve()

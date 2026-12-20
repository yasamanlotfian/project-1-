
from pathlib import Path
import sys

from concurrent import futures
from datetime import datetime, time, timedelta
from collections import defaultdict

import grpc
import jdatetime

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

    def jalali_to_gregorian(self, value):
        try:
            year, month, day = map(int, value.split("-"))
            return jdatetime.date(year, month, day).togregorian()
        except (ValueError, TypeError):
            raise ValueError("Invalid Jalali date. Format: YYYY-MM-DD")

    def gregorian_to_jalali(self, value):
        return jdatetime.date.fromgregorian(date=value)

    def validate_request(self, request, context):

        if hasattr(request, "blog_id") and request.blog_id < 0:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "blog_id cannot be negative"
            )

        try:
            start_date = (
                self.jalali_to_gregorian(request.start_date)
                if request.start_date else None
            )

            end_date = (
                self.jalali_to_gregorian(request.end_date)
                if request.end_date else None
            )

            if start_date and end_date and start_date > end_date:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "start_date cannot be greater than end_date"
                )

            return start_date, end_date

        except ValueError as error:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                str(error)
            )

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
                Blog.language == request.language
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

    # فقط یک بازدید برای هر بلاگ در هر روز محاسبه می‌شود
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

            views = self.get_views(
                db, request, start_date, end_date
            )

            views = self.unique_daily_views(views)

            counts = defaultdict(int)

            for view in views:
                jalali_date = self.gregorian_to_jalali(
                    view.viewed_at.date()
                )
                counts[jalali_date] += 1

            if start_date and end_date:
                current = self.gregorian_to_jalali(start_date)
                last = self.gregorian_to_jalali(end_date)

                while current <= last:
                    counts[current] += 0
                    current += timedelta(days=1)

            response = self.build_response(counts)

            results = []

            for day, count in counts.items():

                weekday_index = self.get_week_offset(
                    day.togregorian()
                )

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

            views = self.get_views(
                db, request, start_date, end_date
            )

            views = self.unique_daily_views(views)

            counts = defaultdict(int)

            for view in views:

                gregorian_date = view.viewed_at.date()

                jalali_date = self.gregorian_to_jalali(
                    gregorian_date
                )

                offset = self.get_week_offset(gregorian_date)

                week_start = jalali_date - timedelta(days=offset)

                counts[week_start] += 1

            if start_date and end_date:

                current = self.gregorian_to_jalali(start_date)
                last = self.gregorian_to_jalali(end_date)

                while current <= last:

                    offset = self.get_week_offset(
                        current.togregorian()
                    )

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

            views = self.get_views(
                db, request, start_date, end_date
            )

            views = self.unique_daily_views(views)

            counts = defaultdict(int)

            for view in views:

                jalali_date = self.gregorian_to_jalali(
                    view.viewed_at.date()
                )

                counts[jalali_date.year] += 1

            if start_date and end_date:

                first_year = self.gregorian_to_jalali(
                    start_date
                ).year

                last_year = self.gregorian_to_jalali(
                    end_date
                ).year

                for year in range(first_year, last_year + 1):
                    counts[year] += 0

            response = self.build_response(counts)

            results = []

            for year, count in counts.items():

                year_start = jdatetime.date(year, 1, 1)

                year_end = (
                    jdatetime.date(year + 1, 1, 1)
                    - timedelta(days=1)
                )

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

    def GetBlogsStatistics(self, request, context):

        db = SessionLocal()

        try:
            try:
                start_date = (
                    self.jalali_to_gregorian(request.start_date)
                    if request.start_date else None
                )

                end_date = (
                    self.jalali_to_gregorian(request.end_date)
                    if request.end_date else None
                )

            except ValueError as error:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    str(error)
                )

            today = datetime.now().date()
            anchor_date = end_date or today

            if start_date and start_date > anchor_date:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "start_date cannot be greater than end_date"
                )

            if anchor_date > today:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "end_date cannot be in the future"
                )

            anchor_jalali = self.gregorian_to_jalali(
                anchor_date
            )

            week_offset = self.get_week_offset(anchor_date)

            week_start_jalali = (
                anchor_jalali - timedelta(days=week_offset)
            )

            week_start = week_start_jalali.togregorian()

            year_start = jdatetime.date(
                anchor_jalali.year,
                1,
                1
            ).togregorian()

            blogs_query = db.query(Blog)

            if request.language:
                blogs_query = blogs_query.filter(
                    Blog.language == request.language
                )

            blogs = blogs_query.order_by(Blog.id).all()

            views_query = db.query(BlogView).join(
                Blog,
                Blog.id == BlogView.blog_id
            )

            if request.language:
                views_query = views_query.filter(
                    Blog.language == request.language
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

            blog_views = defaultdict(list)
            daily_counts = defaultdict(int)

            for view in views:

                viewed_date = view.viewed_at.date()

                blog_views[view.blog_id].append(viewed_date)

                daily_counts[viewed_date] += 1

            response = view_pb2.BlogsStatisticsResponse()

            blog_totals = []

            report_start = start_date or anchor_date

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

                item = response.blogs.add(
                    blog_id=blog.id,
                    title=blog.title,
                    language=blog.language or "",
                    total_views=total_views,
                    daily_views=daily_views,
                    weekly_views=weekly_views,
                    yearly_views=yearly_views
                )

                blog_daily_counts = defaultdict(int)

                for viewed_date in dates:
                    if report_start <= viewed_date <= anchor_date:
                        blog_daily_counts[viewed_date] += 1

                current = report_start

                while current <= anchor_date:

                    jalali_day = self.gregorian_to_jalali(
                        current
                    )

                    weekday_index = self.get_week_offset(
                        current
                    )

                    item.daily_statistics.add(
                        date=jalali_day.strftime("%Y-%m-%d"),
                        weekday=WEEKDAYS[weekday_index],
                        total_views=blog_daily_counts.get(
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
                        total_views=highest["total_views"]
                    )
                )

                response.least_viewed_blog.CopyFrom(
                    view_pb2.BlogStatisticsItem(
                        blog_id=lowest["blog_id"],
                        title=lowest["title"],
                        language=lowest["language"],
                        total_views=lowest["total_views"]
                    )
                )

            current = report_start

            while current <= anchor_date:

                jalali_day = self.gregorian_to_jalali(
                    current
                )

                weekday_index = self.get_week_offset(
                    current
                )

                response.daily_statistics.add(
                    date=jalali_day.strftime("%Y-%m-%d"),
                    weekday=WEEKDAYS[weekday_index],
                    total_views=daily_counts.get(current, 0)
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

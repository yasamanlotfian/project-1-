
import sys
import re
import json

from pathlib import Path
from concurrent import futures
from datetime import datetime, timedelta, timezone

import grpc
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.exc import IntegrityError

PROJECT_ROOT = Path(r"C:\Users\lotus\project")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

GRPC_BLOG_DIR = PROJECT_ROOT / "grpc" / "blog"

if str(GRPC_BLOG_DIR) not in sys.path:
    sys.path.insert(0, str(GRPC_BLOG_DIR))

from database import SessionLocal

from tables.user import User
from tables.blog import Blog
from tables.blog_view import BlogView
from tables.category import Category
from tables.file import File
from tables.tag import Tag
from tables.blog_tag import BlogTag

from service.file_service import FileServiceClient

import blog_pb2
import blog_pb2_grpc


TRANSLATIONS_DIR = PROJECT_ROOT / "translations"

DEFAULT_LANGUAGE = "fa"


def normalize_language(language):
    language = (language or DEFAULT_LANGUAGE).strip().lower()
    return language.replace("_", "-").split("-")[0]


def get_supported_languages():
    if not TRANSLATIONS_DIR.is_dir():
        return set()

    return {
        folder.name.lower()
        for folder in TRANSLATIONS_DIR.iterdir()
        if folder.is_dir()
        and (folder / "errors.json").is_file()
    }


def translate_error(key, language=DEFAULT_LANGUAGE):
    language = normalize_language(language)

    supported_languages = get_supported_languages()

    if language not in supported_languages:
        language = DEFAULT_LANGUAGE

    languages_to_check = [language]

    if language != DEFAULT_LANGUAGE:
        languages_to_check.append(DEFAULT_LANGUAGE)

    for lang in languages_to_check:
        file_path = TRANSLATIONS_DIR / lang / "errors.json"

        if not file_path.is_file():
            continue

        try:
            with open(file_path, "r", encoding="utf-8") as file:
                messages = json.load(file)

            message = messages.get(key)

            if message:
                return message

        except (OSError, json.JSONDecodeError):
            continue

    return key


class BlogService(blog_pb2_grpc.BlogServiceServicer):

    def get_language(self, context):
        metadata = dict(context.invocation_metadata())

        language = normalize_language(
            metadata.get("language", DEFAULT_LANGUAGE)
        )

        supported_languages = get_supported_languages()

        if language not in supported_languages:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                translate_error("invalid_language", DEFAULT_LANGUAGE)
            )

        return language

    def utc_now(self):
        return datetime.now(timezone.utc)

    def count_views(self, db, blog_id, start_date, end_date):
        return (
            db.query(BlogView)
            .filter(
                BlogView.blog_id == blog_id,
                BlogView.viewed_at >= start_date,
                BlogView.viewed_at < end_date
            )
            .count()
        )

    def get_view_periods(self, now):
        today = now.date()

        today_start = datetime.combine(
            today,
            datetime.min.time(),
            tzinfo=timezone.utc
        )

        tomorrow_start = today_start + timedelta(days=1)
        yesterday_start = today_start - timedelta(days=1)

        # هفته از شنبه تا جمعه
        days_since_saturday = (today.weekday() + 2) % 7

        week_start = today_start - timedelta(
            days=days_since_saturday
        )

        last_week_start = week_start - timedelta(days=7)

        # سال میلادی
        year_start = datetime(
            today.year,
            1,
            1,
            tzinfo=timezone.utc
        )

        last_year_start = datetime(
            today.year - 1,
            1,
            1,
            tzinfo=timezone.utc
        )

        return {
            "today_start": today_start,
            "tomorrow_start": tomorrow_start,
            "yesterday_start": yesterday_start,
            "week_start": week_start,
            "last_week_start": last_week_start,
            "year_start": year_start,
            "last_year_start": last_year_start,
            "now": now
        }

    def get_blog_view_stats(self, db, blog, now):
        periods = self.get_view_periods(now)

        blog.daily_views = self.count_views(
            db,
            blog.id,
            periods["today_start"],
            periods["tomorrow_start"]
        )

        blog.yesterday_views = self.count_views(
            db,
            blog.id,
            periods["yesterday_start"],
            periods["today_start"]
        )

        blog.weekly_views = self.count_views(
            db,
            blog.id,
            periods["week_start"],
            now + timedelta(microseconds=1)
        )

        blog.last_week_views = self.count_views(
            db,
            blog.id,
            periods["last_week_start"],
            periods["week_start"]
        )

        blog.yearly_views = self.count_views(
            db,
            blog.id,
            periods["year_start"],
            now + timedelta(microseconds=1)
        )

        blog.last_year_views = self.count_views(
            db,
            blog.id,
            periods["last_year_start"],
            periods["year_start"]
        )

        return blog

    def fill_blog_response(self, blog_response, blog):
        blog_response.id = blog.id
        blog_response.title = blog.title
        blog_response.file_id = blog.file_id or 0
        blog_response.slug = blog.slug or ""
        blog_response.description = blog.description or ""
        blog_response.content = blog.content or ""
        blog_response.user_id = blog.user_id or 0

        blog_response.view_num = blog.view_num or 0

        blog_response.daily_views = blog.daily_views or 0
        blog_response.yesterday_views = blog.yesterday_views or 0
        blog_response.weekly_views = blog.weekly_views or 0
        blog_response.last_week_views = blog.last_week_views or 0
        blog_response.yearly_views = blog.yearly_views or 0
        blog_response.last_year_views = blog.last_year_views or 0

        blog_response.path_photo = self.get_photo_path(
            blog.file_id
        )

        self.add_category_and_tags(
            blog_response,
            blog
        )

        return blog_response

    def slugify(self, text):
        text = (text or "").lower().strip()
        text = re.sub(r"[^a-z0-9]+", "-", text)
        return text.strip("-")

    def generate_unique_slug(self, db, slug):
        base_slug = self.slugify(slug)

        if not base_slug:
            base_slug = "blog"

        unique_slug = base_slug
        counter = 2

        while db.query(Blog).filter(
            Blog.slug == unique_slug
        ).first():
            unique_slug = f"{base_slug}-{counter}"
            counter += 1

        return unique_slug

    def get_photo_path(self, file_id):
        if not file_id:
            return ""

        client = FileServiceClient("localhost:5055")

        try:
            file_data = client.get_file(file_id)

            photo_path = (
                getattr(file_data, "optimized_file_url", "")
                or getattr(file_data, "original_file_url", "")
                or getattr(file_data, "url", "")
            )

            print(
                f"File ID: {file_id}, "
                f"Photo path: {photo_path}"
            )

            return photo_path

        except grpc.RpcError as exc:
            print(
                f"Could not get photo for file_id={file_id}: {exc}"
            )
            return ""

        finally:
            client.close()

    def validate_file(self, file_id, context):
        if not file_id:
            return

        language = self.get_language(context)

        client = FileServiceClient("localhost:5055")

        try:
            client.get_file(file_id)

        except grpc.RpcError as exc:
            if exc.code() == grpc.StatusCode.NOT_FOUND:
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    translate_error("file_not_found", language)
                )

            context.abort(
                grpc.StatusCode.UNAVAILABLE,
                translate_error("file_unavailable", language)
            )

        finally:
            client.close()

    def add_category_and_tags(self, blog_response, blog):
        if blog.category:
            blog_response.category.id = blog.category.id
            blog_response.category.name = blog.category.name

        for tag in blog.tags:
            tag_response = blog_response.tags.add()
            tag_response.id = tag.id
            tag_response.name = tag.name

        return blog_response

    def GetBlogs(self, request, context):
        print("GetBlogs request received by gRPC server")

        language = self.get_language(context)
        print(f"Selected language: {language}")

        db: Session = SessionLocal()

        try:
            blogs = (
                db.query(Blog)
                .options(
                    selectinload(Blog.category),
                    selectinload(Blog.tags),
                )
                .filter(Blog.language == language)
                .all()
            )

            response = blog_pb2.BlogList()
            now = self.utc_now()

            for blog in blogs:
                self.get_blog_view_stats(db, blog, now)

                blog_response = response.blogs.add()

                self.fill_blog_response(
                    blog_response,
                    blog
                )

            return response

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def GetBlog(self, request, context):
        print("GetBlog request received by gRPC server")

        language = self.get_language(context)
        print(f"Selected language: {language}")

        db: Session = SessionLocal()

        try:
            blog = (
                db.query(Blog)
                .options(
                    selectinload(Blog.category),
                    selectinload(Blog.tags),
                )
                .filter(
                    Blog.id == request.blog_id,
                    Blog.language == language
                )
                .first()
            )

            if not blog:
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    translate_error("blog_not_found", language)
                )

            now = self.utc_now()

            # ذخیره زمان UTC به صورت naive برای سازگاری با SQLite
            now_db = now.replace(tzinfo=None)

            # محدوده روز جاری UTC
            start_of_day = now_db.replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0
            )

            end_of_day = start_of_day + timedelta(days=1)

            # بررسی بازدید قبلی همین بلاگ در امروز
            existing_view = (
                db.query(BlogView)
                .filter(
                    BlogView.blog_id == blog.id,
                    BlogView.viewed_at >= start_of_day,
                    BlogView.viewed_at < end_of_day
                )
                .first()
            )

            if not existing_view:
                try:
                    blog_view = BlogView(
                        blog_id=blog.id,
                        viewed_at=now_db
                    )

                    db.add(blog_view)

                    blog.view_num = (blog.view_num or 0) + 1
                    blog.last_view_at = now_db

                    # ثبت بازدید و اعمال محدودیت unique index
                    db.flush()

                except IntegrityError:
                    # ممکن است درخواست هم‌زمان دیگری ثبت شده باشد
                    db.rollback()

                    existing_view = (
                        db.query(BlogView)
                        .filter(
                            BlogView.blog_id == request.blog_id,
                            BlogView.viewed_at >= start_of_day,
                            BlogView.viewed_at < end_of_day
                        )
                        .first()
                    )

                    # اگر رکورد وجود ندارد، خطا مربوط به مورد دیگری است
                    if not existing_view:
                        raise

                    # بارگذاری مجدد بلاگ پس از rollback
                    blog = (
                        db.query(Blog)
                        .options(
                            selectinload(Blog.category),
                            selectinload(Blog.tags),
                        )
                        .filter(
                            Blog.id == request.blog_id,
                            Blog.language == language
                        )
                        .first()
                    )

                    if not blog:
                        context.abort(
                            grpc.StatusCode.NOT_FOUND,
                            translate_error("blog_not_found", language)
                        )

            # محاسبه آمار بازدید
            self.get_blog_view_stats(
                db,
                blog,
                now
            )

            db.commit()
            db.refresh(blog)

            response = blog_pb2.BlogResponse()

            self.fill_blog_response(
                response,
                blog
            )

            return response

        except grpc.RpcError:
            db.rollback()
            raise

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def CreateBlog(self, request, context):
        print("CreateBlog request received by gRPC server")

        language = self.get_language(context)
        print(f"Selected language: {language}")

        if request.file_id:
            self.validate_file(request.file_id, context)

        db: Session = SessionLocal()

        try:
            input_slug = request.slug or request.title

            unique_slug = self.generate_unique_slug(
                db,
                input_slug
            )

            category = db.query(Category).filter(
                Category.id == request.category_id
            ).first()

            if not category:
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    translate_error("category_not_found", language)
                )

            tag_ids = list(request.tag_ids)

            tags = (
                db.query(Tag).filter(
                    Tag.id.in_(tag_ids)
                ).all()
                if tag_ids else []
            )

            if len(tags) != len(set(tag_ids)):
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    translate_error("tag_not_found", language)
                )

            blog = Blog(
                title=request.title,
                slug=unique_slug,
                description=request.description,
                content=request.content,
                user_id=request.user_id,
                file_id=request.file_id or None,
                category=category,
                tags=tags,
                language=language
            )

            db.add(blog)
            db.commit()
            db.refresh(blog)

            blog = (
                db.query(Blog)
                .options(
                    selectinload(Blog.category),
                    selectinload(Blog.tags),
                )
                .filter(
                    Blog.id == blog.id,
                    Blog.language == language
                )
                .first()
            )

            response = blog_pb2.BlogResponse()

            self.fill_blog_response(
                response,
                blog
            )

            return response

        except IntegrityError:
            db.rollback()

            context.abort(
                grpc.StatusCode.ALREADY_EXISTS,
                translate_error("slug_exists", language)
            )

        except grpc.RpcError:
            db.rollback()
            raise

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def UpdateBlog(self, request, context):
        print("UpdateBlog request received by gRPC server")

        language = self.get_language(context)
        print(f"Selected language: {language}")

        if request.file_id:
            self.validate_file(request.file_id, context)

        db: Session = SessionLocal()

        try:
            blog = db.query(Blog).filter(
                Blog.id == request.blog_id,
                Blog.language == language
            ).first()

            if not blog:
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    translate_error("blog_not_found", language)
                )

            new_slug = self.slugify(request.slug)

            if new_slug and new_slug != blog.slug:
                new_slug = self.generate_unique_slug(
                    db,
                    new_slug
                )

                blog.slug = new_slug

            blog.title = request.title
            blog.description = request.description
            blog.content = request.content
            blog.file_id = request.file_id or None

            db.commit()

            blog = (
                db.query(Blog)
                .options(
                    selectinload(Blog.category),
                    selectinload(Blog.tags),
                )
                .filter(
                    Blog.id == request.blog_id,
                    Blog.language == language
                )
                .first()
            )

            response = blog_pb2.BlogResponse()

            self.fill_blog_response(
                response,
                blog
            )

            return response

        except IntegrityError:
            db.rollback()

            context.abort(
                grpc.StatusCode.ALREADY_EXISTS,
                translate_error("slug_exists", language)
            )

        except grpc.RpcError:
            db.rollback()
            raise

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def DeleteBlog(self, request, context):
        print("DeleteBlog request received by gRPC server")

        language = self.get_language(context)
        print(f"Selected language: {language}")

        db: Session = SessionLocal()

        try:
            blog = (
                db.query(Blog)
                .options(
                    selectinload(Blog.category),
                    selectinload(Blog.tags),
                )
                .filter(
                    Blog.id == request.blog_id,
                    Blog.language == language
                )
                .first()
            )

            if not blog:
                context.abort(
                    grpc.StatusCode.NOT_FOUND,
                    translate_error("blog_not_found", language)
                )

            response = blog_pb2.BlogResponse()

            self.fill_blog_response(
                response,
                blog
            )

            db.delete(blog)
            db.commit()

            return response

        except grpc.RpcError:
            db.rollback()
            raise

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()


def serve():
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    blog_pb2_grpc.add_BlogServiceServicer_to_server(
        BlogService(), server
    )

    port = server.add_insecure_port("[::]:5053")

    if port == 0:
        raise RuntimeError("Could not bind to port 5053")

    server.start()

    print("Blog gRPC Server running on port 5053")

    print(
        f"Supported languages: "
        f"{sorted(get_supported_languages())}"
    )

    try:
        server.wait_for_termination()

    except KeyboardInterrupt:
        server.stop(grace=2)


if __name__ == "__main__":
    serve()

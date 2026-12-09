
from database import SessionLocal, engine, Base

from passlib.context import CryptContext

from tables.user import User
from tables.blog import Blog
from tables.blog_view import BlogView
from tables.gallery import Gallery
from tables.comment import Comment
from tables.tag import Tag
from tables.category import Category


Base.metadata.create_all(bind=engine)


pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


def seed_data():

    print("DATA GENERATION STARTED")

    db = SessionLocal()

    try:

        def get_or_create(model, name):

            item = (
                db.query(model)
                .filter(model.name == name)
                .first()
            )

            if not item:
                item = model(name=name)
                db.add(item)
                db.flush()

            return item

        if db.query(User).first():

            print("Users already exist. Adding blogs...")

            admin_user = (
                db.query(User)
                .filter(User.username == "admin")
                .first()
            )

            if not admin_user:
                admin_user = db.query(User).first()

            english_blogs = [
                Blog(
                    title="Important Hair Care Tips",
                    slug="hair-care-tips-en",
                    seo_title="Best Hair Care Tips",
                    description="Simple tips for having healthy and beautiful hair.",
                    content="""
Hair care is important for having healthy and beautiful hair.

Choose a suitable shampoo, use conditioner and hair masks,
and avoid excessive heat styling.
""",
                    view_num=0,
                    user_id=admin_user.id,
                    language="en"
                ),
                Blog(
                    title="How to Take Care of Your Nails",
                    slug="nail-care-tips-en",
                    seo_title="Best Nail Care Tips",
                    description="Simple tips for having healthy and beautiful nails.",
                    content="""
Taking care of your nails is important for keeping your hands healthy.

Keep your nails clean, trim them regularly,
and use suitable moisturizing products.
""",
                    view_num=0,
                    user_id=admin_user.id,
                    language="en"
                ),
                Blog(
                    title="Skin Care Before Makeup",
                    slug="skin-care-before-makeup-en",
                    seo_title="Skin Care Before Makeup",
                    description="Useful tips for preparing your skin before applying makeup.",
                    content="""
Preparing your skin before makeup is important.

Cleanse your skin properly, apply a suitable moisturizer,
and use sunscreen during the day.
""",
                    view_num=0,
                    user_id=admin_user.id,
                    language="en"
                ),
                Blog(
                    title="How to Care for Dry Hair",
                    slug="dry-hair-care-en",
                    seo_title="Best Ways to Care for Dry Hair",
                    description="Simple ways to care for and strengthen dry hair.",
                    content="""
Dry hair usually needs extra moisture and care.

Use a suitable shampoo, conditioner, and hair mask
to help maintain moisture.
""",
                    view_num=0,
                    user_id=admin_user.id,
                    language="en"
                )
            ]

            arabic_blogs = [
                Blog(
                    title="نصائح مهمة للعناية بالشعر",
                    slug="hair-care-tips-ar",
                    seo_title="أفضل طرق العناية بالشعر",
                    description="نصائح بسيطة للحصول على شعر صحي وجميل.",
                    content="""
العناية بالشعر مهمة للحصول على شعر صحي وجميل.

اختاري الشامبو المناسب لنوع شعرك، واستخدمي البلسم
وحمامات الكريم، وتجنبي الاستخدام المفرط لأدوات التصفيف الحرارية.
""",
                    view_num=0,
                    user_id=admin_user.id,
                    language="ar"
                ),
                Blog(
                    title="كيف تعتنين بأظافرك؟",
                    slug="nail-care-tips-ar",
                    seo_title="أفضل طرق العناية بالأظافر",
                    description="نصائح بسيطة للحفاظ على أظافر صحية وجميلة.",
                    content="""
العناية بالأظافر مهمة للحفاظ على صحة وجمال اليدين.

حافظي على نظافة أظافرك، وقصيها بانتظام،
واستخدمي منتجات الترطيب المناسبة.
""",
                    view_num=0,
                    user_id=admin_user.id,
                    language="ar"
                ),
                Blog(
                    title="العناية بالبشرة قبل المكياج",
                    slug="skin-care-before-makeup-ar",
                    seo_title="العناية بالبشرة قبل وضع المكياج",
                    description="نصائح مفيدة لتحضير البشرة قبل وضع المكياج.",
                    content="""
تحضير البشرة قبل وضع المكياج خطوة مهمة.

نظفي بشرتك جيداً، واستخدمي مرطباً مناسباً،
ولا تنسي استخدام واقي الشمس خلال النهار.
""",
                    view_num=0,
                    user_id=admin_user.id,
                    language="ar"
                ),
                Blog(
                    title="كيفية العناية بالشعر الجاف",
                    slug="dry-hair-care-ar",
                    seo_title="أفضل طرق العناية بالشعر الجاف",
                    description="طرق بسيطة للعناية بالشعر الجاف وتقويته.",
                    content="""
يحتاج الشعر الجاف عادةً إلى المزيد من الترطيب والعناية.

استخدمي الشامبو والبلسم وقناع الشعر المناسب
للمساعدة في الحفاظ على رطوبة الشعر.
""",
                    view_num=0,
                    user_id=admin_user.id,
                    language="ar"
                )
            ]

            for blog in english_blogs + arabic_blogs:

                existing_blog = (
                    db.query(Blog)
                    .filter(Blog.slug == blog.slug)
                    .first()
                )

                if not existing_blog:
                    db.add(blog)

            db.flush()

            category_en1 = get_or_create(Category, "Hair Care")
            category_en2 = get_or_create(Category, "Nail Care")
            category_en3 = get_or_create(Category, "Skin Care")

            tag_en1 = get_or_create(Tag, "Hair")
            tag_en2 = get_or_create(Tag, "Nails")
            tag_en3 = get_or_create(Tag, "Skin")
            tag_en4 = get_or_create(Tag, "Beauty Care")

            category_ar1 = get_or_create(Category, "العناية بالشعر")
            category_ar2 = get_or_create(Category, "العناية بالأظافر")
            category_ar3 = get_or_create(Category, "العناية بالبشرة")

            tag_ar1 = get_or_create(Tag, "الشعر")
            tag_ar2 = get_or_create(Tag, "الأظافر")
            tag_ar3 = get_or_create(Tag, "البشرة")
            tag_ar4 = get_or_create(Tag, "العناية بالجمال")

            english_blog_relations = [
                ("hair-care-tips-en", category_en1, [tag_en1, tag_en4]),
                ("nail-care-tips-en", category_en2, [tag_en2, tag_en4]),
                ("skin-care-before-makeup-en", category_en3, [tag_en3, tag_en4]),
                ("dry-hair-care-en", category_en1, [tag_en1, tag_en4]),
            ]

            for slug, category, tags in english_blog_relations:

                blog = (
                    db.query(Blog)
                    .filter(Blog.slug == slug)
                    .first()
                )

                if blog:
                    blog.category_id = category.id
                    blog.tags = tags

            arabic_blog_relations = [
                ("hair-care-tips-ar", category_ar1, [tag_ar1, tag_ar4]),
                ("nail-care-tips-ar", category_ar2, [tag_ar2, tag_ar4]),
                ("skin-care-before-makeup-ar", category_ar3, [tag_ar3, tag_ar4]),
                ("dry-hair-care-ar", category_ar1, [tag_ar1, tag_ar4]),
            ]

            for slug, category, tags in arabic_blog_relations:

                blog = (
                    db.query(Blog)
                    .filter(Blog.slug == slug)
                    .first()
                )

                if blog:
                    blog.category_id = category.id
                    blog.tags = tags

            blogs = (
                db.query(Blog)
                .filter(Blog.language == "fa")
                .order_by(Blog.id)
                .limit(4)
                .all()
            )

            comments_data = [
                ("سارا", "مقاله خیلی مفیدی بود."),
                ("مریم", "نکات مراقبت از ناخن خیلی خوب بود."),
                ("نگار", "مطلب مفیدی درباره مراقبت از پوست بود."),
                ("زهرا", "نکات مراقبت از موهای خشک خیلی مفید بود."),
            ]

            for blog, (name, content) in zip(blogs, comments_data):

                existing_comment = (
                    db.query(Comment)
                    .filter(
                        Comment.blog_id == blog.id,
                        Comment.name == name,
                        Comment.content == content
                    )
                    .first()
                )

                if not existing_comment:
                    db.add(
                        Comment(
                            blog_id=blog.id,
                            name=name,
                            content=content
                        )
                    )

            db.commit()

            print("English and Arabic blogs added successfully!")
            print("English and Arabic categories and tags connected successfully!")
            print("Comments checked successfully!")

            return

        admin_user = User(
            username="admin",
            email="admin@example.com",
            password=pwd_context.hash("12345893"),
            role="admin"
        )

        operator_user = User(
            username="operator",
            email="operator@example.com",
            password=pwd_context.hash("12345679"),
            role="operator"
        )

        normal_user = User(
            username="user",
            email="user@example.com",
            password=pwd_context.hash("23453682"),
            role="user"
        )

        db.add_all([
            admin_user,
            operator_user,
            normal_user
        ])

        db.flush()

        blog1 = Blog(
            title="نکات مهم برای مراقبت از مو",
            slug="hair-care-tips",
            seo_title="بهترین روش مراقبت از مو",
            description="چند نکته ساده برای داشتن موهایی سالم و زیبا.",
            content="""
مراقبت از مو یکی از مهم‌ترین کارها برای داشتن موهایی سالم و زیبا است.

برای مراقبت از مو باید به شست‌وشوی صحیح، انتخاب شامپوی مناسب،
استفاده از نرم‌کننده و ماسک مو توجه کرد.

همچنین بهتر است استفاده از سشوار و اتو مو را کاهش دهید.
""",
            view_num=0,
            user_id=admin_user.id,
            language="fa"
        )

        blog2 = Blog(
            title="چگونه از ناخن‌های خود مراقبت کنیم؟",
            slug="nail-care-tips",
            seo_title="روش‌های مراقبت از ناخن",
            description="نکات ساده برای داشتن ناخن‌های سالم و زیبا.",
            content="""
مراقبت از ناخن‌ها برای داشتن دست‌هایی زیبا و سالم اهمیت زیادی دارد.

تمیز نگه داشتن ناخن‌ها، کوتاه کردن منظم آن‌ها و استفاده از محصولات
مراقبتی مناسب می‌تواند به سلامت ناخن کمک کند.
""",
            view_num=0,
            user_id=admin_user.id,
            language="fa"
        )

        blog3 = Blog(
            title="مراقبت از پوست قبل از آرایش",
            slug="skin-care-before-makeup",
            seo_title="مراقبت از پوست قبل از میکاپ",
            description="چند نکته کاربردی برای آماده کردن پوست قبل از آرایش.",
            content="""
آماده کردن پوست قبل از آرایش یکی از مهم‌ترین مراحل برای داشتن
یک میکاپ زیبا و ماندگار است.

ابتدا باید پوست را به خوبی تمیز کرد و سپس از مرطوب‌کننده مناسب
استفاده کرد.
""",
            view_num=0,
            user_id=admin_user.id,
            language="fa"
        )

        blog4 = Blog(
            title="روش‌های مراقبت از موهای خشک",
            slug="dry-hair-care",
            seo_title="بهترین روش مراقبت از موهای خشک",
            description="روش‌های ساده برای مراقبت و تقویت موهای خشک.",
            content="""
موهای خشک معمولاً به مراقبت و رطوبت بیشتری نیاز دارند.

استفاده از شامپوی مناسب، نرم‌کننده و ماسک مو می‌تواند
به حفظ رطوبت مو کمک کند.
""",
            view_num=0,
            user_id=admin_user.id,
            language="fa"
        )

        blog5 = Blog(
            title="Important Hair Care Tips",
            slug="hair-care-tips-en",
            seo_title="Best Hair Care Tips",
            description="Simple tips for having healthy and beautiful hair.",
            content="""
Hair care is important for having healthy and beautiful hair.

Choose a suitable shampoo, use conditioner and hair masks,
and avoid excessive heat styling.
""",
            view_num=0,
            user_id=admin_user.id,
            language="en"
        )

        blog6 = Blog(
            title="How to Take Care of Your Nails",
            slug="nail-care-tips-en",
            seo_title="Best Nail Care Tips",
            description="Simple tips for having healthy and beautiful nails.",
            content="""
Taking care of your nails is important for keeping your hands healthy.

Keep your nails clean, trim them regularly,
and use suitable moisturizing products.
""",
            view_num=0,
            user_id=admin_user.id,
            language="en"
        )

        blog7 = Blog(
            title="Skin Care Before Makeup",
            slug="skin-care-before-makeup-en",
            seo_title="Skin Care Before Makeup",
            description="Useful tips for preparing your skin before applying makeup.",
            content="""
Preparing your skin before makeup is important.

Cleanse your skin properly, apply a suitable moisturizer,
and use sunscreen during the day.
""",
            view_num=0,
            user_id=admin_user.id,
            language="en"
        )

        blog8 = Blog(
            title="How to Care for Dry Hair",
            slug="dry-hair-care-en",
            seo_title="Best Ways to Care for Dry Hair",
            description="Simple ways to care for and strengthen dry hair.",
            content="""
Dry hair usually needs extra moisture and care.

Use a suitable shampoo, conditioner, and hair mask
to help maintain moisture.
""",
            view_num=0,
            user_id=admin_user.id,
            language="en"
        )

        blog9 = Blog(
            title="نصائح مهمة للعناية بالشعر",
            slug="hair-care-tips-ar",
            seo_title="أفضل طرق العناية بالشعر",
            description="نصائح بسيطة للحصول على شعر صحي وجميل.",
            content="""
العناية بالشعر مهمة للحصول على شعر صحي وجميل.

اختاري الشامبو المناسب لنوع شعرك، واستخدمي البلسم
وحمامات الكريم، وتجنبي الاستخدام المفرط لأدوات التصفيف الحرارية.
""",
            view_num=0,
            user_id=admin_user.id,
            language="ar"
        )

        blog10 = Blog(
            title="كيف تعتنين بأظافرك؟",
            slug="nail-care-tips-ar",
            seo_title="أفضل طرق العناية بالأظافر",
            description="نصائح بسيطة للحفاظ على أظافر صحية وجميلة.",
            content="""
العناية بالأظافر مهمة للحفاظ على صحة وجمال اليدين.

حافظي على نظافة أظافرك، وقصيها بانتظام،
واستخدمي منتجات الترطيب المناسبة.
""",
            view_num=0,
            user_id=admin_user.id,
            language="ar"
        )

        blog11 = Blog(
            title="العناية بالبشرة قبل المكياج",
            slug="skin-care-before-makeup-ar",
            seo_title="العناية بالبشرة قبل وضع المكياج",
            description="نصائح مفيدة لتحضير البشرة قبل وضع المكياج.",
            content="""
تحضير البشرة قبل وضع المكياج خطوة مهمة.

نظفي بشرتك جيداً، واستخدمي مرطباً مناسباً،
ولا تنسي استخدام واقي الشمس خلال النهار.
""",
            view_num=0,
            user_id=admin_user.id,
            language="ar"
        )

        blog12 = Blog(
            title="كيفية العناية بالشعر الجاف",
            slug="dry-hair-care-ar",
            seo_title="أفضل طرق العناية بالشعر الجاف",
            description="طرق بسيطة للعناية بالشعر الجاف وتقويته.",
            content="""
يحتاج الشعر الجاف عادةً إلى المزيد من الترطيب والعناية.

استخدمي الشامبو والبلسم وقناع الشعر المناسب
للمساعدة في الحفاظ على رطوبة الشعر.
""",
            view_num=0,
            user_id=admin_user.id,
            language="ar"
        )

        db.add_all([
            blog1,
            blog2,
            blog3,
            blog4,
            blog5,
            blog6,
            blog7,
            blog8,
            blog9,
            blog10,
            blog11,
            blog12
        ])

        db.flush()

        category1 = get_or_create(Category, "مراقبت از مو")
        category2 = get_or_create(Category, "مراقبت از ناخن")
        category3 = get_or_create(Category, "مراقبت از پوست")

        category_en1 = get_or_create(Category, "Hair Care")
        category_en2 = get_or_create(Category, "Nail Care")
        category_en3 = get_or_create(Category, "Skin Care")

        category_ar1 = get_or_create(Category, "العناية بالشعر")
        category_ar2 = get_or_create(Category, "العناية بالأظافر")
        category_ar3 = get_or_create(Category, "العناية بالبشرة")

        db.flush()

        tag1 = get_or_create(Tag, "مو")
        tag2 = get_or_create(Tag, "ناخن")
        tag3 = get_or_create(Tag, "پوست")
        tag4 = get_or_create(Tag, "مراقبت و زیبایی")

        tag_en1 = get_or_create(Tag, "Hair")
        tag_en2 = get_or_create(Tag, "Nails")
        tag_en3 = get_or_create(Tag, "Skin")
        tag_en4 = get_or_create(Tag, "Beauty Care")

        tag_ar1 = get_or_create(Tag, "الشعر")
        tag_ar2 = get_or_create(Tag, "الأظافر")
        tag_ar3 = get_or_create(Tag, "البشرة")
        tag_ar4 = get_or_create(Tag, "العناية بالجمال")

        db.flush()

        blog1.category_id = category1.id
        blog1.tags = [tag1, tag4]

        blog2.category_id = category2.id
        blog2.tags = [tag2, tag4]

        blog3.category_id = category3.id
        blog3.tags = [tag3, tag4]

        blog4.category_id = category1.id
        blog4.tags = [tag1, tag4]

        blog5.category_id = category_en1.id
        blog5.tags = [tag_en1, tag_en4]

        blog6.category_id = category_en2.id
        blog6.tags = [tag_en2, tag_en4]

        blog7.category_id = category_en3.id
        blog7.tags = [tag_en3, tag_en4]

        blog8.category_id = category_en1.id
        blog8.tags = [tag_en1, tag_en4]

        blog9.category_id = category_ar1.id
        blog9.tags = [tag_ar1, tag_ar4]

        blog10.category_id = category_ar2.id
        blog10.tags = [tag_ar2, tag_ar4]

        blog11.category_id = category_ar3.id
        blog11.tags = [tag_ar3, tag_ar4]

        blog12.category_id = category_ar1.id
        blog12.tags = [tag_ar1, tag_ar4]

        db.flush()

        comment1 = Comment(
            blog_id=blog1.id,
            name="سارا",
            content="مقاله خیلی مفیدی بود."
        )

        comment2 = Comment(
            blog_id=blog2.id,
            name="مریم",
            content="نکات مراقبت از ناخن خیلی خوب بود."
        )

        comment3 = Comment(
            blog_id=blog3.id,
            name="نگار",
            content="مطلب مفیدی درباره مراقبت از پوست بود."
        )

        comment4 = Comment(
            blog_id=blog4.id,
            name="زهرا",
            content="نکات مراقبت از موهای خشک خیلی مفید بود."
        )

        db.add_all([
            comment1,
            comment2,
            comment3,
            comment4
        ])

        db.flush()

        gallery1 = Gallery(
            title="مراقبت از مو",
            file_id=1,
        )

        gallery2 = Gallery(
            title="مراقبت از ناخن",
            file_id=2,
        )

        gallery3 = Gallery(
            title="مراقبت از پوست",
            file_id=3,
        )

        gallery4 = Gallery(
            title="مراقبت از موهای خشک",
            file_id=4,
        )

        db.add_all([
            gallery1,
            gallery2,
            gallery3,
            gallery4
        ])

        db.flush()

        db.commit()

        print("DATA GENERATION COMPLETED")
        print("Users: 3")
        print("Blogs: 12")
        print("Persian Blogs: 4")
        print("English Blogs: 4")
        print("Arabic Blogs: 4")
        print("Categories: 9")
        print("Tags: 12")
        print("Comments: 4")
        print("Galleries: 4")

    except Exception as e:

        db.rollback()

        print("ERROR:", e)

    finally:

        db.close()


if __name__ == "__main__":
    seed_data()

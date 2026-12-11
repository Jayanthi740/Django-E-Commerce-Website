
import csv
import io
import requests

from io import BytesIO
from decimal import Decimal, InvalidOperation

from PIL import Image

from django import forms
from django.contrib import admin, messages
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Count, Sum, Q
from django.http import HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path
from django.utils.text import slugify

from .models import Category, Product, Order, OrderItem


# ==========================================
# CSV IMPORT FORM
# ==========================================

class ProductCSVImportForm(forms.Form):
    csv_file = forms.FileField()


# ==========================================
# CSV READER
# ==========================================

def read_csv_file(csv_file):

    raw_data = csv_file.read()

    encodings = [
        "utf-8-sig",
        "utf-16",
        "cp1252",
        "latin-1"
    ]

    text = None

    for encoding in encodings:
        try:
            text = raw_data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if text is None:
        raise ValueError("Unable to read CSV file.")

    reader = csv.DictReader(io.StringIO(text))

    if not reader.fieldnames:
        raise ValueError("CSV file is empty or has no headers.")

    reader.fieldnames = [
        field.strip().lower() for field in reader.fieldnames
    ]

    return reader


# ==========================================
# GENERATE UNIQUE SLUG
# ==========================================

def generate_unique_slug(model, value):

    base_slug = slugify(value)

    if not base_slug:
        raise ValueError(
            f"Cannot generate a slug for: {value}"
        )

    slug = base_slug
    counter = 1

    while model.objects.filter(slug=slug).exists():

        slug = f"{base_slug}-{counter}"
        counter += 1

    return slug


# ==========================================
# AUTOMATIC PRODUCT IMAGE DOWNLOADER
# ==========================================
def download_product_image(product):

    api_url = "https://api.openverse.org/v1/images/"

    product_name = product.name.lower()

    # General image search keywords
    keyword_map = {
        "power bank": [
            "portable electronics",
            "mobile accessories",
            "electronic gadgets"
        ],
        "monitor": [
            "computer setup",
            "desktop computer",
            "computer technology"
        ],
        "flash drive": [
            "computer accessories",
            "USB technology",
            "computer storage"
        ],
        "surge protector": [
            "electrical accessories",
            "power strip",
            "electrical equipment"
        ],
        "backpack": [
            "travel backpack",
            "school backpack",
            "bags"
        ],
        "headphones": [
            "headphones",
            "audio equipment"
        ],
        "smartphone": [
            "mobile phone",
            "mobile technology"
        ],
        "charger": [
            "phone accessories",
            "charging accessories"
        ],
        "cable": [
            "computer cables",
            "electronic accessories"
        ],
        "webcam": [
            "computer accessories",
            "computer camera"
        ],
    }

    # Start with product name
    search_queries = [product.name]

    # Add general keywords
    for keyword, alternatives in keyword_map.items():

        if keyword in product_name:
            search_queries.extend(alternatives)

    # Add category
    if product.category:
        search_queries.append(product.category.name)

    # General fallback
    search_queries.extend([
        "technology products",
        "electronic gadgets",
        "product photography"
    ])

    # Remove duplicate searches
    search_queries = list(dict.fromkeys(search_queries))

    headers = {
        "User-Agent": "JayanthisStore/1.0"
    }

    for search_query in search_queries:

        try:

            response = requests.get(
                api_url,
                params={
                    "q": search_query,
                    "license_type": "commercial",
                    "page_size": 5,
                    "mature": "false"
                },
                timeout=10,
                headers=headers
            )

            response.raise_for_status()

            results = response.json().get("results", [])

        except requests.RequestException:
            continue

        except ValueError:
            continue

        for item in results:

            image_url = (
                item.get("url")
                or item.get("thumbnail")
            )

            if not image_url:
                continue

            try:

                image_response = requests.get(
                    image_url,
                    timeout=10,
                    headers=headers
                )

                image_response.raise_for_status()

                content = image_response.content

                if not content or len(content) > 5 * 1024 * 1024:
                    continue

                image = Image.open(BytesIO(content))
                image.verify()

                image = Image.open(BytesIO(content))

                extensions = {
                    "JPEG": ".jpg",
                    "PNG": ".png",
                    "WEBP": ".webp"
                }

                if image.format not in extensions:
                    continue

                if image.width < 200 or image.height < 200:
                    continue

                extension = extensions[image.format]

            except Exception:
                continue

            # Save product image
            filename = f"{product.slug}{extension}"

            product.image.save(
                filename,
                ContentFile(content),
                save=False
            )

            product.save(update_fields=["image"])

            # Save image attribution
            credit_text = (
                f"Product: {product.name}\n"
                f"Image title: {item.get('title', '')}\n"
                f"Creator: {item.get('creator', '')}\n"
                f"License: {item.get('license', '')}\n"
                f"License URL: {item.get('license_url', '')}\n"
                f"Original page: {item.get('foreign_landing_url', '')}\n"
            )

            credit_path = f"products/credits/{product.slug}.txt"

            if default_storage.exists(credit_path):
                default_storage.delete(credit_path)

            default_storage.save(
                credit_path,
                ContentFile(credit_text.encode("utf-8"))
            )

            return True

    raise ValueError(
        f"No suitable image found for {product.name}"
    )


# ==========================================
# CATEGORY ADMIN
# ==========================================

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'slug'
    )

    prepopulated_fields = {
        'slug': ('name',)
    }


# ==========================================
# PRODUCT ADMIN
# ==========================================

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    change_list_template = (
        "admin/store/product/change_list.html"
    )

    list_display = (
        'name',
        'category',
        'price',
        'stock',
        'is_active'
    )

    list_filter = (
        'category',
        'is_active'
    )

    search_fields = (
        'name',
        'description'
    )

    prepopulated_fields = {
        'slug': ('name',)
    }

    # ======================================
    # CUSTOM ADMIN URLS
    # ======================================

    def get_urls(self):

        urls = super().get_urls()

        custom_urls = [

            path(
                'import-csv/',
                self.admin_site.admin_view(self.import_csv),
                name='store_product_import_csv'
            ),

            path(
                'export-csv/',
                self.admin_site.admin_view(self.export_csv),
                name='store_product_export_csv'
            ),

            path(
                'stock-update/',
                self.admin_site.admin_view(self.stock_update_csv),
                name='store_product_stock_update'
            ),

            path(
                'inventory-dashboard/',
                self.admin_site.admin_view(self.inventory_dashboard),
                name='store_product_inventory_dashboard'
            ),

            path(
                'automatic-images/',
                self.admin_site.admin_view(self.automatic_images),
                name='store_product_automatic_images'
            ),

        ]

        return custom_urls + urls

    # ======================================
    # IMPORT PRODUCTS FROM CSV
    # ======================================

    def import_csv(self, request):

        if request.method == 'POST':

            form = ProductCSVImportForm(
                request.POST,
                request.FILES
            )

            if form.is_valid():

                try:

                    csv_file = form.cleaned_data['csv_file']

                    reader = read_csv_file(csv_file)

                    required = {
                        'name',
                        'category',
                        'price',
                        'stock',
                        'description'
                    }

                    headers = {
                        header.strip().lower()
                        for header in (reader.fieldnames or [])
                        if header
                    }

                    if not required.issubset(headers):

                        raise ValueError(
                            "CSV must contain these columns: "
                            "name, category, price, stock, description."
                        )

                    imported = 0

                    with transaction.atomic():

                        for row_number, row in enumerate(
                            reader,
                            start=2
                        ):

                            name = (
                                row.get('name') or ''
                            ).strip()

                            category_name = (
                                row.get('category') or ''
                            ).strip()

                            description = (
                                row.get('description') or ''
                            ).strip()

                            if not name or not category_name:

                                raise ValueError(
                                    f"Row {row_number}: "
                                    "Product name and category are required."
                                )

                            try:

                                price = Decimal(
                                    (row.get('price') or '').strip()
                                )

                                if not price.is_finite() or price < 0:
                                    raise ValueError

                            except (InvalidOperation, ValueError):

                                raise ValueError(
                                    f"Row {row_number}: Invalid product price."
                                )

                            try:

                                stock = int(
                                    (row.get('stock') or '').strip()
                                )

                                if stock < 0:
                                    raise ValueError

                            except (ValueError, TypeError):

                                raise ValueError(
                                    f"Row {row_number}: Invalid stock quantity."
                                )

                            category = Category.objects.filter(
                                name__iexact=category_name
                            ).first()

                            if not category:

                                category = Category.objects.create(

                                    name=category_name,

                                    slug=generate_unique_slug(
                                        Category,
                                        category_name
                                    )

                                )

                            existing = Product.objects.filter(
                                name__iexact=name
                            ).first()

                            if existing:

                                product_slug = existing.slug

                            else:

                                product_slug = generate_unique_slug(
                                    Product,
                                    name
                                )

                            Product.objects.update_or_create(

                                name=name,

                                defaults={

                                    'slug': product_slug,

                                    'category': category,

                                    'price': price,

                                    'stock': stock,

                                    'description': description,

                                    'is_active': True,

                                }

                            )

                            imported += 1

                    self.message_user(

                        request,

                        f'{imported} products imported successfully!',

                        messages.SUCCESS

                    )

                    return redirect('..')

                except Exception as error:

                    self.message_user(

                        request,

                        f'Import failed: {error}',

                        messages.ERROR

                    )

        else:

            form = ProductCSVImportForm()

        return TemplateResponse(

            request,

            'admin/store/product/import_csv.html',

            {

                **self.admin_site.each_context(request),

                'title': 'Import Products CSV',

                'form': form,

                'opts': self.model._meta,

            }

        )

    # ======================================
    # EXPORT PRODUCTS TO CSV
    # ======================================

    def export_csv(self, request):

        products = Product.objects.select_related(
            'category'
        ).all()

        response = HttpResponse(
            content_type='text/csv; charset=utf-8'
        )

        response['Content-Disposition'] = (
            'attachment; filename="products.csv"'
        )

        response.write('\ufeff')

        writer = csv.writer(response)

        writer.writerow([

            'name',
            'category',
            'price',
            'stock',
            'description',
            'slug',
            'is_active'

        ])

        for product in products:

            writer.writerow([

                product.name,

                product.category.name if product.category else '',

                product.price,

                product.stock,

                product.description,

                product.slug,

                product.is_active

            ])

        return response

    # ======================================
    # BULK STOCK UPDATE
    # ======================================

    def stock_update_csv(self, request):

        if request.method == 'POST':

            form = ProductCSVImportForm(
                request.POST,
                request.FILES
            )

            if form.is_valid():

                try:

                    csv_file = form.cleaned_data['csv_file']

                    reader = read_csv_file(csv_file)

                    required = {
                        'name',
                        'stock'
                    }

                    headers = {
                        header.strip().lower()
                        for header in (reader.fieldnames or [])
                        if header
                    }

                    if not required.issubset(headers):

                        raise ValueError(
                            "CSV must contain name and stock columns."
                        )

                    updated = 0

                    errors = []

                    with transaction.atomic():

                        for row_number, row in enumerate(
                            reader,
                            start=2
                        ):

                            name = (
                                row.get('name') or ''
                            ).strip()

                            try:

                                stock = int(
                                    (row.get('stock') or '').strip()
                                )

                                if stock < 0:
                                    raise ValueError

                            except (ValueError, TypeError):

                                errors.append(
                                    f"Row {row_number}: Invalid stock quantity."
                                )

                                continue

                            product = Product.objects.filter(
                                name__iexact=name
                            ).first()

                            if not product:

                                errors.append(
                                    f"Row {row_number}: {name} not found."
                                )

                                continue

                            product.stock = stock

                            product.save(
                                update_fields=['stock']
                            )

                            updated += 1

                    self.message_user(

                        request,

                        f'{updated} products updated successfully.',

                        messages.SUCCESS

                    )

                    if errors:

                        self.message_user(

                            request,

                            ' | '.join(errors[:10]),

                            messages.WARNING

                        )

                    return redirect('..')

                except Exception as error:

                    self.message_user(

                        request,

                        f'Stock update failed: {error}',

                        messages.ERROR

                    )

        else:

            form = ProductCSVImportForm()

        return TemplateResponse(

            request,

            'admin/store/product/import_csv.html',

            {

                **self.admin_site.each_context(request),

                'title': 'Bulk Stock Update',

                'form': form,

                'opts': self.model._meta,

            }

        )

    # ======================================
    # AUTOMATIC PRODUCT IMAGES
    # ======================================

    def automatic_images(self, request):

        if request.method == "POST":

            try:

                batch_size = int(
                    request.POST.get("batch_size", 5)
                )

                if batch_size < 1 or batch_size > 10:
                    raise ValueError

            except (ValueError, TypeError):

                self.message_user(

                    request,

                    "Enter a batch size between 1 and 10.",

                    messages.ERROR

                )

                return redirect(
                    "admin:store_product_automatic_images"
                )

            products = Product.objects.filter(

                Q(image__isnull=True) | Q(image="")

            ).select_related(

                "category"

            ).order_by(

                "id"

            )[:batch_size]

            products = list(products)

            success_count = 0

            failed_count = 0

            errors = []

            for product in products:

                try:

                    download_product_image(product)

                    success_count += 1

                except Exception as error:

                    failed_count += 1

                    errors.append(

                        f"{product.name}: {str(error)[:150]}"

                    )

            if success_count:

                self.message_user(

                    request,

                    f"Images downloaded successfully: {success_count}",

                    messages.SUCCESS

                )

            if failed_count:

                self.message_user(

                    request,

                    f"Failed: {failed_count}. "
                    + " | ".join(errors[:5]),

                    messages.WARNING

                )

            if not products:

                self.message_user(

                    request,

                    "All products already have images.",

                    messages.INFO

                )

            return redirect(
                "admin:store_product_automatic_images"
            )

        missing_count = Product.objects.filter(

            Q(image__isnull=True) | Q(image="")

        ).count()

        return TemplateResponse(

            request,

            "admin/store/product/automatic_images.html",

            {

                **self.admin_site.each_context(request),

                "title": "Automatic Product Images",

                "opts": self.model._meta,

                "missing_count": missing_count,

            }

        )

    # ======================================
    # INVENTORY DASHBOARD
    # ======================================

    def inventory_dashboard(self, request):

        products = Product.objects.select_related(
            'category'
        ).all()

        total_products = products.count()

        total_stock = products.aggregate(
            total=Sum('stock')
        )['total'] or 0

        low_stock = products.filter(
            stock__gt=0,
            stock__lt=10
        )

        out_of_stock = products.filter(
            stock=0
        )

        category_summary = Category.objects.annotate(
            product_count=Count('products')
        ).order_by('name')

        context = {

            **self.admin_site.each_context(request),

            'title': 'Inventory Dashboard',

            'opts': self.model._meta,

            'total_products': total_products,

            'total_stock': total_stock,

            'low_stock': low_stock,

            'low_stock_count': low_stock.count(),

            'out_of_stock': out_of_stock,

            'out_of_stock_count': out_of_stock.count(),

            'category_summary': category_summary,

            'products': products,

        }

        return TemplateResponse(

            request,

            'admin/store/product/dashboard.html',

            context

        )


# ==========================================
# ORDER ADMIN
# ==========================================

class OrderItemInline(admin.TabularInline):

    model = OrderItem

    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = (

        'id',

        'customer',

        'status',

        'created_at'

    )

    list_filter = ('status',)

    inlines = [OrderItemInline]

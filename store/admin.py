import csv

from django.contrib import admin, messages
from django import forms
from django.http import HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path
from django.utils.text import slugify
from django.db.models import Count, Sum
from .models import Category, Product, Order, OrderItem


class ProductCSVImportForm(forms.Form):
    csv_file = forms.FileField()


def generate_unique_slug(model, value):
    base_slug = slugify(value)
    slug = base_slug
    counter = 1

    while model.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1

    return slug


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'category',
        'price',
        'stock',
        'is_active'
    )

    list_filter = ('category', 'is_active')

    search_fields = ('name', 'description')

    prepopulated_fields = {'slug': ('name',)}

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
        ]

        return custom_urls + urls

    def import_csv(self, request):

        if request.method == 'POST':

            form = ProductCSVImportForm(
                request.POST,
                request.FILES
            )

            if form.is_valid():

                try:
                    csv_file = form.cleaned_data['csv_file']

                    reader = csv.DictReader(
                        csv_file.read().decode('utf-8-sig').splitlines()
                    )

                    required = {
                        'name',
                        'category',
                        'price',
                        'stock',
                        'description'
                    }

                    if not required.issubset(reader.fieldnames or []):
                        raise ValueError(
                            'CSV file is missing required columns.'
                        )

                    imported = 0

                    for row in reader:

                        name = row['name'].strip()
                        category_name = row['category'].strip()

                        if not name or not category_name:
                            raise ValueError(
                                'Product name and category are required.'
                            )

                        category = Category.objects.filter(
                            name=category_name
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
                            name=name
                        ).first()

                        product_slug = (
                            existing.slug
                            if existing
                            else generate_unique_slug(Product, name)
                        )

                        Product.objects.update_or_create(
                            name=name,
                            defaults={
                                'slug': product_slug,
                                'category': category,
                                'price': row['price'],
                                'stock': row['stock'],
                                'description': row['description'],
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

                except Exception as e:

                    self.message_user(
                        request,
                        f'Import failed: {e}',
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

    def export_csv(self, request):

        products = Product.objects.select_related(
            'category'
        ).all()

        response = HttpResponse(content_type='text/csv')

        response['Content-Disposition'] = (
            'attachment; filename="products.csv"'
        )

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

    def stock_update_csv(self, request):

        if request.method == 'POST':

            form = ProductCSVImportForm(
                request.POST,
                request.FILES
            )

            if form.is_valid():

                try:
                    csv_file = form.cleaned_data['csv_file']

                    reader = csv.DictReader(
                        csv_file.read().decode('utf-8-sig').splitlines()
                    )

                    required = {'name', 'stock'}

                    if not required.issubset(reader.fieldnames or []):
                        raise ValueError(
                            'CSV must contain name and stock columns.'
                        )

                    updated = 0
                    errors = []

                    for row_number, row in enumerate(reader, start=2):

                        name = row['name'].strip()

                        try:
                            stock = int(row['stock'])

                            if stock < 0:
                                raise ValueError

                        except (ValueError, TypeError):
                            errors.append(
                                f'Row {row_number}: Invalid stock quantity.'
                            )
                            continue

                        product = Product.objects.filter(
                            name=name
                        ).first()

                        if not product:
                            errors.append(
                                f'Row {row_number}: {name} not found.'
                            )
                            continue

                        product.stock = stock
                        product.save(update_fields=['stock'])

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

                except Exception as e:

                    self.message_user(
                        request,
                        f'Stock update failed: {e}',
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

    def inventory_dashboard(self, request):

        products = Product.objects.select_related('category').all()

        total_products = products.count()

        total_stock = products.aggregate(
            total=Sum('stock')
        )['total'] or 0

        low_stock = products.filter(
            stock__gt=0,
            stock__lt=10
        )

        out_of_stock = products.filter(stock=0)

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
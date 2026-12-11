from django.shortcuts import render, get_object_or_404
from .models import Product, Category
from django.shortcuts import redirect
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from .forms import RegistrationForm
from django.contrib.auth.decorators import login_required
from django.db import transaction
from .models import Product, Category, Order, OrderItem,WishlistItem
from decimal import Decimal
from django.db.models import Avg,Count
from .models import ProductReview
from django.contrib import messages
from django.db.models import Avg,Count
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.db.models import Sum, F
from django.db.models.deletion import ProtectedError
from django.views.decorators.http import require_POST
from django.http import HttpResponseForbidden
from .forms import RegistrationForm, ProductForm, UserProfileForm
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from .models import CustomerAddress
from .forms import CustomerAddressForm
from .models import Coupon
from .forms import CouponForm
from django.utils import timezone
import csv
import io
from django.utils.text import slugify
from django.db import transaction
from decimal import Decimal, InvalidOperation
from django.core.paginator import Paginator
from django.db.models import Q

def product_list(request):
    products = Product.objects.filter(
        is_active=True
    ).annotate(
        average_rating=Avg('reviews__rating'),
        total_reviews=Count('reviews', distinct=True)
    )

    categories = Category.objects.all()

    search_query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    sort_by = request.GET.get('sort', 'newest')

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    if category_slug:
        products = products.filter(
            category__slug=category_slug
        )

    sort_options = {
        'newest': '-created_at',
        'price_low': 'price',
        'price_high': '-price',
        'name': 'name',
        'rating': '-average_rating',
    }

    products = products.order_by(
        sort_options.get(sort_by, '-created_at')
    )

    paginator = Paginator(products, 8)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'products': page_obj,
        'page_obj': page_obj,
        'categories': categories,
        'search_query': search_query,
        'selected_category': category_slug,
        'sort_by': sort_by,
    }

    return render(
        request,
        'store/product_list.html',
        context
    )

def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.annotate(
            average_rating=Avg('reviews__rating'),
            total_reviews=Count('reviews')
        ),
        slug=slug,
        is_active=True
    )

    reviews = ProductReview.objects.filter(
        product=product
    ).select_related('user')

    user_review = None

    if request.user.is_authenticated:
        user_review = ProductReview.objects.filter(
            product=product,
            user=request.user
        ).first()

    return render(request, 'store/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'average_rating': product.average_rating,
        'review_count': product.total_reviews,
        'user_review': user_review,
    })

@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id,
        is_active=True
    )

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        messages.error(request, 'Please enter a valid quantity.')
        return redirect('product_detail', slug=product.slug)

    if quantity < 1:
        messages.error(request, 'Quantity must be at least 1.')
        return redirect('product_detail', slug=product.slug)

    cart = request.session.get('cart', {})
    product_key = str(product.id)

    try:
        current_quantity = int(cart.get(product_key, 0))
    except (ValueError, TypeError):
        current_quantity = 0

    if current_quantity + quantity > product.stock:
        messages.error(
            request,
            f'Only {product.stock} units are available.'
        )
        return redirect('product_detail', slug=product.slug)

    cart[product_key] = current_quantity + quantity
    request.session['cart'] = cart

    messages.success(request, 'Product added to cart!')

    return redirect('cart_detail')


def cart_detail(request):
    cart = request.session.get('cart', {})
    cart_items = []
    total = 0

    for product_id, quantity in cart.items():
        try:
            product = Product.objects.get(
                id=product_id,
                is_active=True
            )

            subtotal = product.price * quantity

            cart_items.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal,
            })

            total += subtotal

        except Product.DoesNotExist:
            continue

    return render(request, 'store/cart.html', {
        'cart_items': cart_items,
        'total': total,
    })
@require_POST
def update_cart(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id,
        is_active=True
    )

    cart = request.session.get('cart', {})

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        messages.error(request, 'Invalid quantity.')
        return redirect('cart_detail')

    if quantity == 0:
        cart.pop(str(product_id), None)

    elif quantity < 0:
        messages.error(request, 'Quantity cannot be negative.')

    elif quantity > product.stock:
        messages.error(
            request,
            f'Only {product.stock} units are available.'
        )

    else:
        cart[str(product_id)] = quantity
        messages.success(request, 'Cart updated successfully!')

    request.session['cart'] = cart
    request.session.modified = True

    return redirect('cart_detail')


def remove_from_cart(request, product_id):
    if request.method == 'POST':
        cart = request.session.get('cart', {})
        cart.pop(str(product_id), None)
        request.session['cart'] = cart

    return redirect('cart_detail')

def register(request):

    if request.user.is_authenticated:
        return redirect('product_list')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('product_list')

    else:
        form = RegistrationForm()

    return render(request, 'registration/register.html', {
        'form': form
    })
@login_required
def checkout(request):
    cart = request.session.get('cart', {})

    if not cart:
        return redirect('cart_detail')

    cart_items = []
    total = Decimal('0.00')

    for product_id, quantity in cart.items():
        try:
            product = Product.objects.get(
                id=int(product_id),
                is_active=True
            )

            quantity = int(quantity)

            if quantity < 1:
                continue

            subtotal = product.price * quantity

            cart_items.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal
            })

            total += subtotal

        except (Product.DoesNotExist, ValueError, TypeError):
            continue

    if not cart_items:
        return redirect('cart_detail')

    def get_applied_coupon():
        code = request.session.get('coupon_code')

        if not code:
            return None

        try:
            return Coupon.objects.get(
                code=code,
                active=True,
                valid_from__lte=timezone.now(),
                valid_to__gte=timezone.now(),
                discount_percentage__gte=1,
                discount_percentage__lte=100
            )
        except Coupon.DoesNotExist:
            request.session.pop('coupon_code', None)
            return None

    coupon = get_applied_coupon()

    discount_amount = Decimal('0.00')

    if coupon:
        discount_amount = (
            total * Decimal(coupon.discount_percentage) /
            Decimal('100')
        ).quantize(Decimal('0.01'))

    payable_total = total - discount_amount

    def checkout_context(error=None):
        return {
            'cart_items': cart_items,
            'total': total,
            'coupon': coupon,
            'coupon_code': request.session.get('coupon_code', ''),
            'discount_amount': discount_amount,
            'payable_total': payable_total,
            'error': error
        }

    if request.method == 'POST':

        action = request.POST.get('action', 'place_order')

        if action == 'apply_coupon':

            entered_code = request.POST.get(
                'coupon_code', ''
            ).strip().upper()

            try:
                coupon = Coupon.objects.get(
                    code=entered_code,
                    active=True,
                    valid_from__lte=timezone.now(),
                    valid_to__gte=timezone.now(),
                    discount_percentage__gte=1,
                    discount_percentage__lte=100
                )

                request.session['coupon_code'] = coupon.code

                messages.success(
                    request,
                    f'{coupon.code} applied successfully!'
                )

            except Coupon.DoesNotExist:
                request.session.pop('coupon_code', None)

                return render(
                    request,
                    'store/checkout.html',
                    checkout_context(
                        'Invalid, expired, or inactive coupon code.'
                    )
                )

            return redirect('checkout')

        shipping_address = request.POST.get(
            'shipping_address', ''
        ).strip()

        if len(shipping_address) < 10:
            return render(
                request,
                'store/checkout.html',
                checkout_context(
                    'Please enter a complete delivery address.'
                )
            )

        coupon = get_applied_coupon()

        if request.session.get('coupon_code') and not coupon:
            return render(
                request,
                'store/checkout.html',
                checkout_context(
                    'Your coupon is no longer valid. Please apply another coupon.'
                )
            )

        discount_amount = Decimal('0.00')

        if coupon:
            discount_amount = (
                total * Decimal(coupon.discount_percentage) /
                Decimal('100')
            ).quantize(Decimal('0.01'))

        payable_total = total - discount_amount

        try:
            validated_items = [
                (int(product_id), int(quantity))
                for product_id, quantity in cart.items()
            ]

        except (ValueError, TypeError):
            return redirect('cart_detail')

        if any(quantity < 1 for _, quantity in validated_items):
            return redirect('cart_detail')

        with transaction.atomic():

            product_ids = [
                product_id
                for product_id, quantity in validated_items
            ]

            products = Product.objects.select_for_update().filter(
                id__in=product_ids,
                is_active=True
            )

            product_map = {
                product.id: product
                for product in products
            }

            for product_id, quantity in validated_items:

                product = product_map.get(product_id)

                if product is None:
                    return redirect('cart_detail')

                if quantity > product.stock:
                    return render(
                        request,
                        'store/checkout.html',
                        checkout_context(
                            f'Only {product.stock} units of {product.name} are available.'
                        )
                    )

            order = Order.objects.create(
                customer=request.user,
                shipping_address=shipping_address,
                status=Order.Status.PENDING,
                coupon=coupon,
                discount_amount=discount_amount
            )

            for product_id, quantity in validated_items:

                product = product_map[product_id]

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    price=product.price
                )

                product.stock -= quantity

                product.save(update_fields=['stock'])

        request.session['cart'] = {}
        request.session.pop('coupon_code', None)
        request.session.modified = True

        return redirect(
            'order_success',
            order_id=order.id
        )

    return render(
        request,
        'store/checkout.html',
        checkout_context()
    )
@login_required
def order_success(request, order_id):
    order = get_object_or_404(
        Order,
        id=order_id,
        customer=request.user
    )

    return render(request, 'store/order_success.html', {
        'order': order
    })
@login_required
def my_orders(request):
    orders = Order.objects.filter(
        customer=request.user
    ).prefetch_related('items__product')

    return render(request, 'store/my_orders.html', {
        'orders': orders
    })
@login_required
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product'),
        id=order_id
    )

    if order.customer != request.user and not request.user.is_staff:
        return HttpResponseForbidden("You cannot view this order.")

    return render(request, 'store/order_detail.html', {
        'order': order
    })
@login_required
def add_to_wishlist(request, product_id):
    if request.method == 'POST':
        product = get_object_or_404(
            Product,
            id=product_id,
            is_active=True
        )

        WishlistItem.objects.get_or_create(
            user=request.user,
            product=product
        )

    return redirect('my_wishlist')


@login_required
def remove_from_wishlist(request, item_id):
    if request.method == 'POST':
        item = get_object_or_404(
            WishlistItem,
            id=item_id,
            user=request.user
        )

        item.delete()

    return redirect('my_wishlist')


@login_required
def my_wishlist(request):
    wishlist_items = WishlistItem.objects.filter(
        user=request.user
    ).select_related('product')

    return render(request, 'store/wishlist.html', {
        'wishlist_items': wishlist_items
    })


@login_required
def add_wishlist_to_cart(request, product_id):
    if request.method == 'POST':
        product = get_object_or_404(
            Product,
            id=product_id,
            is_active=True
        )

        if product.stock > 0:
            cart = request.session.get('cart', {})
            product_id = str(product.id)

            current_quantity = cart.get(product_id, 0)

            if current_quantity < product.stock:
                cart[product_id] = current_quantity + 1
                request.session['cart'] = cart

    return redirect('cart_detail')
@login_required
def submit_review(request, product_id):
    if request.method == 'POST':
        product = get_object_or_404(
            Product,
            id=product_id,
            is_active=True
        )

        rating = request.POST.get('rating')
        comment = request.POST.get('comment', '').strip()

        try:
            rating = int(rating)
        except (ValueError, TypeError):
            messages.error(request, 'Please select a valid rating.')
            return redirect('product_detail', slug=product.slug)

        if rating < 1 or rating > 5 or not comment:
            messages.error(request, 'Please provide a rating and review.')
            return redirect('product_detail', slug=product.slug)

        ProductReview.objects.update_or_create(
            user=request.user,
            product=product,
            defaults={
                'rating': rating,
                'comment': comment,
            }
        )

        messages.success(request, 'Your review has been submitted!')

    return redirect('product_detail', slug=product.slug)
@login_required
@require_POST
def delete_review(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id,
        is_active=True
    )

    review = get_object_or_404(
        ProductReview,
        product=product,
        user=request.user
    )

    review.delete()

    messages.success(request, 'Your review has been deleted.')

    return redirect('product_detail', slug=product.slug)
@staff_member_required
def admin_dashboard(request):

    User = get_user_model()

    total_products = Product.objects.count()

    total_customers = User.objects.filter(
        is_staff=False
    ).count()

    total_orders = Order.objects.count()

    pending_orders = Order.objects.filter(
        status=Order.Status.PENDING
    ).count()

    shipped_orders = Order.objects.filter(
        status=Order.Status.SHIPPED
    ).count()

    revenue = OrderItem.objects.filter(
        order__status__in=[
            Order.Status.PAID,
            Order.Status.SHIPPED
        ]
    ).aggregate(
        total=Sum(F('price') * F('quantity'))
    )['total'] or 0

    low_stock_products = Product.objects.filter(
        stock__lte=5,
        is_active=True
    )

    recent_orders = Order.objects.select_related(
        'customer'
    ).order_by('-created_at')[:5]

    context = {
        'total_products': total_products,
        'total_customers': total_customers,
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'shipped_orders': shipped_orders,
        'revenue': revenue,
        'low_stock_products': low_stock_products,
        'recent_orders': recent_orders,
    }

    return render(
        request,
        'store/admin_dashboard.html',
        context
    )
@staff_member_required
def product_management(request):

    products = Product.objects.all().order_by('-created_at')

    search_query = request.GET.get('q', '')

    if search_query:
        products = products.filter(
            name__icontains=search_query
        )

    return render(request, 'store/product_management.html', {
        'products': products,
        'search_query': search_query,
    })


@staff_member_required
def add_product(request):

    if request.method == 'POST':
        form = ProductForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Product added successfully!'
            )

            return redirect('product_management')

    else:
        form = ProductForm()

    return render(request, 'store/product_form.html', {
        'form': form,
        'title': 'Add New Product',
    })
@staff_member_required
def import_products(request):

    if request.method == 'POST':
        csv_file = request.FILES.get('csv_file')

        if not csv_file:
            messages.error(request, 'Please select a CSV file.')
            return redirect('import_products')

        if not csv_file.name.lower().endswith('.csv'):
            messages.error(request, 'Please upload a CSV file.')
            return redirect('import_products')

        try:
            decoded_file = csv_file.read().decode('utf-8-sig')
            reader = csv.DictReader(io.StringIO(decoded_file))

            required_columns = {
                'name', 'category', 'price', 'stock', 'description'
            }

            if not reader.fieldnames or not required_columns.issubset(
                set(reader.fieldnames)
            ):
                messages.error(
                    request,
                    'CSV must contain name, category, price, stock and description columns.'
                )
                return redirect('import_products')

            imported_count = 0
            errors = []

            with transaction.atomic():
                for row_number, row in enumerate(reader, start=2):
                    try:
                        name = (row.get('name') or '').strip()
                        category_name = (row.get('category') or '').strip()
                        description = (row.get('description') or '').strip()

                        if not name:
                            raise ValueError('Product name is missing.')

                        price = Decimal(row.get('price', '').strip())
                        stock = int(row.get('stock', '').strip())

                        if price <= 0 or stock < 0:
                            raise ValueError('Invalid price or stock.')

                        category = None

                        if category_name:
                            category_slug = slugify(category_name)

                            category, created = Category.objects.get_or_create(
                                name=category_name,
                                defaults={'slug': category_slug}
                            )

                        base_slug = slugify(name)
                        product_slug = base_slug
                        counter = 1

                        while Product.objects.filter(
                            slug=product_slug
                        ).exists():
                            counter += 1
                            product_slug = f'{base_slug}-{counter}'

                        Product.objects.create(
                            name=name,
                            slug=product_slug,
                            description=description,
                            category=category,
                            price=price,
                            stock=stock,
                            is_active=True
                        )

                        imported_count += 1

                    except (ValueError, InvalidOperation, TypeError) as error:
                        errors.append(f'Row {row_number}: {error}')

            messages.success(
                request,
                f'{imported_count} products imported successfully!'
            )

            for error in errors[:10]:
                messages.warning(request, error)

            return redirect('product_management')

        except UnicodeDecodeError:
            messages.error(request, 'Unable to read the CSV file. Use UTF-8 encoding.')
            return redirect('import_products')

    return render(request, 'store/import_products.html')


@staff_member_required
def edit_product(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    if request.method == 'POST':
        form = ProductForm(
            request.POST,
            request.FILES,
            instance=product
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Product updated successfully!'
            )

            return redirect('product_management')

    else:
        form = ProductForm(instance=product)

    return render(request, 'store/product_form.html', {
        'form': form,
        'title': 'Edit Product',
    })

@staff_member_required
def delete_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    if request.method == 'POST':
        try:
            product.delete()
            messages.success(request, 'Product deleted successfully!')

        except ProtectedError:
            product.is_active = False
            product.save(update_fields=['is_active'])

            messages.warning(
                request,
                'This product is already associated with an order. '
                'It has been deactivated instead of deleted.'
            )

        return redirect('product_management')

    return render(request, 'store/product_confirm_delete.html', {
        'product': product,
    })
@staff_member_required
def order_management(request):
    orders = Order.objects.select_related(
        'customer'
    ).prefetch_related(
        'items__product'
    ).all()

    status = request.GET.get('status', '')
    search = request.GET.get('q', '')

    if status:
        orders = orders.filter(status=status)

    if search:
        orders = orders.filter(
            customer__username__icontains=search
        )

    return render(request, 'store/order_management.html', {
        'orders': orders,
        'selected_status': status,
        'search_query': search,
        'status_choices': Order.Status.choices,
    })
@staff_member_required
@require_POST
def update_order_status(request, order_id):
    new_status = request.POST.get('status')

    allowed_transitions = {
        Order.Status.PENDING: [
            Order.Status.PAID,
            Order.Status.CANCELLED
        ],
        Order.Status.PAID: [
            Order.Status.SHIPPED
        ],
        Order.Status.SHIPPED: [
            Order.Status.DELIVERED
        ],
    }

    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            id=order_id
        )

        if new_status not in Order.Status.values:
            messages.error(request, 'Invalid order status.')
            return redirect('order_management')

        if new_status not in allowed_transitions.get(order.status, []):
            messages.error(
                request,
                'This order status change is not allowed.'
            )
            return redirect('order_management')

        if new_status == Order.Status.CANCELLED:
            items = list(order.items.all())

            product_ids = [item.product_id for item in items]

            products = {
                product.id: product
                for product in Product.objects.select_for_update()
                .filter(id__in=product_ids)
                .order_by('id')
            }

            for item in items:
                product = products[item.product_id]
                product.stock += item.quantity

            for product in products.values():
                product.save(update_fields=['stock'])

        order.status = new_status
        order.save(update_fields=['status', 'updated_at'])

    messages.success(
        request,
        f'Order #{order.id} status updated successfully.'
    )

    return redirect('order_management')

@login_required
def profile(request):

    if request.method == 'POST':
        form = UserProfileForm(
            request.POST,
            instance=request.user
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Your profile has been updated successfully!'
            )

            return redirect('profile')

    else:
        form = UserProfileForm(instance=request.user)

    return render(request, 'store/profile.html', {
        'form': form
    })
@login_required
def change_password(request):

    if request.method == 'POST':
        form = PasswordChangeForm(
            user=request.user,
            data=request.POST
        )

        if form.is_valid():
            user = form.save()

            update_session_auth_hash(request, user)

            messages.success(
                request,
                'Your password has been changed successfully!'
            )

            return redirect('change_password')

    else:
        form = PasswordChangeForm(user=request.user)

    return render(request, 'store/change_password.html', {
        'form': form
    })
@login_required
def saved_address(request):

    address, created = CustomerAddress.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':

        form = CustomerAddressForm(
            request.POST,
            instance=address
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Delivery information saved successfully!'
            )

            return redirect('saved_address')

    else:
        form = CustomerAddressForm(instance=address)

    return render(request, 'store/saved_address.html', {
        'form': form,
        'address': address
    })
@staff_member_required
def add_coupon(request):
    if request.method == 'POST':
        form = CouponForm(request.POST)

        if form.is_valid():
            coupon = form.save(commit=False)
            coupon.code = coupon.code.strip().upper()
            coupon.save()

            messages.success(request, 'Coupon created successfully!')
            return redirect('coupon_management')
    else:
        form = CouponForm()

    return render(request, 'store/coupon_form.html', {
        'form': form
    })
@staff_member_required
def coupon_management(request):
    coupons = Coupon.objects.all().order_by('-id')

    return render(request, 'store/coupon_management.html', {
        'coupons': coupons
    })
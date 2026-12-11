from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [

    # Products
    path('', views.product_list, name='product_list'),
    path(
        'product/<slug:slug>/',
        views.product_detail,
        name='product_detail'
    ),

    # Product Management
    path(
        'product-management/',
        views.product_management,
        name='product_management'
    ),
    path(
        'product/add/',
        views.add_product,
        name='add_product'
    ),
    path(
        'product/edit/<int:product_id>/',
        views.edit_product,
        name='edit_product'
    ),
    path(
        'product/delete/<int:product_id>/',
        views.delete_product,
        name='delete_product'
    ),

    # Cart
    path('cart/', views.cart_detail, name='cart'),
    path('cart/', views.cart_detail, name='cart_detail'),
    path(
        'cart/add/<int:product_id>/',
        views.add_to_cart,
        name='add_to_cart'
    ),
    path(
        'cart/remove/<int:product_id>/',
        views.remove_from_cart,
        name='remove_from_cart'
    ),

    # Registration and Authentication
    path('register/', views.register, name='register'),
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='registration/login.html'
        ),
        name='login'
    ),
    path(
        'logout/',
        auth_views.LogoutView.as_view(),
        name='logout'
    ),

    # Checkout and Orders
    path('checkout/', views.checkout, name='checkout'),
    path(
        'order-success/<int:order_id>/',
        views.order_success,
        name='order_success'
    ),
    path('my-orders/', views.my_orders, name='my_orders'),
    path(
        'order/<int:order_id>/',
        views.order_detail,
        name='order_detail'
    ),

    # Wishlist
    path('wishlist/', views.my_wishlist, name='wishlist'),
    path('wishlist/', views.my_wishlist, name='my_wishlist'),
    path(
        'wishlist/add/<int:product_id>/',
        views.add_to_wishlist,
        name='add_to_wishlist'
    ),
    path(
        'wishlist/remove/<int:item_id>/',
        views.remove_from_wishlist,
        name='remove_from_wishlist'
    ),
    path(
        'wishlist/move-to-cart/<int:product_id>/',
        views.add_wishlist_to_cart,
        name='add_wishlist_to_cart'
    ),

    # Product Reviews
    path(
        'review/submit/<int:product_id>/',
        views.submit_review,
        name='submit_review'
    ),
    path(
        'review/delete/<int:product_id>/',
        views.delete_review,
        name='delete_review'
    ),

    # Admin Dashboard
    path(
        'admin-dashboard/',
        views.admin_dashboard,
        name='admin_dashboard'
    ),
    path(
        'order-management/',
        views.order_management,
        name='order_management'
    ),
    path(
        'order/update/<int:order_id>/',
        views.update_order_status,
        name='update_order_status'
    ),

    # Customer Profile
    path('profile/', views.profile, name='profile'),
    path(
        'change-password/',
        views.change_password,
        name='change_password'
    ),
    path(
        'saved-address/',
        views.saved_address,
        name='saved_address'
    ),

    # Coupons
    path(
        'coupons/',
        views.coupon_management,
        name='coupon_management'
    ),
    path(
        'coupons/add/',
        views.add_coupon,
        name='add_coupon'
    ),
    path(
        'products/import/',
        views.import_products,
        name='import_products'
    ),
    path(
        'cart/update/<int:product_id>/',
        views.update_cart,
        name='update_cart'
    ),
]
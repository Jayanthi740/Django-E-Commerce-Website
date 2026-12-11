# 🛍️ Jayanthi's Store – Django E-Commerce Website

A modern, responsive e-commerce web application built using **Python and Django**. Jayanthi's Store provides a smooth online shopping experience with product management, shopping cart, wishlist, customer reviews, order tracking and inventory management.

## 🚀 Project Overview

Jayanthi's Store is a full-stack e-commerce application designed to simplify online shopping and store management.

Customers can browse products, search by category, add items to their cart, manage wishlists, place orders and track their purchases. Administrators can manage products, inventory and customer orders through Django Admin.

## ✨ Features

### 🛒 Customer Features
- User registration and login
- Secure logout functionality
- Browse available products
- Product categories and filtering
- Product search functionality
- Product details with images and pricing
- Add products to shopping cart
- Update and remove cart items
- Wishlist management
- Product reviews and star ratings
- Checkout and order placement
- View order history
- Order details and tracking
- Coupon and discount support
- Customer address management

### ⚙️ Admin Features
- Product management
- Category management
- CSV product import and export
- Bulk stock updates
- Inventory dashboard
- Order management
- Order status management
- Customer and product administration

### 🎨 UI Features
- Professional navy-blue theme
- Responsive design
- Modern product cards
- Clean navigation
- User-friendly shopping interface

## 🧰 Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django | Web framework |
| HTML5 | Page structure |
| CSS3 | Styling and responsive design |
| JavaScript | Frontend interactions |
| SQLite | Database (if configured) |
| MySQL | Database option |
| Bootstrap | UI framework (if used) |
| Git & GitHub | Version control |

## 📂 Project Structure

```text
Django_Ecommerce/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── store/
│   ├── migrations/
│   ├── templates/
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   └── forms.py
│
├── templates/
├── static/
├── media/
│
├── manage.py
├── requirements.txt
├── .gitignore
└── README.md
```

*Note: The structure may vary slightly depending on the current project configuration.*

## 💻 Installation and Setup

Follow these steps to run the project locally.

### 1. Clone the Repository

```bash
git clone https://github.com/Jayanthi740/Jayanthis-Store.git
```

### 2. Navigate to the Project Folder

```bash
cd Django_Ecommerce
```

### 3. Create a Virtual Environment

```bash
python -m venv .venv
```

### 4. Activate the Virtual Environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Apply Database Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### 7. Create an Admin Account

```bash
python manage.py createsuperuser
```

### 8. Start the Development Server

```bash
python manage.py runserver
```

### 9. Open the Application

Visit:

```text
http://127.0.0.1:8000/
```

**Django Admin:**

```text
http://127.0.0.1:8000/admin/
```

## 🔐 Security Notes

- Do not upload passwords, secret keys or API credentials to GitHub.
- Keep sensitive environment variables in a `.env` file.
- Do not use Django's development server for production deployment.
- Configure production database and security settings before deployment.

## 🎯 Future Enhancements

- Online payment gateway integration
- Email notifications for orders
- Advanced product recommendations
- Improved product filtering
- Customer dashboard enhancements
- Production deployment

## 👩‍💻 Developer

**GH Jayanthi**

B.Tech – Computer Science and Engineering

**Technical Skills:**
- Python
- Django
- Django REST Framework
- MySQL
- MongoDB
- HTML, CSS and JavaScript

### Connect With Me

- **GitHub:** https://github.com/Jayanthi740
- **LinkedIn:** https://www.linkedin.com/in/gh-jayanthi-397b67337/

---

⭐ If you find this project interesting, feel free to explore the repository!

**Built with ❤️ using Python and Django.**

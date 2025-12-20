import re
import os
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import date
from models import db, User, Product, Order, Supplier, Warehouse
from werkzeug.utils import secure_filename
from werkzeug import security
from sqlalchemy import or_, and_

UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app = Flask(__name__)
app.secret_key = 'supersecret123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://flaskuser:flaskpass@localhost/wholesale_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

def is_valid_email(email):
    return re.match(r"[^@]+@[^@]+\.[^@]+", email)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def is_admin_or_manager():
    return current_user.is_authenticated and current_user.role in ('admin', 'manager')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password'].strip()
        if not username:
            flash('Логін не може бути порожнім!')
            return render_template('register.html')
        if not is_valid_email(email):
            flash('Некоректний email!')
            return render_template('register.html')
        if User.query.filter_by(username=username).first():
            flash('Такий логін вже існує!')
            return render_template('register.html')
        if User.query.filter_by(email=email).first():
            flash('Користувач з таким email вже існує!')
            return render_template('register.html')

        new_user = User(username=username, email=email, password=password, role='user')
        db.session.add(new_user)
        db.session.commit()
        flash('Реєстрація успішна! Тепер ви можете увійти.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.password == password:
            login_user(user)
            flash('Ласкаво просимо, ' + user.username)
            return redirect(url_for('products'))
        else:
            flash('Невірний логін або пароль')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Ви вийшли із системи.')
    return redirect(url_for('login'))

@app.route('/')
@login_required
def home():
    return redirect(url_for('products'))

@app.route('/products')
@login_required
def products():
    search = request.args.get('search', '').strip()
    supplier_id = request.args.get('supplier_id', '').strip()
    warehouse_id = request.args.get('warehouse_id', '').strip()
    price_min = request.args.get('price_min', '').strip()
    price_max = request.args.get('price_max', '').strip()
    qty_min = request.args.get('qty_min', '').strip()
    qty_max = request.args.get('qty_max', '').strip()

    query = Product.query

    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Product.name.ilike(like),
                Product.sku.ilike(like),
                Product.description.ilike(like)
            )
        )

    if supplier_id:
        try:
            query = query.filter(Product.supplier_id == int(supplier_id))
        except ValueError:
            flash('Некоректний постачальник у фільтрі.')

    if warehouse_id:
        try:
            query = query.filter(Product.warehouse_id == int(warehouse_id))
        except ValueError:
            flash('Некоректний склад у фільтрі.')

    if price_min:
        try:
            query = query.filter(Product.price >= float(price_min))
        except ValueError:
            flash('Мінімальна ціна повинна бути числом!')
    if price_max:
        try:
            query = query.filter(Product.price <= float(price_max))
        except ValueError:
            flash('Максимальна ціна повинна бути числом!')

    if qty_min:
        try:
            query = query.filter(Product.quantity >= int(qty_min))
        except ValueError:
            flash('Мінімальна кількість повинна бути числом!')
    if qty_max:
        try:
            query = query.filter(Product.quantity <= int(qty_max))
        except ValueError:
            flash('Максимальна кількість повинна бути числом!')

    products = query.order_by(Product.name).all()

    suppliers = Supplier.query.order_by(Supplier.name).all()
    warehouses = Warehouse.query.order_by(Warehouse.name).all()

    return render_template(
        'products.html',
        products=products,
        suppliers=suppliers,
        warehouses=warehouses,
        search=search,
        supplier_id=supplier_id,
        warehouse_id=warehouse_id,
        price_min=price_min,
        price_max=price_max,
        qty_min=qty_min,
        qty_max=qty_max,
    )

@app.route('/add_product', methods=['GET', 'POST'])
@login_required
def add_product():
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    from models import Supplier, Warehouse

    suppliers = Supplier.query.order_by(Supplier.name).all()
    warehouses = Warehouse.query.order_by(Warehouse.name).all()

    if request.method == 'POST':
        name = request.form['name'].strip()
        sku = request.form['sku'].strip()
        price = float(request.form['price'])
        quantity = int(request.form['quantity'])
        description = request.form.get('description', '').strip()

        supplier_id = request.form.get('supplier_id')
        warehouse_id = request.form.get('warehouse_id')

        supplier_id = int(supplier_id) if supplier_id else None
        warehouse_id = int(warehouse_id) if warehouse_id else None

        if not name or not sku:
            flash('Назва та артикул обовʼязкові!')
            return render_template('add_product.html',
                                   suppliers=suppliers,
                                   warehouses=warehouses)

        product = Product(
            name=name,
            price=price,
            quantity=quantity,
            sku=sku,
            description=description,
            supplier_id=supplier_id,
            warehouse_id=warehouse_id
        )

        db.session.add(product)
        db.session.commit()

        photo = request.files.get('photo')
        if photo and allowed_file(photo.filename):
            filename = secure_filename(photo.filename)
            img_storage = os.path.join(app.config['UPLOAD_FOLDER'], f"{product.id}_{filename}")
            photo.save(img_storage)
            product.image_path = os.path.relpath(img_storage, app.root_path).replace("\\", "/")
            db.session.commit()

        flash('Товар додано.')
        return redirect(url_for('products'))

    return render_template('add_product.html',
                           suppliers=suppliers,
                           warehouses=warehouses)

@app.route('/order_product/<int:product_id>', methods=['GET', 'POST'])
@login_required
def order_product(product_id):
    product = Product.query.get_or_404(product_id)
    if product.quantity == 0:
        flash('Товару немає в наявності!')
        return redirect(url_for('products'))

    calculated_total = None
    discount = 0
    quantity = None
    contact = current_user.email or ""

    if request.method == 'POST':
        action = request.form.get('action')
        quantity_str = request.form.get('quantity', '').strip()
        contact = request.form.get('contact_info', '').strip()

        try:
            quantity = int(quantity_str)
        except (ValueError, TypeError):
            flash('Кількість повинна бути цілим числом!')
            return render_template(
                'order_product.html',
                product=product,
                calculated_total=None,
                discount=0,
                quantity=None,
                contact_info=contact,
            )

        if quantity < 1 or quantity > product.quantity:
            flash('Некоректна кількість')
            return render_template(
                'order_product.html',
                product=product,
                calculated_total=None,
                discount=0,
                quantity=None,
                contact_info=contact,
            )

        total = quantity * product.price
        discount = 0

        if total >= 1000:
            discount = 5

        if quantity > 50:
            discount = max(discount, 10)
        if quantity > 100:
            discount = max(discount, 15)
        if quantity > 200:
            discount = max(discount, 20)

        total_with_discount = total * (1 - discount / 100)
        calculated_total = round(total_with_discount, 2)

        if action == 'submit':
            order = Order(
                user_id=current_user.id,
                product_id=product.id,
                quantity=quantity,
                status='В обробці',
                order_date=date.today(),
                contact_info=contact,
                discount=discount,
                total_sum=calculated_total
            )
            product.quantity -= quantity
            db.session.add(order)
            db.session.commit()
            flash(f'Замовлення оформлено!{" Знижка: " + str(discount) + "%" if discount else ""}')
            return redirect(url_for('my_orders'))

    return render_template(
        'order_product.html',
        product=product,
        calculated_total=calculated_total,
        discount=discount,
        quantity=quantity,
        contact_info=contact,
    )

@app.route('/my_orders')
@login_required
def my_orders():
    search = request.args.get('search', '').strip()
    status = request.args.get('status', '').strip()
    date_from = request.args.get('date_from', '').strip()
    date_to = request.args.get('date_to', '').strip()
    total_min = request.args.get('total_min', '').strip()
    total_max = request.args.get('total_max', '').strip()

    query = Order.query.filter_by(user_id=current_user.id)

    if search:
        like = f"%{search}%"
        query = query.join(Product).filter(Product.name.ilike(like))

    if status:
        query = query.filter(Order.status == status)

    if date_from:
        query = query.filter(Order.order_date >= date_from)
    if date_to:
        query = query.filter(Order.order_date <= date_to)

    if total_min:
        try:
            query = query.filter(Order.total_sum >= float(total_min))
        except ValueError:
            flash('Мінімальна сума повинна бути числом!')
    if total_max:
        try:
            query = query.filter(Order.total_sum <= float(total_max))
        except ValueError:
            flash('Максимальна сума повинна бути числом!')

    orders = query.order_by(Order.order_date.desc()).all()
    statuses = ['В обробці', 'Доставлено', 'Скасовано']

    return render_template(
        'my_orders.html',
        orders=orders,
        statuses=statuses,
        search=search,
        status=status,
        date_from=date_from,
        date_to=date_to,
        total_min=total_min,
        total_max=total_max,
    )

@app.route('/all_orders')
@login_required
def all_orders():
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    status = request.args.get('status', '').strip()
    user_id = request.args.get('user_id', '').strip()
    product_id = request.args.get('product_id', '').strip()
    date_exact = request.args.get('date_exact', '').strip()
    search = request.args.get('search', '').strip()
    total_min = request.args.get('total_min', '').strip()
    total_max = request.args.get('total_max', '').strip()

    query = Order.query

    if search:
        like = f"%{search}%"
        query = query.join(User).join(Product).filter(
            or_(
                User.username.ilike(like),
                Product.name.ilike(like)
            )
        )

    if status:
        query = query.filter(Order.status == status)

    if user_id:
        try:
            query = query.filter(Order.user_id == int(user_id))
        except ValueError:
            flash('Некоректний користувач у фільтрі.')

    if product_id:
        try:
            query = query.filter(Order.product_id == int(product_id))
        except ValueError:
            flash('Некоректний товар у фільтрі.')

    if date_exact:
        query = query.filter(Order.order_date == date_exact)

    if total_min:
        try:
            query = query.filter(Order.total_sum >= float(total_min))
        except ValueError:
            flash('Мінімальна сума повинна бути числом.')
    if total_max:
        try:
            query = query.filter(Order.total_sum <= float(total_max))
        except ValueError:
            flash('Максимальна сума повинна бути числом.')

    orders = query.order_by(Order.order_date.desc()).all()

    users = User.query.order_by(User.username).all()
    products = Product.query.order_by(Product.name).all()

    filters = {
        'status': status,
        'user_id': user_id,
        'product_id': product_id,
        'date_exact': date_exact,
        'search': search,
        'total_min': total_min,
        'total_max': total_max,
    }

    return render_template(
        'all_orders.html',
        orders=orders,
        users=users,
        products=products,
        filters=filters,
    )

@app.route('/users', methods=['GET', 'POST'])
@login_required
def users():
    if not current_user.is_admin:
        flash('Доступ лише для адміністратора!')
        return redirect(url_for('products'))

    if request.method == 'POST':
        user_id = request.form.get('user_id')
        new_role = request.form.get('role')

        if not user_id or not new_role:
            flash('Не вказано користувача або роль.')
            return redirect(url_for('users'))

        if new_role not in ('user', 'manager', 'admin'):
            flash('Некоректна роль.')
            return redirect(url_for('users'))

        user = User.query.get_or_404(user_id)

        if user.id == current_user.id:
            flash('Неможливо змінити власну роль.')
            return redirect(url_for('users'))

        user.role = new_role
        db.session.commit()
        flash(f'Роль користувача {user.username} змінено на {new_role}.')
        return redirect(url_for('users'))

    search = request.args.get('search', '').strip()
    role = request.args.get('role', '').strip()

    query = User.query

    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                User.username.ilike(like),
                User.email.ilike(like)
            )
        )


    if role:
        query = query.filter(User.role == role)

    users = query.order_by(User.username).all()
    roles = ['user', 'manager', 'admin']

    return render_template(
        'users.html',
        users=users,
        roles=roles,
        search=search,
        role=role,
    )


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        if 'email' in request.form:
            new_email = request.form['email'].strip()
            if not is_valid_email(new_email):
                flash('Некоректний email!')
                return render_template('profile.html')
            if User.query.filter(User.email == new_email, User.id != current_user.id).first():
                flash('Такий email вже зайнятий!')
                return render_template('profile.html')
            current_user.email = new_email
            db.session.commit()
            flash('Email оновлено!')
        elif 'current_password' in request.form and 'new_password' in request.form:
            curpwd = request.form['current_password']
            newpwd = request.form['new_password']
            confpwd = request.form['confirm_password']
            if curpwd != current_user.password:
                flash('Неправильний поточний пароль!')
            elif len(newpwd) < 4:
                flash('Новий пароль надто короткий!')
            elif newpwd != confpwd:
                flash('Підтвердження пароля не збігається!')
            else:
                current_user.password = newpwd
                db.session.commit()
                flash('Пароль успішно змінено!')
    return render_template('profile.html')

@app.route('/cancel_order/<int:order_id>', methods=['POST'])
@login_required
def cancel_order(order_id):
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id and current_user.role != 'admin':
        flash('Ви не можете відмінити це замовлення.')
        return redirect(url_for('my_orders'))
    if order.status != 'В обробці':
        flash('Не можна відмінити це замовлення.')
        return redirect(url_for('my_orders'))
    order.status = 'Скасовано'
    order.product.quantity += order.quantity
    db.session.commit()
    flash('Замовлення відмінено.')
    return redirect(url_for('my_orders'))

@app.route('/confirm_delivery/<int:order_id>', methods=['POST'])
@login_required
def confirm_delivery(order_id):
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id:
        flash('Ви не можете підтвердити це замовлення.')
        return redirect(url_for('my_orders'))
    if order.status != 'В обробці':
        flash('Можна підтверджувати тільки замовлення в обробці!')
        return redirect(url_for('my_orders'))
    order.status = 'Доставлено'
    db.session.commit()
    flash('Дякуємо, що підтвердили отримання!')
    return redirect(url_for('my_orders'))

@app.route('/delete_order/<int:order_id>', methods=['POST'])
@login_required
def delete_order(order_id):
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id:
        flash('Ви не можете видаляти це замовлення.')
        return redirect(url_for('my_orders'))
    if order.status not in ['Доставлено', 'Скасовано']:
        flash('Видаляти можна лише доставлені або скасовані замовлення.')
        return redirect(url_for('my_orders'))
    db.session.delete(order)
    db.session.commit()
    flash('Замовлення видалено.')
    return redirect(url_for('my_orders'))

@app.route('/edit_order/<int:order_id>', methods=['GET', 'POST'])
@login_required
def edit_order(order_id):
    if not is_admin_or_manager():
        flash('Лише адміністратор або менеджер може редагувати замовлення.')
        return redirect(url_for('all_orders'))
    order = Order.query.get_or_404(order_id)
    products = Product.query.all()
    
    if request.method == 'POST':
        new_status = request.form.get('new_status', order.status)
        new_product_id = int(request.form.get('product_id', order.product_id))
        new_quantity = int(request.form.get('quantity', order.quantity))
        new_contact = request.form.get('contact_info', order.contact_info)

        order.status = new_status

        if (new_product_id != order.product_id) or (new_quantity != order.quantity):
            order.product.quantity += order.quantity
            new_product = Product.query.get(new_product_id)
            if new_product.quantity < new_quantity:
                flash('Недостатньо товару на складі для цієї операції!')
                return redirect(url_for('edit_order', order_id=order.id))
            new_product.quantity -= new_quantity
            order.product_id = new_product_id
            order.quantity = new_quantity

        order.contact_info = new_contact
        db.session.commit()
        flash('Замовлення оновлено!')
        return redirect(url_for('all_orders'))

    return render_template('edit_order.html', order=order, products=products)


@app.route('/delete_product/<int:product_id>')
@login_required
def delete_product(product_id):
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    flash('Товар видалено.')
    return redirect(url_for('products'))

@app.route('/edit_product/<int:product_id>', methods=['GET', 'POST'])
@login_required
def edit_product(product_id):
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))
    product = Product.query.get_or_404(product_id)
    if request.method == 'POST':
        product.name = request.form['name']
        product.price = float(request.form['price'])
        product.quantity = int(request.form['quantity'])
        photo = request.files.get('photo')
        if photo and allowed_file(photo.filename):
            if product.image_path:
                try:
                    os.remove(os.path.join(app.root_path, product.image_path))
                except Exception:
                    pass
            filename = secure_filename(photo.filename)
            img_storage = os.path.join(app.config['UPLOAD_FOLDER'], f"{product.id}_{filename}")
            photo.save(img_storage)
            product.image_path = os.path.relpath(img_storage, app.root_path).replace("\\", "/")

        db.session.commit()
        flash('Товар оновлено.')
        return redirect(url_for('products'))

    return render_template('edit_product.html', product=product)

@app.route('/delete_product_photo/<int:product_id>', methods=['POST'])
@login_required
def delete_product_photo(product_id):
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    product = Product.query.get_or_404(product_id)
    if product.image_path:
        try:
            os.remove(os.path.join(app.root_path, product.image_path))
        except Exception:
            pass
        product.image_path = None
        db.session.commit()
        flash('Фото товару видалено.')

    return redirect(url_for('edit_product', product_id=product.id))

@app.route('/suppliers')
@login_required
def suppliers():
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    name = request.args.get('name', '').strip()
    contact = request.args.get('contact', '').strip()
    phone = request.args.get('phone', '').strip()
    email = request.args.get('email', '').strip()
    addr = request.args.get('addr', '').strip()

    query = Supplier.query

    if name:
        query = query.filter(Supplier.name.ilike(f"%{name}%"))
    if contact:
        query = query.filter(Supplier.contact_person.ilike(f"%{contact}%"))
    if phone:
        query = query.filter(Supplier.phone.ilike(f"%{phone}%"))
    if email:
        query = query.filter(Supplier.email.ilike(f"%{email}%"))
    if addr:
        query = query.filter(Supplier.address.ilike(f"%{addr}%"))

    suppliers = query.order_by(Supplier.id).all()

    return render_template(
        'suppliers.html',
        suppliers=suppliers,
        name=name,
        contact=contact,
        phone=phone,
        email=email,
        addr=addr,
    )


@app.route('/suppliers/add', methods=['GET', 'POST'])
@login_required
def add_supplier():
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    if request.method == 'POST':
        name = request.form['name'].strip()
        contact_person = request.form['contact_person'].strip()
        phone = request.form['phone'].strip()
        email = request.form['email'].strip()
        address = request.form['address'].strip()

        if not name:
            flash('Назва постачальника не може бути порожньою!')
            return render_template('add_supplier.html')

        supplier = Supplier(
            name=name,
            contact_person=contact_person,
            phone=phone,
            email=email,
            address=address
        )
        db.session.add(supplier)
        db.session.commit()
        flash('Постачальника додано.')
        return redirect(url_for('suppliers'))

    return render_template('add_supplier.html')


@app.route('/suppliers/<int:supplier_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_supplier(supplier_id):
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    supplier = Supplier.query.get_or_404(supplier_id)

    if request.method == 'POST':
        supplier.name = request.form['name'].strip()
        supplier.contact_person = request.form.get('contact_person', '').strip()
        supplier.phone = request.form.get('phone', '').strip()
        supplier.email = request.form.get('email', '').strip()
        supplier.address = request.form.get('address', '').strip()

        if not supplier.name:
            flash('Назва постачальника не може бути порожньою!')
            return render_template('edit_supplier.html', supplier=supplier)

        db.session.commit()
        flash('Дані постачальника оновлено.')
        return redirect(url_for('suppliers'))

    return render_template('edit_supplier.html', supplier=supplier)


@app.route('/suppliers/<int:supplier_id>/delete', methods=['POST'])
@login_required
def delete_supplier(supplier_id):
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    supplier = Supplier.query.get_or_404(supplier_id)

    if supplier.products:
        flash('Неможливо видалити постачальника, у якого є товари.')
        return redirect(url_for('suppliers'))

    db.session.delete(supplier)
    db.session.commit()
    flash('Постачальника видалено.')
    return redirect(url_for('suppliers'))

@app.route('/warehouses')
@login_required
def warehouses():
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))
    
    name = request.args.get('name', '').strip()
    addr = request.args.get('addr', '').strip()
    manager = request.args.get('manager', '').strip()
    cap_min = request.args.get('cap_min', '').strip()
    cap_max = request.args.get('cap_max', '').strip()

    query = Warehouse.query

    if name:
        query = query.filter(Warehouse.name.ilike(f"%{name}%"))
    if addr:
        query = query.filter(Warehouse.address.ilike(f"%{addr}%"))
    if manager:
        query = query.filter(Warehouse.manager.ilike(f"%{manager}%"))

    if cap_min:
        try:
            query = query.filter(Warehouse.capacity >= int(cap_min))
        except ValueError:
            flash('Мінімальна місткість повинна бути числом!')
    if cap_max:
        try:
            query = query.filter(Warehouse.capacity <= int(cap_max))
        except ValueError:
            flash('Максимальна місткість повинна бути числом!')

    warehouses = query.order_by(Warehouse.id).all()

    return render_template(
        'warehouses.html',
        warehouses=warehouses,
        name=name,
        addr=addr,
        manager_name=manager,
        cap_min=cap_min,
        cap_max=cap_max,
    )

@app.route('/warehouses/add', methods=['GET', 'POST'])
@login_required
def add_warehouse():
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    if request.method == 'POST':
        name = request.form['name'].strip()
        address = request.form.get('address', '').strip()
        manager = request.form.get('manager', '').strip()
        capacity = request.form.get('capacity', '').strip()

        if not name:
            flash('Назва складу не може бути порожньою!')
            return render_template('add_warehouse.html')

        try:
            capacity_val = int(capacity) if capacity else None
        except ValueError:
            flash('Місткість повинна бути числом!')
            return render_template('add_warehouse.html')

        warehouse = Warehouse(
            name=name,
            address=address,
            manager=manager,
            capacity=capacity_val
        )
        db.session.add(warehouse)
        db.session.commit()
        flash('Склад додано.')
        return redirect(url_for('warehouses'))

    return render_template('add_warehouse.html')


@app.route('/warehouses/<int:warehouse_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_warehouse(warehouse_id):
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    warehouse = Warehouse.query.get_or_404(warehouse_id)

    if request.method == 'POST':
        warehouse.name = request.form['name'].strip()
        warehouse.address = request.form.get('address', '').strip()
        warehouse.manager = request.form.get('manager', '').strip()
        capacity = request.form.get('capacity', '').strip()

        try:
            warehouse.capacity = int(capacity) if capacity else None
        except ValueError:
            flash('Місткість повинна бути числом!')
            return render_template('edit_warehouse.html', warehouse=warehouse)

        if not warehouse.name:
            flash('Назва складу не може бути порожньою!')
            return render_template('edit_warehouse.html', warehouse=warehouse)

        db.session.commit()
        flash('Дані складу оновлено.')
        return redirect(url_for('warehouses'))

    return render_template('edit_warehouse.html', warehouse=warehouse)


@app.route('/warehouses/<int:warehouse_id>/delete', methods=['POST'])
@login_required
def delete_warehouse(warehouse_id):
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))
    
    warehouse = Warehouse.query.get_or_404(warehouse_id)

    if warehouse.products:
        flash('Неможливо видалити склад, на якому є товари.')
        return redirect(url_for('warehouses'))

    db.session.delete(warehouse)
    db.session.commit()
    flash('Склад видалено.')
    return redirect(url_for('warehouses'))

@app.route('/set_order_status/<int:order_id>/<status>', methods=['POST'])
@login_required
def set_order_status(order_id, status):
    if not is_admin_or_manager():
        flash('Доступ лише для адміністратора або менеджера!')
        return redirect(url_for('products'))

    order = Order.query.get_or_404(order_id)
    if status not in ['В обробці', 'Доставлено', 'Скасовано']:
        flash('Некоректний статус.')
        return redirect(url_for('all_orders'))

    order.status = status
    db.session.commit()
    flash('Статус замовлення оновлено.')
    return redirect(url_for('all_orders'))

if __name__ == '__main__':
    app.run(debug=True)
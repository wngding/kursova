import re
import os
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import date
from models import db, User, Product, Order
from werkzeug.utils import secure_filename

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
    prods = Product.query.all()
    return render_template('products.html', products=prods)

@app.route('/add_product', methods=['GET', 'POST'])
@login_required
def add_product():
    if current_user.role != 'admin':
        flash('Доступ лише для адміністратора!')
        return redirect(url_for('products'))
    if request.method == 'POST':
        name = request.form['name']
        sku = request.form['sku']
        price = float(request.form['price'])
        quantity = int(request.form['quantity'])
        description = request.form.get('description', '')

        product = Product(name=name, price=price, quantity=quantity, sku=sku, description=description)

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
    return render_template('add_product.html')

@app.route('/order_product/<int:product_id>', methods=['GET', 'POST'])
@login_required
def order_product(product_id):
    product = Product.query.get_or_404(product_id)
    if product.quantity == 0:
        flash('Товару немає в наявності!')
        return redirect(url_for('products'))
    if request.method == 'POST':
        quantity = int(request.form['quantity'])
        contact = request.form['contact_info']
        if quantity < 1 or quantity > product.quantity:
            flash('Некоректна кількість')
            return render_template('order_product.html', product=product)

        discount = 0
        total = quantity * product.price

        # Знижка по сумі (наприклад, 5% при сумі > 1000 грн)
        if total >= 1000:
            discount = 5  # 5%
        # Знижка по об'єму (наприклад, 7% при кількості > 10)
        if quantity > 50:
            discount = max(discount, 10)  # якщо обидва діють — більше
        if quantity > 100:
            discount = max(discount, 15)  
        if quantity > 200:
            discount = max(discount, 20)  
        total_with_discount = total * (1 - discount/100)

        order = Order(
            user_id=current_user.id,
            product_id=product.id,
            quantity=quantity,
            status='В обробці',
            order_date=date.today(),
            contact_info=contact,
            discount=discount,
            total_sum=total_with_discount
        )
        product.quantity -= quantity
        db.session.add(order)
        db.session.commit()
        flash(f'Замовлення оформлено!{" Знижка: " + str(discount) + "%" if discount else ""}')
        return redirect(url_for('my_orders'))
    return render_template('order_product.html', product=product)

@app.route('/my_orders')
@login_required
def my_orders():
    orders = Order.query.filter_by(user_id=current_user.id).all()
    return render_template('my_orders.html', orders=orders)

@app.route('/all_orders', methods=['GET'])
@login_required
def all_orders():
    if current_user.role != 'admin':
        flash('Доступ лише для адміністратора!')
        return redirect(url_for('products'))

    # Отримуємо параметри фільтрів з get-запиту
    status = request.args.get('status', '')
    user_id = request.args.get('user_id', '')
    product_id = request.args.get('product_id', '')
    date_exact = request.args.get('date_exact', '')

    # Будуємо запит із фільтрами
    query = Order.query
    if status:
        query = query.filter(Order.status == status)
    if user_id:
        query = query.filter(Order.user_id == int(user_id))
    if product_id:
        query = query.filter(Order.product_id == int(product_id))
    if date_exact:
        query = query.filter(Order.order_date == date_exact)

    orders = query.order_by(Order.order_date.desc()).all()
    users = User.query.all()
    products = Product.query.all()
    filters = {
        'status': status,
        'user_id': user_id,
        'product_id': product_id,
        'date_exact': date_exact
    }

    return render_template(
        'all_orders.html',
        orders=orders,
        users=users,
        products=products,
        filters=filters
    )

@app.route('/users')
@login_required
def users():
    if current_user.role != 'admin':
        flash('Доступ заборонено!')
        return redirect(url_for('index'))
    users = User.query.order_by(User.id).all()
    return render_template('users.html', users=users)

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

# --- Скасування замовлення користувачем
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
    # повертаємо товар на склад
    order.product.quantity += order.quantity
    db.session.commit()
    flash('Замовлення відмінено.')
    return redirect(url_for('my_orders'))

@app.route('/confirm_delivery/<int:order_id>', methods=['POST'])
@login_required
def confirm_delivery(order_id):
    order = Order.query.get_or_404(order_id)
    # Тільки власник замовлення може підтвердити доставку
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
    # Тільки власник може видалити своє замовлення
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
    if current_user.role != 'admin':
        flash('Лише адмін може редагувати замовлення.')
        return redirect(url_for('all_orders'))
    order = Order.query.get_or_404(order_id)
    products = Product.query.all()
    
    if request.method == 'POST':
        new_status = request.form.get('new_status', order.status)
        new_product_id = int(request.form.get('product_id', order.product_id))
        new_quantity = int(request.form.get('quantity', order.quantity))
        new_contact = request.form.get('contact_info', order.contact_info)

        order.status = new_status

        # Оновлення продукту і кількості зі зміною залишків на складі
        if (new_product_id != order.product_id) or (new_quantity != order.quantity):
            # Повертаємо залишки старого продукту
            order.product.quantity += order.quantity
            # Зменшуємо залишки для нового продукту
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
    if current_user.role != 'admin':
        flash('Доступ дозволено лише адміністратору!')
        return redirect(url_for('products'))
    product = Product.query.get_or_404(product_id)
    # (Не рекомендується видаляти товар, на який вже є замовлення!)
    db.session.delete(product)
    db.session.commit()
    flash('Товар видалено.')
    return redirect(url_for('products'))

@app.route('/edit_product/<int:product_id>', methods=['GET', 'POST'])
@login_required
def edit_product(product_id):
    if current_user.role != 'admin':
        flash('Доступ лише для адміністратора!')
        return redirect(url_for('products'))
    product = Product.query.get_or_404(product_id)
    if request.method == 'POST':
        product.name = request.form['name']
        product.price = float(request.form['price'])
        product.quantity = int(request.form['quantity'])

        # Фото-оновлення
        photo = request.files.get('photo')
        if photo and allowed_file(photo.filename):
            # Видаляємо старий файл, якщо був:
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

@app.route('/delete_product_photo/<int:product_id>')
@login_required
def delete_product_photo(product_id):
    if current_user.role != 'admin':
        flash('Доступ лише для адміністратора!')
        return redirect(url_for('all_products'))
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

if __name__ == '__main__':
    app.run(debug=True)
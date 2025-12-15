from app import db, User, Product, app

def init_db():
    with app.app_context():
        db.create_all()
        if User.query.filter_by(username='admin').first() is None:
            admin = User(username='admin', password='admin', role='admin')
            db.session.add(admin)

        if Product.query.filter_by(sku='SKU001').first() is None:
            prod1 = Product(name="Ліхтарик", sku="SKU001", price=200, description="LED-ліхтарик потужний")
            prod2 = Product(name="Лампа", sku="SKU002", price=100, description="Світлодіодна лампа")
            db.session.add(prod1)
            db.session.add(prod2)

        db.session.commit()
        print("Базу даних створено та наповнено тестовими даними.")

if __name__ == "__main__":
    init_db()
# init_db.py
from app import app, db
from models import User, Product, Supplier, Warehouse

def init_db():
    with app.app_context():
        db.drop_all()
        db.create_all()

        # Користувачі
        admin = User(username='admin1', email='admin1@email.com', role='admin')
        admin.password = 'admin1'

        manager = User(username='manager1', email='manager1@email.com', role='manager')
        manager.password = 'manager1'

        user = User(username='user1', email='user1@gmail.com', role='user')
        user.password = 'user1'

        db.session.add_all([admin, manager, user])

        # Постачальники
        s1 = Supplier(
            name="ТОВ 'СвітлоПостач'",
            contact_person="Іван Іванов",
            phone="+380671112233",
            email="info@svitlo.com",
            address="Київ, вул. Світла, 1"
        )
        s2 = Supplier(
            name="ФОП Петренко",
            contact_person="Петренко Петро",
            phone="+380501234567",
            email="petrenko@example.com",
            address="Львів, вул. Зелена, 12"
        )
        db.session.add_all([s1, s2])

        # Склади
        w1 = Warehouse(
            name="Головний склад",
            address="Київ, вул. Складська, 3",
            manager="Коваленко О.О.",
            capacity=1000
        )
        w2 = Warehouse(
            name="Регіональний склад",
            address="Львів, вул. Промислова, 7",
            manager="Іванчук І.П.",
            capacity=500
        )
        db.session.add_all([w1, w2])
        db.session.flush()

        # Товари
        prod1 = Product(
            name="Ліхтарик",
            sku="SKU001",
            price=200,
            quantity=100,
            description="LED-ліхтарик потужний",
            supplier_id=s1.id,
            warehouse_id=w1.id
        )
        prod2 = Product(
            name="Лампа",
            sku="SKU002",
            price=100,
            quantity=150,
            description="Світлодіодна лампа",
            supplier_id=s2.id,
            warehouse_id=w2.id
        )
        db.session.add_all([prod1, prod2])

        db.session.commit()

if __name__ == "__main__":
    init_db()
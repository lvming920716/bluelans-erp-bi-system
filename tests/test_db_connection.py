"""
数据库连接测试脚本
运行方式：cd erp-bi-system && python tests/test_db_connection.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database.connection import get_db_manager
from src.database.models import (
    ProductsSalesStatistics, Products, ProductsParameters,
    Suppliers, SuppliersContacts
)


def test_connection():
    db = get_db_manager()
    ok = db.test_connection('readonly')
    print(f"{'✅' if ok else '❌'} 数据库连接: {'成功' if ok else '失败'}")
    return ok


def test_table_names():
    expected = {
        'ProductsSalesStatistics': 'ts_products_sales_statistics',
        'Products': 'ts_products',
        'ProductsParameters': 'ts_products_parameters',
        'Suppliers': 'ts_suppliers',
        'SuppliersContacts': 'ts_suppliers_contacts',
    }
    all_ok = True
    for cls_name, table_name in expected.items():
        model = globals().get(cls_name) or eval(cls_name)
        actual = model.__tablename__
        ok = actual == table_name
        if not ok:
            all_ok = False
        print(f"{'✅' if ok else '❌'} {cls_name}: {actual}")
    return all_ok


def test_query():
    db = get_db_manager()
    session = db.get_session('readonly')
    try:
        row = session.query(ProductsSalesStatistics).limit(1).first()
        if row:
            print(f"✅ 查询 ts_products_sales_statistics 成功")
            print(f"   products_id={row.products_id}, products_number={row.products_number}, paid_time={row.paid_time}")
        else:
            print("⚠️  ts_products_sales_statistics 查询结果为空（表可能为空）")
    except Exception as e:
        print(f"❌ 查询失败: {e}")
    finally:
        session.close()


if __name__ == '__main__':
    print("=== 数据库连接测试 ===\n")
    if test_connection():
        print()
        print("=== 表名验证 ===")
        test_table_names()
        print()
        print("=== 查询测试 ===")
        test_query()
    print("\n=== 测试完成 ===")

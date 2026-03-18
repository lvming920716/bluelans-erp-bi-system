import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv()

print("=== ERP BI Test ===\n")

print("1. Database...")
try:
    from src.database.connection import get_db_manager
    db = get_db_manager()
    ok = db.test_connection('readonly')
    print(f"   [{'OK' if ok else 'FAIL'}] Connection")
except Exception as e:
    print(f"   [FAIL] {e}")

print("\n2. ORM Models...")
try:
    from src.database.models import ProductsSalesStatistics, Suppliers
    print(f"   [OK] {ProductsSalesStatistics.__tablename__}")
    print(f"   [OK] {Suppliers.__tablename__}")
except Exception as e:
    print(f"   [FAIL] {e}")

print("\n3. Hot Products...")
try:
    from src.data_processing.aggregation import get_hot_products
    db = get_db_manager()
    session = db.get_session()
    products = get_hot_products(session, [2, 356], days=30, limit=5)
    session.close()
    print(f"   [OK] Found {len(products)} products")
except Exception as e:
    print(f"   [FAIL] {e}")
    import traceback
    traceback.print_exc()

print("\n4. Product Selection...")
try:
    from src.analytics.product_selection import ProductSelectionAnalyzer
    db = get_db_manager()
    session = db.get_session()
    analyzer = ProductSelectionAnalyzer(session)
    recs = analyzer.get_recommendations([2, 356], limit=3)
    session.close()
    print(f"   [OK] Found {len(recs)} recommendations")
except Exception as e:
    print(f"   [FAIL] {e}")
    import traceback
    traceback.print_exc()

print("\n5. Supplier Evaluation...")
try:
    from src.analytics.supplier_evaluation import SupplierEvaluator
    db = get_db_manager()
    session = db.get_session()
    evaluator = SupplierEvaluator(session)
    suppliers = evaluator.get_all_suppliers()
    session.close()
    print(f"   [OK] Found {len(suppliers)} suppliers")
except Exception as e:
    print(f"   [FAIL] {e}")
    import traceback
    traceback.print_exc()

print("\n6. Workflow...")
try:
    from src.analytics.workflow_analyzer import WorkflowAnalyzer
    db = get_db_manager()
    session = db.get_session()
    analyzer = WorkflowAnalyzer(session)
    data = analyzer.get_workflow_data()
    session.close()
    print(f"   [OK] {len(data['node_labels'])} nodes, {len(data['source'])} links")
except Exception as e:
    print(f"   [FAIL] {e}")
    import traceback
    traceback.print_exc()

print("\n=== Test Complete ===")

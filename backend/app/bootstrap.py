from app.db import Base, engine


def init_db() -> None:
    from app.modules.auth import models as _auth_models
    from app.modules.expenses import models as _expense_models
    from app.modules.imports import models as _import_models
    from app.modules.products import models as _product_models
    from app.modules.purchases import models as _purchase_models
    from app.modules.sales import models as _sale_models

    Base.metadata.create_all(bind=engine)

WITH sold AS (
    SELECT
        s.id,
        s.product_id,
        s.marketplace,
        s.qty,
        s.unit_price,
        COALESCE(SUM(f.qty * f.cost_per_unit), 0) AS cogs
    FROM sales s
    LEFT JOIN fifo_allocations f ON f.sale_id = s.id
    WHERE s.date >= :from_date
      AND s.date <= :to_date
      AND s.status IN ('sold_final', 'sold_returnable')
    GROUP BY s.id, s.product_id, s.marketplace, s.qty, s.unit_price
),
sale_expenses AS (
    SELECT
        sale_id,
        SUM(commission + logistics + advertising) AS expense_total
    FROM expenses
    GROUP BY sale_id
),
grouped AS (
    SELECT
        p.id AS product_id,
        p.name AS product_name,
        sold.marketplace AS marketplace,
        SUM(sold.qty) AS qty_sold,
        SUM(sold.qty * sold.unit_price) AS revenue,
        SUM(sold.cogs) AS cogs,
        SUM(COALESCE(sale_expenses.expense_total, 0)) AS expenses,
        SUM(sold.qty * sold.unit_price - sold.cogs - COALESCE(sale_expenses.expense_total, 0)) AS profit
    FROM sold
    JOIN products p ON p.id = sold.product_id
    LEFT JOIN sale_expenses ON sale_expenses.sale_id = sold.id
    GROUP BY p.id, p.name, sold.marketplace
)
SELECT
    product_id,
    product_name,
    marketplace,
    qty_sold,
    revenue,
    cogs,
    expenses,
    profit,
    CASE
        WHEN revenue = 0 THEN 0.0
        ELSE ROUND(100.0 * profit / revenue, 1)
    END AS margin_pct
FROM grouped
ORDER BY profit DESC, product_id, marketplace

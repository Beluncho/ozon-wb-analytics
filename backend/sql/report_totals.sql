WITH sold AS (
    SELECT
        s.id,
        s.qty,
        s.unit_price,
        COALESCE(SUM(f.qty * f.cost_per_unit), 0) AS cogs
    FROM sales s
    LEFT JOIN fifo_allocations f ON f.sale_id = s.id
    WHERE s.date >= :from_date
      AND s.date <= :to_date
      AND s.status IN ('sold_final', 'sold_returnable')
    GROUP BY s.id, s.qty, s.unit_price
),
sale_expenses AS (
    SELECT
        sale_id,
        SUM(commission + logistics + advertising) AS expense_total
    FROM expenses
    GROUP BY sale_id
),
per_sale AS (
    SELECT
        sold.qty * sold.unit_price AS revenue,
        sold.cogs AS cogs,
        COALESCE(sale_expenses.expense_total, 0) AS expenses,
        sold.qty * sold.unit_price - sold.cogs - COALESCE(sale_expenses.expense_total, 0) AS profit
    FROM sold
    LEFT JOIN sale_expenses ON sale_expenses.sale_id = sold.id
),
totals AS (
    SELECT
        COALESCE(SUM(revenue), 0) AS revenue,
        COALESCE(SUM(cogs), 0) AS cogs,
        COALESCE(SUM(expenses), 0) AS expenses,
        COALESCE(SUM(profit), 0) AS profit
    FROM per_sale
)
SELECT
    revenue,
    cogs,
    expenses,
    profit,
    CASE
        WHEN revenue = 0 THEN 0.0
        ELSE ROUND(100.0 * profit / revenue, 1)
    END AS margin_pct
FROM totals

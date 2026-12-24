WITH used AS (
    SELECT
        f.purchase_id,
        SUM(f.qty) AS used_qty
    FROM fifo_allocations f
    JOIN sales s ON s.id = f.sale_id
    WHERE s.date <= :as_of
      AND s.status IN ('sold_final', 'sold_returnable')
    GROUP BY f.purchase_id
),
remaining AS (
    SELECT
        p.id AS product_id,
        p.name AS product_name,
        pur.id AS purchase_id,
        pur.date AS purchase_date,
        pur.unit_price AS unit_price,
        pur.qty - COALESCE(used.used_qty, 0) AS remaining_qty
    FROM purchases pur
    JOIN products p ON p.id = pur.product_id
    LEFT JOIN used ON used.purchase_id = pur.id
    WHERE pur.date <= :as_of
)
SELECT
    product_id,
    product_name,
    purchase_id,
    purchase_date,
    unit_price,
    remaining_qty,
    remaining_qty * unit_price AS remaining_value
FROM remaining
WHERE remaining_qty > 0
ORDER BY product_id, purchase_date, purchase_id

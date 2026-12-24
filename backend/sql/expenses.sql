SELECT
    p.id AS product_id,
    p.name AS product_name,
    s.marketplace AS marketplace,
    SUM(e.commission) AS commission,
    SUM(e.logistics) AS logistics,
    SUM(e.advertising) AS advertising,
    SUM(e.commission + e.logistics + e.advertising) AS total
FROM sales s
JOIN products p ON p.id = s.product_id
JOIN expenses e ON e.sale_id = s.id
WHERE s.date >= :from_date
  AND s.date <= :to_date
  AND s.status IN ('sold_final', 'sold_returnable')
GROUP BY p.id, p.name, s.marketplace
ORDER BY total DESC, p.id, s.marketplace

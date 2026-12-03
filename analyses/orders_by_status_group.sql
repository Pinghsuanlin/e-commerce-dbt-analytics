select
    orders.purchase_month,
    lookup.status_group,
    count(*) as n_orders,
    sum(orders.gross_order_value) as gross_order_value
from {{ ref('fct_orders') }} as orders
left join {{ ref('order_status_lookup') }} as lookup
    on orders.order_status = lookup.order_status
group by 1, 2
order by 1, 2
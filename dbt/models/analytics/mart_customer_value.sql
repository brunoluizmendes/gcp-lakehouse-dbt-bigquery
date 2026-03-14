with orders as (
    select customer_id, sum(gross_amount) as gross_amount
    from {{ ref('stg_raw_orders') }}
    group by 1
),
billing as (
    select customer_id, sum(booked_amount) as booked_amount
    from {{ ref('stg_raw_billing') }}
    group by 1
),
usage as (
    select customer_id, sum(units) as total_units
    from {{ ref('stg_raw_product_usage') }}
    group by 1
)
select
    orders.customer_id as business_key,
    orders.gross_amount as metric_value,
    orders.gross_amount,
    billing.booked_amount,
    usage.total_units
from orders
left join billing using (customer_id)
left join usage using (customer_id)

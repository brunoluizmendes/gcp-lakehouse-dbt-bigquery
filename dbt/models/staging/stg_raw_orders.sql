select
        cast(order_id as varchar) as order_id,
cast(customer_id as varchar) as customer_id,
cast(event_date as date) as event_date,
cast(gross_amount as double) as gross_amount,
cast(source_system as varchar) as source_system
    from {{ ref('raw_orders') }}

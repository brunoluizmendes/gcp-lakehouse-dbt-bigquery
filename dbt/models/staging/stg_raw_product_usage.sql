select
        cast(usage_event_id as varchar) as usage_event_id,
cast(customer_id as varchar) as customer_id,
cast(event_at as timestamp) as event_at,
cast(units as bigint) as units,
cast(product_family as varchar) as product_family
    from {{ ref('raw_product_usage') }}

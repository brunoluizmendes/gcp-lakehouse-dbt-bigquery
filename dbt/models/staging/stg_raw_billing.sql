select
        cast(billing_id as varchar) as billing_id,
cast(customer_id as varchar) as customer_id,
cast(billed_at as timestamp) as billed_at,
cast(booked_amount as double) as booked_amount,
cast(billing_source as varchar) as billing_source
    from {{ ref('raw_billing') }}

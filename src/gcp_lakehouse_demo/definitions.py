from __future__ import annotations

SEED_DATA = {
    "raw_billing": [
        {
            "billed_at": "2026-02-01T10:00:00",
            "billing_id": "BIL-1001",
            "billing_source": "stripe_export",
            "booked_amount": 1900.0,
            "customer_id": "C-01"
        },
        {
            "billed_at": "2026-02-02T10:00:00",
            "billing_id": "BIL-1002",
            "billing_source": "stripe_export",
            "booked_amount": 725.0,
            "customer_id": "C-02"
        }
    ],
    "raw_orders": [
        {
            "customer_id": "C-01",
            "event_date": "2026-02-01",
            "gross_amount": 1900.0,
            "order_id": "ORD-1001",
            "source_system": "shop_api"
        },
        {
            "customer_id": "C-02",
            "event_date": "2026-02-02",
            "gross_amount": 725.0,
            "order_id": "ORD-1002",
            "source_system": "shop_api"
        },
        {
            "customer_id": "C-02",
            "event_date": "2026-02-02",
            "gross_amount": 725.0,
            "order_id": "ORD-1002",
            "source_system": "shop_api"
        }
    ],
    "raw_product_usage": [
        {
            "customer_id": "C-01",
            "event_at": "2026-02-01T04:00:00",
            "product_family": "core",
            "units": 31,
            "usage_event_id": "USE-1001"
        },
        {
            "customer_id": "C-02",
            "event_at": "2026-02-02T05:30:00",
            "product_family": "core",
            "units": 14,
            "usage_event_id": "USE-1002"
        }
    ]
}

ENTITY_RULES = {
    "raw_billing": {
        "date_field": "billed_at",
        "numeric_fields": [
            "booked_amount"
        ],
        "required_fields": [
            "billing_id",
            "customer_id",
            "billed_at",
            "booked_amount"
        ],
        "unique_field": "billing_id"
    },
    "raw_orders": {
        "date_field": "event_date",
        "numeric_fields": [
            "gross_amount"
        ],
        "required_fields": [
            "order_id",
            "customer_id",
            "event_date",
            "gross_amount"
        ],
        "unique_field": "order_id"
    },
    "raw_product_usage": {
        "date_field": "event_at",
        "numeric_fields": [
            "units"
        ],
        "required_fields": [
            "usage_event_id",
            "customer_id",
            "event_at",
            "units"
        ],
        "unique_field": "usage_event_id"
    }
}

RELATION_CHECKS = [
    {
        "key": "customer_id",
        "left_entity": "raw_orders",
        "left_metric": "gross_amount",
        "mode": "equal",
        "right_entity": "raw_billing",
        "right_metric": "booked_amount",
        "tolerance": 0.01
    }
]

PRIMARY_ENTITY = "raw_orders"
PUBLISH_TARGET = "bigquery.analytics"

<?php

return [
    // Durable queue worker pool tuning. Urgent rows use priority <= urgent_priority_max.
    'worker_capacity' => (int) env('OUTBOX_WORKER_CAPACITY', 16),
    'urgent_reserve' => (int) env('OUTBOX_URGENT_RESERVE', 1),
    'urgent_priority_max' => 20,
    'lease_seconds' => (int) env('OUTBOX_LEASE_SECONDS', 60),
    'poll_seconds' => (float) env('OUTBOX_POLL_SECONDS', 1.0),
    'retry_after_seconds' => 90,
];

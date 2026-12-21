<?php

return [
    /*
     * P2-04 uses the PostgreSQL outbox transport in App\Modules\SmsEngine\Outbox
     * with Redis ID-only wakeups. Laravel Horizon is not installed because the
     * pinned PHP runtime lacks ext-pcntl and Horizon is absent from composer.lock;
     * no external queue call is enabled. The rollback route is to stop the worker
     * and scheduler services and leave the additive outbox tables inert.
     */
    'default' => env('QUEUE_CONNECTION', 'outbox'),
    'connections' => [
        'outbox' => [
            'driver' => 'zeenet-outbox',
            'table' => 'outbox_messages',
            'inbox_table' => 'outbox_inbox',
            'lease_table' => 'outbox_leases',
            'queue' => 'default',
            'retry_after' => (int) env('OUTBOX_LEASE_SECONDS', 60) + 30,
            'after_commit' => false,
        ],
    ],
    'failed' => [
        'driver' => 'null',
    ],
];

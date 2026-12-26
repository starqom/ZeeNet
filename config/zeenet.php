<?php

return [
    'files' => [
        'ZN_GIFT_FILE' => env('ZN_GIFT_FILE'),
        'ZN_SETUP_FILE' => env('ZN_SETUP_FILE'),
        'ZN_DEFAULTS_FILE' => env('ZN_DEFAULTS_FILE'),
    ],
    'readiness' => [
        'attempts' => (int) env('ZN_READINESS_ATTEMPTS', 2),
        'retry_delay_ms' => (int) env('ZN_READINESS_RETRY_DELAY_MS', 50),
    ],
];

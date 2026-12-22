<?php

use App\Support\SecretFile;

$redis = [
    'host' => env('REDIS_HOST', 'redis'),
    'port' => (int) env('REDIS_PORT', 6379),
    'password' => SecretFile::readPath((string) env('REDIS_PASSWORD_FILE', ''), 'REDIS_PASSWORD_FILE'),
    'timeout' => 2.0,
    'read_timeout' => 2.0,
    'max_retries' => 0,
];

return [
    'default' => 'pgsql',
    'connections' => [
        'pgsql' => [
            'driver' => 'pgsql',
            'host' => env('DB_HOST', 'postgres'),
            'port' => (int) env('DB_PORT', 5432),
            'database' => env('DB_DATABASE'),
            'username' => env('DB_USERNAME'),
            'password' => SecretFile::readPath((string) env('DB_PASSWORD_FILE', ''), 'DB_PASSWORD_FILE'),
            'charset' => 'utf8',
            'prefix' => '',
            'search_path' => 'public',
            'application_name' => 'zeenet',
            // libpq options bound every statement and lock wait on this connection.
            'server_options' => [
                'statement_timeout' => max(100, (int) env('ZN_DB_STATEMENT_TIMEOUT_MS', 2000)),
                'lock_timeout' => max(100, (int) env('ZN_DB_LOCK_TIMEOUT_MS', 1000)),
            ],
        ],
    ],
    'redis' => [
        'client' => 'phpredis',
        'options' => ['prefix' => 'zeenet:'.env('APP_ENV', 'production').':'],
        'default' => $redis + ['database' => 0],
        'cache' => $redis + ['database' => 1],
    ],
];

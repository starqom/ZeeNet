<?php

use App\Support\SecretFile;

$revision = env('SOURCE_REVISION', 'unknown');

return [
    'name' => 'ZeeNet',
    'debug' => false,
    'url' => env('APP_URL', 'http://localhost:8282'),
    'timezone' => 'UTC',
    'locale' => 'fa',
    'key' => SecretFile::applicationKey((string) env('APP_KEY_FILE', '')),
    'revision' => is_string($revision) && preg_match('/\A[0-9a-f]{7,64}(?:-modified)?\z/', $revision)
        ? $revision : 'unknown',
];

<?php

return [
    'driver' => 'redis',
    'connection' => 'default',
    'lifetime' => 30,
    'expire_on_close' => true,
    'encrypt' => true,
    'cookie' => 'zeenet_'.env('APP_ENV', 'production').'_session',
    'path' => '/api/v1',
    'secure' => ! in_array(env('APP_ENV'), ['local', 'testing'], true),
    'http_only' => true,
    'same_site' => 'strict',
    'block' => true,
];

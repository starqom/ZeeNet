<?php
declare(strict_types=1);

function zn_secret(string $path): string
{
    $value = @file_get_contents($path);
    if ($value === false) {
        throw new RuntimeException('secret file is not readable');
    }
    $value = trim($value);
    if ($value === '') {
        throw new RuntimeException('secret file is empty');
    }

    return $value;
}

function zn_check_fpm(): void
{
    $socket = @fsockopen('127.0.0.1', 9000, $errno, $errstr, 2.0);
    if ($socket === false) {
        throw new RuntimeException('php-fpm is not listening');
    }
    fclose($socket);
}

function zn_check_postgres(): void
{
    $dsn = sprintf(
        'pgsql:host=%s;port=%s;dbname=%s',
        getenv('DB_HOST') ?: 'postgres',
        getenv('DB_PORT') ?: '5432',
        getenv('DB_DATABASE') ?: 'zeenet'
    );
    $pdo = new PDO(
        $dsn,
        getenv('DB_USERNAME') ?: 'zeenet',
        zn_secret(getenv('DB_PASSWORD_FILE') ?: '/run/secrets/postgres_password'),
        [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_TIMEOUT => 3,
        ]
    );
    if ((string) $pdo->query('SELECT 1')->fetchColumn() !== '1') {
        throw new RuntimeException('postgres query failed');
    }
}

function zn_check_redis(): void
{
    $redis = new Redis();
    $host = getenv('REDIS_HOST') ?: 'redis';
    $port = (int) (getenv('REDIS_PORT') ?: 6379);
    if (!@$redis->connect($host, $port, 3.0)) {
        throw new RuntimeException('redis connect failed');
    }
    if (!@$redis->auth(zn_secret(getenv('REDIS_PASSWORD_FILE') ?: '/run/secrets/redis_password'))) {
        throw new RuntimeException('redis auth failed');
    }
    $pong = $redis->ping();
    $redis->close();
    if ($pong !== true && $pong !== '+PONG' && strtoupper((string) $pong) !== 'PONG') {
        throw new RuntimeException('redis ping failed');
    }
}

try {
    zn_check_fpm();
    zn_check_postgres();
    zn_check_redis();
    exit(0);
} catch (Throwable $e) {
    fwrite(STDERR, 'unhealthy: ' . $e->getMessage() . PHP_EOL);
    exit(1);
}

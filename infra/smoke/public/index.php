<?php
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

function smoke_secret(string $path): string
{
    $value = @file_get_contents($path);
    if ($value === false || trim($value) === '') {
        throw new RuntimeException('secret unavailable');
    }

    return trim($value);
}

$result = [
    'ok' => true,
    'env' => getenv('APP_ENV') ?: 'unknown',
    'php' => PHP_VERSION,
    'sapi' => PHP_SAPI,
    'postgres' => 'fail',
    'redis' => 'fail',
];

try {
    $dsn = sprintf(
        'pgsql:host=%s;port=%s;dbname=%s',
        getenv('DB_HOST') ?: 'postgres',
        getenv('DB_PORT') ?: '5432',
        getenv('DB_DATABASE') ?: 'zeenet'
    );
    $pdo = new PDO(
        $dsn,
        getenv('DB_USERNAME') ?: 'zeenet',
        smoke_secret(getenv('DB_PASSWORD_FILE') ?: '/run/secrets/postgres_password'),
        [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_TIMEOUT => 3,
        ]
    );
    $row = $pdo->query('SELECT current_database() AS db, 1 AS ok')->fetch(PDO::FETCH_ASSOC);
    if ($row !== false && (string) $row['ok'] === '1') {
        $result['postgres'] = 'ok';
        $result['postgres_database'] = (string) $row['db'];
    } else {
        $result['ok'] = false;
    }
} catch (Throwable $e) {
    $result['ok'] = false;
}

try {
    $redis = new Redis();
    $host = getenv('REDIS_HOST') ?: 'redis';
    $port = (int) (getenv('REDIS_PORT') ?: 6379);
    if (!@$redis->connect($host, $port, 3.0)) {
        throw new RuntimeException('redis connect failed');
    }
    if (!@$redis->auth(smoke_secret(getenv('REDIS_PASSWORD_FILE') ?: '/run/secrets/redis_password'))) {
        throw new RuntimeException('redis auth failed');
    }
    $pong = $redis->ping();
    $redis->close();
    if ($pong === true || $pong === '+PONG' || strtoupper((string) $pong) === 'PONG') {
        $result['redis'] = 'ok';
    } else {
        $result['ok'] = false;
    }
} catch (Throwable $e) {
    $result['ok'] = false;
}

http_response_code($result['ok'] ? 200 : 503);
if (isset($_SERVER['ZN_HEALTH_API']) || isset($_SERVER['ZN_STATUS_PAGE'])) {
    $result = [
        'version' => 1,
        'revision_at_start' => getenv('SOURCE_REVISION') ?: 'unknown',
        'ok' => $result['ok'],
        'postgres' => $result['postgres'],
        'redis' => $result['redis'],
    ];
}
if (isset($_SERVER['ZN_STATUS_PAGE'])) {
    header('Content-Type: text/html; charset=utf-8');
    header("Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'");
    $label = static fn(string $state): string => $state === 'ok' ? 'متصل' : 'قطع';
    ?>
<!doctype html>
<html lang="fa" dir="rtl">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>وضعیت زیرساخت زی‌نت</title>
<main>
<h1>وضعیت زیرساخت زی‌نت</h1>
<p>پایگاه داده PostgreSQL — <?= $label($result['postgres']) ?></p>
<p>حافظهٔ Redis — <?= $label($result['redis']) ?></p>
<p>نسخه هنگام راه‌اندازی <bdi dir="ltr"><?= htmlspecialchars($result['revision_at_start'], ENT_QUOTES, 'UTF-8') ?></bdi></p>
<a href="<?= isset($_SERVER['ZN_PANEL']) ? '/api/v1/ready' : '/api/v1/health' ?>">خروجی JSON</a>
</main>
</html>
    <?php
    exit;
}
echo json_encode($result, JSON_UNESCAPED_SLASHES), PHP_EOL;

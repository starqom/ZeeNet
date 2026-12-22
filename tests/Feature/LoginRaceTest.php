<?php

namespace Tests\Feature;

use App\Modules\Accounts\LoginChallenges;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Symfony\Component\Process\Process;
use Tests\TestCase;

final class LoginRaceTest extends TestCase
{
    public function test_postgres_serializes_competing_consumers_to_exactly_one_success(): void
    {
        $this->assertSame('testing', config('app.env'));
        $this->assertSame('pgsql', DB::connection()->getDriverName());
        $accounts = [];
        $actors = [];
        $clients = [];
        try {
            for ($round = 0; $round < 3; $round++) {
                $account = (string) Str::uuid();
                $actor = (string) Str::uuid();
                $accounts[] = $account;
                $actors[] = $actor;
                DB::table('accounts')->insert(['id' => $account]);
                DB::table('panel_principals')->insert([
                    'id' => $actor, 'account_id' => $account, 'role' => 'customer',
                ]);
                $input = null;
                app(LoginChallenges::class)->issue($actor, function ($principal, $id, $code) use (&$input) {
                    $input = json_encode([$id, $code], JSON_THROW_ON_ERROR);
                }, 1);
                $this->assertNotNull($input, 'challenge issuance returned null in round '.$round);

                $worker = <<<'PHP'
                    require 'vendor/autoload.php';
                    $app = require 'bootstrap/app.php';
                    $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
                    $connection = Illuminate\Support\Facades\DB::connection();
                    if ($connection->getDriverName() !== 'pgsql') {
                        fwrite(STDERR, "unexpected driver\n");
                        exit(2);
                    }
                    $input = json_decode(stream_get_contents(STDIN), true, 512, JSON_THROW_ON_ERROR);
                    $backendPid = (int) $connection->selectOne('select pg_backend_pid() as pid')->pid;
                    fwrite(STDOUT, 'PID:'.$backendPid."\n");
                    fflush(STDOUT);
                    $consumed = app(App\Modules\Accounts\LoginChallenges::class)->consume($input[0], $input[1]);
                    fwrite(STDOUT, 'RESULT:'.($consumed === null ? 'no' : 'yes')."\n");
                    fflush(STDOUT);
                    PHP;

                DB::beginTransaction();
                DB::table('panel_principals')->where('id', $actor)->lockForUpdate()->first();
                $roundClients = [];
                for ($i = 0; $i < 3; $i++) {
                    $client = new Process([PHP_BINARY, '-r', $worker], base_path(), null, $input, 60);
                    $roundClients[] = $client;
                    $clients[] = $client;
                    $client->start();
                }
                $pids = [];
                foreach ($roundClients as $client) {
                    $client->waitUntil(fn () => str_contains($client->getOutput(), 'PID:'), 20);
                    $this->assertMatchesRegularExpression('/^PID:(\d+)$/m', $client->getOutput(), $client->getErrorOutput());
                    preg_match('/^PID:(\d+)$/m', $client->getOutput(), $match);
                    $pids[] = (int) $match[1];
                }
                $this->waitForPostgresLockWaiters($pids);
                DB::commit();

                $results = [];
                foreach ($roundClients as $client) {
                    $this->assertSame(0, $client->wait(), $client->getErrorOutput());
                    preg_match_all('/^RESULT:(yes|no)$/m', $client->getOutput(), $matches);
                    $this->assertCount(1, $matches[1], 'missing worker result: '.$client->getOutput());
                    $results[] = $matches[1][0];
                }
                $this->assertSame(1, count(array_filter($results, fn ($result) => $result === 'yes')),
                    'round '.$round.' had results '.implode(',', $results));
                $this->assertSame(2, count(array_filter($results, fn ($result) => $result === 'no')),
                    'round '.$round.' had results '.implode(',', $results));
                $row = DB::table('login_challenges')->where('principal_id', $actor)->first();
                $this->assertNotNull($row?->consumed_at);
                $this->assertSame(0, (int) $row->failures);
            }
        } finally {
            if (DB::transactionLevel()) {
                DB::rollBack();
            }
            foreach ($clients as $client) {
                if ($client->isRunning()) {
                    $client->stop(1);
                }
            }
            if ($actors !== []) {
                DB::table('login_challenges')->whereIn('principal_id', $actors)->delete();
                DB::table('panel_principals')->whereIn('id', $actors)->delete();
            }
            if ($accounts !== []) {
                DB::table('accounts')->whereIn('id', $accounts)->delete();
            }
        }
    }

    private function waitForPostgresLockWaiters(array $pids): void
    {
        $deadline = microtime(true) + 15;
        do {
            DB::statement('select pg_stat_clear_snapshot()');
            $waiting = DB::table('pg_stat_activity')
                ->whereIn('pid', $pids)
                ->where('wait_event_type', 'Lock')
                ->where('state', 'active')
                ->count();
            if ($waiting === count($pids)) {
                return;
            }
            usleep(25_000);
        } while (microtime(true) < $deadline);
        DB::statement('select pg_stat_clear_snapshot()');
        $rows = DB::table('pg_stat_activity')
            ->whereIn('pid', $pids)->get(['pid', 'state', 'wait_event_type', 'wait_event', 'query']);
        $this->fail('workers did not block on PostgreSQL row lock: '.json_encode($rows));
    }
}

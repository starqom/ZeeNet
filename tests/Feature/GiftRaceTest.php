<?php

namespace Tests\Feature;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Str;
use Symfony\Component\Process\Process;
use Tests\TestCase;

final class GiftRaceTest extends TestCase
{
    private array $accounts = [];
    private array $clients = [];
    private ?string $giftFile = null;

    protected function tearDown(): void
    {
        if (DB::transactionLevel()) {
            DB::rollBack();
        }
        foreach ($this->clients as $client) {
            if ($client->isRunning()) {
                $client->stop(1);
            }
        }
        if ($this->accounts !== []) {
            DB::table('wallet_ledger')->whereIn('account_id', $this->accounts)->delete();
            DB::table('gift_entitlements')->whereIn('account_id', $this->accounts)->delete();
            DB::table('identity_profiles')->whereIn('account_id', $this->accounts)->delete();
            DB::table('accounts')->whereIn('id', $this->accounts)->delete();
        }
        if ($this->giftFile !== null && is_file($this->giftFile)) {
            unlink($this->giftFile);
        }
        parent::tearDown();
    }

    private function approvedAccount(): string
    {
        $account = (string) Str::uuid();
        $this->accounts[] = $account;
        DB::table('accounts')->insert(['id' => $account]);
        $nationalId = (string) random_int(1000000000, 9999999999);
        DB::table('identity_profiles')->insert([
            'account_id' => $account,
            'status' => 'approved',
            'national_id_encrypted' => Crypt::encryptString($nationalId),
            'national_id_hmac' => hash_hmac('sha256', 'national-id:'.$nationalId, (string) config('app.key')),
            'created_at' => now(),
            'updated_at' => now(),
        ]);

        return $account;
    }

    public function test_postgres_serializes_concurrent_gift_issuance_to_exactly_one_credit(): void
    {
        $this->assertSame('testing', config('app.env'));
        $this->assertSame('pgsql', DB::connection()->getDriverName());
        $this->giftFile = tempnam(sys_get_temp_dir(), 'zngiftrace');
        $this->assertNotFalse($this->giftFile);
        file_put_contents($this->giftFile, json_encode(['free_plan' => 17000, 'panel_purchase' => 23000], JSON_THROW_ON_ERROR));
        config(['zeenet.files.ZN_GIFT_FILE' => $this->giftFile]);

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
            config(['zeenet.files.ZN_GIFT_FILE' => $input['gift_file']]);
            $backendPid = (int) $connection->selectOne('select pg_backend_pid() as pid')->pid;
            fwrite(STDOUT, 'PID:'.$backendPid."\n");
            fflush(STDOUT);
            $gifts = app(App\Modules\Finance\Contracts\GiftEntitlements::class);
            if ($input['mode'] === 'free_plan') {
                $result = $gifts->issueFreePlanGift($input['account']);
            } else {
                $result = $gifts->confirmPanelPurchaseGift($input['account'], $input['panel'], $input['ref']);
            }
            fwrite(STDOUT, 'RESULT:'.json_encode(['status' => $result['status'], 'credit_issued' => $result['credit_issued']], JSON_THROW_ON_ERROR)."\n");
            fflush(STDOUT);
            PHP;

        $scenarios = [
            ['mode' => 'free_plan', 'count' => 3, 'expect_issued' => 1, 'statuses' => ['issued', 'already_issued']],
            ['mode' => 'panel_same_panel', 'count' => 3, 'expect_issued' => 1, 'statuses' => ['issued', 'already_issued']],
            ['mode' => 'panel_same_ref', 'count' => 2, 'expect_issued' => 1, 'statuses' => ['issued', 'conflict']],
        ];

        foreach ($scenarios as $scenarioIndex => $scenario) {
            $account = $this->approvedAccount();
            $inputs = [];
            for ($i = 0; $i < $scenario['count']; $i++) {
                if ($scenario['mode'] === 'free_plan') {
                    $inputs[] = ['mode' => 'free_plan', 'account' => $account, 'gift_file' => $this->giftFile];
                } elseif ($scenario['mode'] === 'panel_same_panel') {
                    $inputs[] = ['mode' => 'panel', 'account' => $account, 'panel' => 'panel-1', 'ref' => 'ref-'.$i, 'gift_file' => $this->giftFile];
                } else {
                    $inputs[] = ['mode' => 'panel', 'account' => $account, 'panel' => 'panel-'.$i, 'ref' => 'shared-ref', 'gift_file' => $this->giftFile];
                }
            }

            DB::beginTransaction();
            DB::table('accounts')->where('id', $account)->lockForUpdate()->first();
            $roundClients = [];
            foreach ($inputs as $input) {
                $client = new Process([PHP_BINARY, '-r', $worker], base_path(), null, json_encode($input, JSON_THROW_ON_ERROR), 60);
                $roundClients[] = $client;
                $this->clients[] = $client;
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
                preg_match_all('/^RESULT:(.+)$/m', $client->getOutput(), $matches);
                $this->assertCount(1, $matches[1], 'missing worker result: '.$client->getOutput());
                $results[] = json_decode($matches[1][0], true, 512, JSON_THROW_ON_ERROR);
            }
            $issued = array_values(array_filter($results, fn (array $result) => $result['status'] === 'issued'));
            $this->assertCount(
                $scenario['expect_issued'],
                $issued,
                'scenario '.$scenarioIndex.' results '.json_encode($results)
            );
            $this->assertTrue($issued[0]['credit_issued'], 'scenario '.$scenarioIndex);
            foreach ($results as $result) {
                $this->assertContains($result['status'], $scenario['statuses'], 'scenario '.$scenarioIndex);
                if ($result['status'] !== 'issued') {
                    $this->assertFalse($result['credit_issued'], 'scenario '.$scenarioIndex);
                }
            }
            $expectedEntitlements = 1;
            $this->assertSame($expectedEntitlements, DB::table('gift_entitlements')->where('account_id', $account)->count());
            $this->assertSame($expectedEntitlements, DB::table('wallet_ledger')->where('account_id', $account)->count());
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

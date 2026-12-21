<?php

namespace Tests\Feature;

use App\Modules\Accounts\LoginChallenges;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Symfony\Component\Process\Process;
use Tests\TestCase;

final class LoginRaceTest extends TestCase
{
    public function test_two_database_clients_can_consume_only_once(): void
    {
        $this->assertSame('testing', config('app.env'));
        $account = (string) Str::uuid();
        $actor = (string) Str::uuid();
        $clients = [];
        try {
            DB::table('accounts')->insert(['id' => $account]);
            DB::table('panel_principals')->insert(['id' => $actor, 'account_id' => $account, 'role' => 'customer']);
            $input = null;
            app(LoginChallenges::class)->issue($actor, function ($principal, $id, $code) use (&$input) {
                $input = json_encode([$id, $code], JSON_THROW_ON_ERROR);
            }, 1);
            $this->assertNotNull($input);
            $worker = <<<'PHP'
                require 'vendor/autoload.php';
                $app = require 'bootstrap/app.php';
                $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
                [$id, $code] = json_decode(stream_get_contents(STDIN), true);
                echo "ready\n";
                echo app(App\Modules\Accounts\LoginChallenges::class)->consume($id, $code) ? 'yes' : 'no';
                PHP;
            DB::beginTransaction();
            DB::table('panel_principals')->where('id', $actor)->lockForUpdate()->first();
            for ($i = 0; $i < 2; $i++) {
                $client = new Process([PHP_BINARY, '-r', $worker], base_path(), null, $input, 60);
                $clients[] = $client;
                $client->start();
            }
            foreach ($clients as $client) {
                $this->assertTrue($client->waitUntil(fn ($type, $buffer) => str_contains($buffer, 'ready')));
            }
            DB::commit();
            $results = [];
            foreach ($clients as $client) {
                $this->assertSame(0, $client->wait(), $client->getErrorOutput());
                $results[] = trim(substr($client->getOutput(), 6));
            }
            $this->assertEqualsCanonicalizing(['yes', 'no'], $results);
        } finally {
            if (DB::transactionLevel()) {
                DB::rollBack();
            }
            foreach ($clients as $client) {
                $client->stop();
            }
            DB::table('login_challenges')->where('principal_id', $actor)->delete();
            DB::table('panel_principals')->where('id', $actor)->delete();
            DB::table('accounts')->where('id', $account)->delete();
        }
    }
}

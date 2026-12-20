<?php

namespace Tests\Feature;

use App\Modules\Accounts\Contracts\AccountDirectory;
use Database\Seeders\DatabaseSeeder;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use LogicException;
use Tests\TestCase;

final class AccountStorageTest extends TestCase
{
    use DatabaseTransactions;

    public function test_repeated_seed_preserves_one_account_and_its_state(): void
    {
        $this->seed();
        $directory = app(AccountDirectory::class);
        $this->assertTrue($directory->isActive('00000000-0000-4000-8000-000000000001'));
        $this->assertFalse($directory->isActive('00000000-0000-4000-8000-000000000002'));
        $account = DB::table('accounts')->where('id', '00000000-0000-4000-8000-000000000001');
        $account->update(['disabled_at' => now()]);
        $this->seed();
        $this->assertSame(1, $account->count());
        $this->assertNotNull($account->value('disabled_at'));
        $this->assertFalse($directory->isActive('00000000-0000-4000-8000-000000000001'));
    }

    public function test_seeding_is_blocked_outside_testing(): void
    {
        $this->app->detectEnvironment(fn () => 'production');
        $this->expectException(LogicException::class);
        (new DatabaseSeeder)->run();
    }

    public function test_console_environment_override_alone_cannot_enable_seeding(): void
    {
        config(['app.env' => 'local']);
        $this->expectException(LogicException::class);
        (new DatabaseSeeder)->run();
    }
}

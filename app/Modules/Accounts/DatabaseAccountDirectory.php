<?php

namespace App\Modules\Accounts;

use App\Modules\Accounts\Contracts\AccountDirectory;
use Illuminate\Support\Facades\DB;

final class DatabaseAccountDirectory implements AccountDirectory
{
    public function isActive(string $accountId): bool
    {
        return DB::table('accounts')->where('id', $accountId)->whereNull('disabled_at')->exists();
    }
}

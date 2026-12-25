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

    public function lockStatus(string $accountId): ?string
    {
        $row = DB::table('accounts')->where('id', $accountId)->lockForUpdate()->first(['id', 'disabled_at']);
        if (! $row) {
            return null;
        }

        return $row->disabled_at === null ? 'active' : 'disabled';
    }
}

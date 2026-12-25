<?php

namespace App\Modules\Accounts;

use App\Modules\Accounts\Contracts\IdentityDirectory;
use Illuminate\Support\Facades\DB;

final class DatabaseIdentityDirectory implements IdentityDirectory
{
    public function isApproved(string $accountId): bool
    {
        return $this->status($accountId) === 'approved';
    }

    public function status(string $accountId): ?string
    {
        $status = DB::table('identity_profiles')->where('account_id', $accountId)->value('status');

        return is_string($status) ? $status : null;
    }
}

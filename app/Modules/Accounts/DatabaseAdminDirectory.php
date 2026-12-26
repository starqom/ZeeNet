<?php

namespace App\Modules\Accounts;

use App\Modules\Accounts\Contracts\AdminDirectory;
use Illuminate\Support\Facades\DB;

final class DatabaseAdminDirectory implements AdminDirectory
{
    public function adminId(): ?string
    {
        $id = DB::table('panel_principals')
            ->where('role', 'admin')
            ->orderBy('id')
            ->value('id');

        return is_string($id) && $id !== '' ? $id : null;
    }
}

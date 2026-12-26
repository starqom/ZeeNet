<?php

use App\Modules\Accounts\Contracts\AdminDirectory;
use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement('ALTER TABLE otp_settings ALTER COLUMN configuration DROP NOT NULL');
        if (DB::table('otp_settings')->where('id', 1)->exists()) {
            return;
        }
        $admin = app(AdminDirectory::class)->adminId();
        if (is_string($admin) && $admin !== '') {
            DB::table('otp_settings')->insert([
                'id' => 1,
                'owner_id' => $admin,
                'configuration' => null,
                'updated_at' => now(),
            ]);
        }
    }

    public function down(): void
    {
        DB::table('otp_settings')->whereNull('configuration')->delete();
        DB::statement('ALTER TABLE otp_settings ALTER COLUMN configuration SET NOT NULL');
    }
};

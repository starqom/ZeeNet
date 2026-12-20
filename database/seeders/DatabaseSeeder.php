<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;
use LogicException;

final class DatabaseSeeder extends Seeder
{
    public function run(): void
    {
        // Artisan's --env flag alone must not enable seeds against a local stack.
        if (! app()->environment('testing') || config('app.env') !== 'testing') {
            throw new LogicException('Synthetic seeds require the isolated testing environment.');
        }

        DB::table('accounts')->insertOrIgnore([
            'id' => '00000000-0000-4000-8000-000000000001',
            'created_at' => now(),
            'updated_at' => now(),
        ]);
    }
}

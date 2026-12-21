<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;

return new class extends Migration
{
    public function up(): void
    {
        // Laravel's timestampTz defaults to precision 0 on PostgreSQL. Outbox
        // ordering, availability and lease expiry need microsecond precision so
        // round-up cannot delay or extend a fence boundary.
        foreach ([
            'outbox_messages' => ['available_at', 'lease_expires_at', 'created_at', 'updated_at', 'finished_at'],
            'outbox_inbox' => ['processed_at'],
            'outbox_leases' => ['expires_at', 'updated_at'],
        ] as $table => $columns) {
            foreach ($columns as $column) {
                DB::statement('ALTER TABLE '.$table.' ALTER COLUMN '.$column.' TYPE timestamp(6) with time zone');
            }
        }
    }

    public function down(): void
    {
        foreach ([
            'outbox_messages' => ['available_at', 'lease_expires_at', 'created_at', 'updated_at', 'finished_at'],
            'outbox_inbox' => ['processed_at'],
            'outbox_leases' => ['expires_at', 'updated_at'],
        ] as $table => $columns) {
            foreach ($columns as $column) {
                DB::statement('ALTER TABLE '.$table.' ALTER COLUMN '.$column.' TYPE timestamp(0) with time zone');
            }
        }
    }
};

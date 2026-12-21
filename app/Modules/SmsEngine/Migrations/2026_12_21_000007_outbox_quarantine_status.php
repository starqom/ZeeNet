<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement('ALTER TABLE outbox_messages DROP CONSTRAINT IF EXISTS outbox_messages_status_check');
        DB::statement("ALTER TABLE outbox_messages ADD CONSTRAINT outbox_messages_status_check CHECK (status IN ('pending', 'leased', 'done', 'failed', 'reconciling', 'quarantined'))");
    }

    public function down(): void
    {
        DB::statement("UPDATE outbox_messages SET status = 'failed', last_error = COALESCE(last_error, 'QUARANTINED') WHERE status = 'quarantined'");
        DB::statement('ALTER TABLE outbox_messages DROP CONSTRAINT IF EXISTS outbox_messages_status_check');
        DB::statement("ALTER TABLE outbox_messages ADD CONSTRAINT outbox_messages_status_check CHECK (status IN ('pending', 'leased', 'done', 'failed', 'reconciling'))");
    }
};

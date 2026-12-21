<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        // Keep the durable correlation/occurrence/attempt/idempotency fields
        // beside the JSON payload so the worker can verify a claimed event
        // against the authoritative row rather than trusting the payload alone.
        // Nullable for additive compatibility with any pre-existing synthetic
        // rows; the worker quarantines rows whose fields do not match.
        Schema::table('outbox_messages', function (Blueprint $table): void {
            $table->uuid('correlation_id')->nullable();
            $table->uuid('occurrence_id')->nullable();
            $table->uuid('attempt_id')->nullable();
            $table->uuid('idempotency_key')->nullable();
        });

        DB::table('outbox_messages')->whereNull('correlation_id')->orderBy('created_at')->chunkById(200, function ($rows): void {
            foreach ($rows as $row) {
                try {
                    $event = json_decode((string) $row->payload, true, 32, JSON_THROW_ON_ERROR);
                    DB::table('outbox_messages')->where('id', $row->id)->update([
                        'correlation_id' => is_string($event['correlation_id'] ?? null) ? $event['correlation_id'] : null,
                        'occurrence_id' => is_string($event['payload']['occurrence_id'] ?? null) ? $event['payload']['occurrence_id'] : null,
                        'attempt_id' => is_string($event['payload']['attempt_id'] ?? null) ? $event['payload']['attempt_id'] : null,
                        'idempotency_key' => is_string($event['payload']['idempotency_key'] ?? null) ? $event['payload']['idempotency_key'] : null,
                    ]);
                } catch (\JsonException) {
                    // Leave malformed rows null; the worker quarantines them.
                }
            }
        }, 'id');
    }

    public function down(): void
    {
        Schema::table('outbox_messages', function (Blueprint $table): void {
            $table->dropColumn(['correlation_id', 'occurrence_id', 'attempt_id', 'idempotency_key']);
        });
    }
};

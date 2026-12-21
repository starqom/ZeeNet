<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('outbox_messages', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            // The account UUID is the tenant key; no cross-module table reference is declared.
            $table->uuid('account_id');
            $table->string('topic', 64);
            $table->uuid('unique_key');
            $table->jsonb('payload');
            $table->smallInteger('priority')->default(100);
            $table->string('status', 16)->default('pending');
            $table->integer('attempts')->default(0);
            $table->integer('max_attempts')->default(5);
            $table->timestampTz('available_at')->useCurrent();
            $table->string('worker_id', 64)->nullable();
            $table->timestampTz('lease_expires_at')->nullable();
            $table->bigInteger('fence')->default(0);
            $table->string('last_error', 64)->nullable();
            $table->timestampTz('created_at')->useCurrent();
            $table->timestampTz('updated_at')->useCurrent();
            $table->timestampTz('finished_at')->nullable();
            $table->unique(['account_id', 'unique_key'], 'outbox_messages_account_unique');
            $table->index(['status', 'priority', 'available_at'], 'outbox_messages_claim_idx');
            $table->index(['status', 'lease_expires_at'], 'outbox_messages_lease_idx');
        });
        DB::statement("ALTER TABLE outbox_messages ADD CONSTRAINT outbox_messages_status_check CHECK (status IN ('pending', 'leased', 'done', 'failed', 'reconciling'))");
        DB::statement('ALTER TABLE outbox_messages ADD CONSTRAINT outbox_messages_attempts_check CHECK (attempts >= 0 AND attempts <= max_attempts)');
        DB::statement('ALTER TABLE outbox_messages ADD CONSTRAINT outbox_messages_max_attempts_check CHECK (max_attempts BETWEEN 1 AND 20)');
        DB::statement('ALTER TABLE outbox_messages ADD CONSTRAINT outbox_messages_fence_check CHECK (fence >= 0)');
        DB::statement("ALTER TABLE outbox_messages ADD CONSTRAINT outbox_messages_priority_check CHECK (priority BETWEEN 0 AND 1000)");

        Schema::create('outbox_inbox', function (Blueprint $table): void {
            $table->uuid('account_id');
            $table->uuid('event_id');
            $table->uuid('effect_key');
            $table->uuid('correlation_id');
            $table->string('type', 64);
            $table->integer('fence');
            $table->jsonb('payload');
            $table->timestampTz('processed_at')->useCurrent();
            $table->primary(['account_id', 'event_id']);
            $table->unique(['account_id', 'effect_key'], 'outbox_inbox_effect_unique');
        });
        DB::statement('ALTER TABLE outbox_inbox ADD CONSTRAINT outbox_inbox_fence_check CHECK (fence >= 1)');

        Schema::create('outbox_leases', function (Blueprint $table): void {
            $table->string('name', 64)->primary();
            $table->string('owner_id', 64);
            $table->bigInteger('fence')->default(1);
            $table->timestampTz('expires_at');
            $table->timestampTz('updated_at')->useCurrent();
        });
        DB::statement('ALTER TABLE outbox_leases ADD CONSTRAINT outbox_leases_fence_check CHECK (fence >= 1)');
    }

    public function down(): void
    {
        Schema::dropIfExists('outbox_leases');
        Schema::dropIfExists('outbox_inbox');
        Schema::dropIfExists('outbox_messages');
    }
};

<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('gift_entitlements', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('account_id')->constrained();
            $table->string('kind', 24);
            $table->string('panel_key', 64)->default('');
            $table->string('purchase_ref', 128)->nullable()->unique();
            $table->string('status', 24);
            $table->timestampTz('issued_at');
            $table->timestampTz('expires_at')->nullable();
            $table->unique(['account_id', 'kind', 'panel_key']);
        });
        DB::statement("ALTER TABLE gift_entitlements ADD CONSTRAINT gift_kind CHECK (kind IN ('free_plan', 'panel_purchase'))");
        DB::statement("ALTER TABLE gift_entitlements ADD CONSTRAINT gift_status CHECK (status IN ('issued', 'configuration_missing'))");

        Schema::create('wallet_ledger', function (Blueprint $table): void {
            $table->bigIncrements('id');
            $table->foreignUuid('account_id')->constrained();
            $table->string('entry_type', 24);
            $table->string('source_kind', 24)->nullable();
            $table->string('source_ref', 128);
            $table->bigInteger('amount_rials');
            $table->timestampTz('expires_at')->nullable();
            $table->timestampTz('created_at');
            $table->unique(['account_id', 'entry_type', 'source_ref']);
            $table->index(['account_id', 'expires_at']);
        });
        DB::statement("ALTER TABLE wallet_ledger ADD CONSTRAINT ledger_entry_type CHECK (entry_type IN ('gift_credit', 'deposit'))");
        DB::statement('ALTER TABLE wallet_ledger ADD CONSTRAINT ledger_positive CHECK (amount_rials > 0)');
    }

    public function down(): void
    {
        Schema::dropIfExists('wallet_ledger');
        Schema::dropIfExists('gift_entitlements');
    }
};

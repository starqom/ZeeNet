<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('recipient_snapshots', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('account_id')->constrained();
            $table->integer('unique_count');
            $table->integer('duplicate_count');
            $table->integer('submitted_count');
            $table->timestampTz('created_at');
            $table->index('account_id');
        });

        Schema::create('recipient_snapshot_items', function (Blueprint $table): void {
            $table->bigIncrements('id');
            $table->foreignUuid('snapshot_id')->constrained('recipient_snapshots');
            $table->string('mobile_key', 64);
            $table->text('mobile_encrypted');
            $table->string('first_name', 100)->nullable();
            $table->string('last_name', 100)->nullable();
            $table->string('source', 16);
            $table->timestampTz('created_at');
            $table->unique(['snapshot_id', 'mobile_key']);
            $table->index('snapshot_id');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('recipient_snapshot_items');
        Schema::dropIfExists('recipient_snapshots');
    }
};

<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('otp_settings', function (Blueprint $table): void {
            $table->smallInteger('id')->primary();
            $table->uuid('owner_id');
            $table->text('configuration');
            $table->timestampTz('updated_at');
        });
        Schema::create('otp_dispatches', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->uuid('actor_id');
            $table->string('state', 16);
            $table->timestampTz('started_at');
            $table->timestampTz('finished_at')->nullable();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('otp_dispatches');
        Schema::dropIfExists('otp_settings');
    }
};

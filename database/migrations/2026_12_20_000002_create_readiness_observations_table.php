<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('readiness_observations', function (Blueprint $table): void {
            $table->bigInteger('minute')->primary();
            $table->timestampTz('observed_at', 6);
            $table->boolean('postgres');
            $table->boolean('redis');
            $table->integer('latency_ms');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('readiness_observations');
    }
};

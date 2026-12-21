<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::table('panel_principals', function (Blueprint $table): void {
            $table->string('mobile_key', 64)->nullable()->unique();
            $table->text('mobile_encrypted')->nullable();
            $table->timestampTz('mobile_verified_at')->nullable();
        });
    }

    public function down(): void
    {
        Schema::table('panel_principals', function (Blueprint $table): void {
            $table->dropColumn(['mobile_key', 'mobile_encrypted', 'mobile_verified_at']);
        });
    }
};

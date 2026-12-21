<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('panel_principals', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('account_id')->nullable()->unique()->constrained('accounts');
            $table->string('role', 16);
            $table->string('password_hash')->nullable();
            $table->bigInteger('session_version')->default(1);
            $table->timestampTz('disabled_at')->nullable();
        });
        DB::statement("ALTER TABLE panel_principals ADD CONSTRAINT role_scope CHECK (
            (role = 'customer' AND account_id IS NOT NULL) OR
            (role = 'admin' AND account_id IS NULL AND password_hash IS NOT NULL))");

        Schema::create('panel_grants', function (Blueprint $table): void {
            $table->foreignUuid('principal_id')->constrained('panel_principals');
            $table->foreignUuid('account_id')->constrained('accounts');
            $table->string('ability', 80);
            $table->primary(['principal_id', 'account_id', 'ability']);
        });

        Schema::create('login_challenges', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('principal_id')->unique()->constrained('panel_principals');
            $table->string('code_hash');
            $table->smallInteger('failures')->default(0);
            $table->timestampTz('expires_at');
        });
        DB::statement('ALTER TABLE login_challenges ADD CHECK (failures BETWEEN 0 AND 3)');
    }

    public function down(): void
    {
        Schema::dropIfExists('login_challenges');
        Schema::dropIfExists('panel_grants');
        Schema::dropIfExists('panel_principals');
    }
};

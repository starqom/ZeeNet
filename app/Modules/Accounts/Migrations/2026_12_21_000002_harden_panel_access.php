<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::table('panel_grants', function (Blueprint $table): void {
            $table->timestampTz('granted_at')->useCurrent();
            $table->foreignUuid('granted_by')->nullable()->constrained('panel_principals');
            $table->timestampTz('revoked_at')->nullable();
            $table->foreignUuid('revoked_by')->nullable()->constrained('panel_principals');
        });
        Schema::table('login_challenges', function (Blueprint $table): void {
            $table->timestampTz('issued_at')->useCurrent();
            $table->timestampTz('consumed_at')->nullable();
            $table->timestampTz('window_start')->useCurrent();
            $table->smallInteger('issues')->default(1);
            $table->string('purpose', 24)->default('login');
            $table->bigInteger('session_version')->default(0);
        });
        DB::statement('ALTER TABLE login_challenges ADD CONSTRAINT issue_limit CHECK (issues BETWEEN 1 AND 3)');
        Schema::create('support_sessions', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('actor_id')->constrained('panel_principals');
            $table->foreignUuid('account_id')->constrained('accounts');
            $table->string('reason', 160);
            $table->timestampTz('started_at');
            $table->timestampTz('expires_at');
            $table->timestampTz('ended_at')->nullable();
        });
        Schema::create('panel_audit', function (Blueprint $table): void {
            $table->id();
            $table->foreignUuid('actor_id')->constrained('panel_principals');
            $table->uuid('target_id')->nullable();
            $table->string('action', 48);
            $table->boolean('allowed');
            $table->timestampTz('recorded_at')->useCurrent();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('panel_audit');
        Schema::dropIfExists('support_sessions');
        Schema::table('login_challenges', function (Blueprint $table): void {
            $table->dropColumn(['issued_at', 'consumed_at', 'window_start', 'issues', 'purpose', 'session_version']);
        });
        Schema::table('panel_grants', function (Blueprint $table): void {
            $table->dropColumn(['granted_at', 'granted_by', 'revoked_at', 'revoked_by']);
        });
    }
};

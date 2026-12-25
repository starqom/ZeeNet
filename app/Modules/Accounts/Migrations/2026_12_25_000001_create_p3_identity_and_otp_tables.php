<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('panel_otp_challenges', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->string('purpose', 16);
            $table->foreignUuid('principal_id')->nullable()->constrained('panel_principals');
            $table->string('mobile_key', 64);
            $table->text('mobile_encrypted');
            $table->text('payload_encrypted')->nullable();
            $table->string('code_hash');
            $table->bigInteger('session_version')->default(0);
            $table->smallInteger('issues')->default(1);
            $table->smallInteger('failures')->default(0);
            $table->timestampTz('window_start');
            $table->timestampTz('issued_at');
            $table->timestampTz('expires_at');
            $table->timestampTz('consumed_at')->nullable();
            $table->unique(['mobile_key', 'purpose']);
        });
        DB::statement('ALTER TABLE panel_otp_challenges ADD CONSTRAINT otp_purpose CHECK (purpose IN (\'login\', \'register\', \'recovery\'))');
        DB::statement('ALTER TABLE panel_otp_challenges ADD CONSTRAINT otp_issue_limit CHECK (issues BETWEEN 1 AND 3)');
        DB::statement('ALTER TABLE panel_otp_challenges ADD CONSTRAINT otp_failure_limit CHECK (failures BETWEEN 0 AND 3)');

        Schema::create('panel_otp_deliveries', function (Blueprint $table): void {
            $table->bigIncrements('id');
            $table->uuid('challenge_id');
            $table->uuid('actor_id')->nullable();
            $table->string('mobile_key', 64);
            $table->string('purpose', 16);
            $table->text('code_encrypted');
            $table->timestampTz('created_at');
            $table->index(['mobile_key', 'purpose']);
        });

        Schema::create('admin_permissions', function (Blueprint $table): void {
            $table->foreignUuid('principal_id')->constrained('panel_principals');
            $table->string('permission', 48);
            $table->timestampTz('granted_at');
            $table->foreignUuid('granted_by')->nullable()->constrained('panel_principals');
            $table->timestampTz('revoked_at')->nullable();
            $table->foreignUuid('revoked_by')->nullable()->constrained('panel_principals');
            $table->primary(['principal_id', 'permission']);
        });

        Schema::create('identity_profiles', function (Blueprint $table): void {
            $table->foreignUuid('account_id')->primary()->constrained('accounts');
            $table->string('first_name', 100)->nullable();
            $table->string('family_name', 100)->nullable();
            $table->text('national_id_encrypted')->nullable();
            $table->string('national_id_hmac', 64)->nullable()->unique();
            $table->text('birth_certificate_number_encrypted')->nullable();
            $table->text('address')->nullable();
            $table->date('birth_date')->nullable();
            $table->text('bank_card_encrypted')->nullable();
            $table->string('bank_card_last4', 4)->nullable();
            $table->string('status', 16)->default('incomplete');
            $table->timestampTz('submitted_at')->nullable();
            $table->timestampTz('reviewed_at')->nullable();
            $table->foreignUuid('reviewed_by')->nullable()->constrained('panel_principals');
            $table->string('rejection_reason', 500)->nullable();
            $table->timestampsTz();
        });
        DB::statement("ALTER TABLE identity_profiles ADD CONSTRAINT identity_status CHECK (status IN ('incomplete', 'submitted', 'approved', 'rejected'))");

        Schema::create('identity_documents', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('account_id')->constrained('accounts');
            $table->string('kind', 32);
            $table->string('original_name', 255);
            $table->string('mime', 64);
            $table->integer('size');
            $table->string('path', 255);
            $table->string('sha256', 64);
            $table->timestampTz('uploaded_at');
            $table->index('account_id');
        });
        DB::statement("ALTER TABLE identity_documents ADD CONSTRAINT identity_document_kind CHECK (kind IN ('national_id_card', 'birth_certificate'))");
    }

    public function down(): void
    {
        Schema::dropIfExists('identity_documents');
        Schema::dropIfExists('identity_profiles');
        Schema::dropIfExists('admin_permissions');
        Schema::dropIfExists('panel_otp_deliveries');
        Schema::dropIfExists('panel_otp_challenges');
    }
};

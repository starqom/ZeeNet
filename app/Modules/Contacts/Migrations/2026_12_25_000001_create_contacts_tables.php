<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('notebooks', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('account_id')->constrained();
            $table->string('name', 100);
            $table->timestampsTz();
            $table->timestampTz('deleted_at')->nullable();
            $table->index(['account_id', 'deleted_at']);
        });

        Schema::create('notebook_fields', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('account_id')->constrained();
            $table->foreignUuid('notebook_id')->constrained('notebooks');
            $table->string('name', 60);
            $table->timestampTz('created_at');
            $table->unique(['notebook_id', 'name']);
        });

        Schema::create('contacts', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->unsignedBigInteger('seq', true);
            $table->foreignUuid('account_id')->constrained();
            $table->string('mobile_key', 64);
            $table->text('mobile_encrypted');
            $table->string('first_name', 100)->nullable();
            $table->string('last_name', 100)->nullable();
            $table->timestampsTz();
            $table->timestampTz('deleted_at')->nullable();
            $table->unique(['account_id', 'mobile_key']);
            $table->index(['account_id', 'deleted_at']);
        });

        Schema::create('notebook_memberships', function (Blueprint $table): void {
            $table->foreignUuid('notebook_id')->constrained('notebooks');
            $table->foreignUuid('contact_id')->constrained('contacts');
            $table->foreignUuid('account_id')->constrained();
            $table->jsonb('custom_values');
            $table->timestampTz('created_at');
            $table->primary(['notebook_id', 'contact_id']);
            $table->index(['account_id', 'contact_id']);
        });

        Schema::create('contact_imports', function (Blueprint $table): void {
            $table->uuid('id')->primary();
            $table->foreignUuid('account_id')->constrained();
            $table->foreignUuid('notebook_id')->constrained('notebooks');
            $table->string('filename', 255);
            $table->string('mime', 128);
            $table->integer('size');
            $table->string('status', 16)->default('previewed');
            $table->json('columns');
            $table->json('mapping');
            $table->json('summary');
            $table->string('strategy', 24)->nullable();
            $table->timestampTz('created_at');
            $table->timestampTz('updated_at');
            $table->timestampTz('committed_at')->nullable();
            $table->index('account_id');
        });
        DB::statement("ALTER TABLE contact_imports ADD CONSTRAINT import_status CHECK (status IN ('previewed', 'committed'))");

        Schema::create('contact_import_rows', function (Blueprint $table): void {
            $table->bigIncrements('id');
            $table->foreignUuid('import_id')->constrained('contact_imports');
            $table->integer('row_number');
            $table->string('status', 16);
            $table->string('message', 255)->nullable();
            $table->string('mobile_key', 64)->nullable();
            $table->text('payload_encrypted')->nullable();
            $table->string('action', 24)->nullable();
            $table->index('import_id');
        });
        DB::statement("ALTER TABLE contact_import_rows ADD CONSTRAINT import_row_status CHECK (status IN ('valid', 'invalid', 'duplicate', 'conflict'))");
    }

    public function down(): void
    {
        Schema::dropIfExists('contact_import_rows');
        Schema::dropIfExists('contact_imports');
        Schema::dropIfExists('notebook_memberships');
        Schema::dropIfExists('contacts');
        Schema::dropIfExists('notebook_fields');
        Schema::dropIfExists('notebooks');
    }
};

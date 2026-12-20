<?php

namespace App\Modules\Campaigns\Contracts;

interface RevisionAccess
{
    public function isApproved(string $accountId, string $revisionId): bool;
}

<?php

namespace App\Modules\Contacts\Contracts;

interface NotebookAccess
{
    public function contains(string $accountId, string $notebookId, string $contactId): bool;
}

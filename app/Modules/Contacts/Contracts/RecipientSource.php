<?php

namespace App\Modules\Contacts\Contracts;

interface RecipientSource
{
    /**
     * Ordered recipient entries (one per notebook membership) for the given
     * owned, active notebooks. Aborts 404 when any notebook is not owned.
     *
     * @param  array<int, string>  $notebookIds
     * @return array<int, array{mobile:string, first_name:?string, last_name:?string}>
     */
    public function fromNotebooks(string $accountId, array $notebookIds): array;

    /**
     * Ordered recipient entries for owned, active contacts. Aborts 404 when
     * any contact is missing, deleted or owned by another account.
     *
     * @param  array<int, string>  $contactIds
     * @return array<int, array{mobile:string, first_name:?string, last_name:?string}>
     */
    public function fromContacts(string $accountId, array $contactIds): array;
}

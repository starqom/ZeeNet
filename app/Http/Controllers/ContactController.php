<?php

namespace App\Http\Controllers;

use App\Modules\Accounts\PanelAccess;
use App\Modules\Contacts\ContactBook;
use App\Modules\Contacts\ContactImporter;
use Illuminate\Http\Request;
use Illuminate\Support\Str;

final class ContactController
{
    public function __construct(
        private PanelAccess $access,
        private ContactBook $book,
        private ContactImporter $importer,
    ) {}

    private function customerAccount(Request $request): string
    {
        $actor = $this->access->actor($request);
        abort_unless($actor->role === 'customer' && is_string($actor->account_id), 403);

        return $actor->account_id;
    }

    /** @return array{0:string, 1:bool} */
    private function readAccount(Request $request): array
    {
        $actor = $this->access->actor($request);
        if ($actor->role === 'customer') {
            abort_unless(is_string($actor->account_id), 403);

            return [$actor->account_id, false];
        }
        $support = $this->access->requireSupportRead($request, $actor);

        return [(string) $support->account_id, true];
    }

    public function notebooks(Request $request)
    {
        [$accountId, $support] = $this->readAccount($request);

        return response()->json([
            'notebooks' => $this->book->listNotebooks($accountId, $request->query('include_deleted'), $support),
        ]);
    }

    public function createNotebook(Request $request)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->book->createNotebook($accountId, $request->input('name')), 201);
    }

    public function renameNotebook(Request $request, string $notebook)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->book->renameNotebook($accountId, $notebook, $request->input('name')));
    }

    public function deleteNotebook(Request $request, string $notebook)
    {
        $accountId = $this->customerAccount($request);
        $this->book->deleteNotebook($accountId, $notebook);

        return response()->noContent();
    }

    public function restoreNotebook(Request $request, string $notebook)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->book->restoreNotebook($accountId, $notebook));
    }

    public function addField(Request $request, string $notebook)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->book->addField($accountId, $notebook, $request->input('name')), 201);
    }

    public function deleteField(Request $request, string $notebook, string $field)
    {
        $accountId = $this->customerAccount($request);
        $this->book->deleteField($accountId, $notebook, $field);

        return response()->noContent();
    }

    public function contacts(Request $request)
    {
        [$accountId, $support] = $this->readAccount($request);

        return response()->json($this->book->listContacts($accountId, $request->query(), $support));
    }

    public function createContact(Request $request)
    {
        $accountId = $this->customerAccount($request);
        $result = $this->book->createContact($accountId, $request->all());

        return response()->json($result, $result['created'] ? 201 : 200);
    }

    public function showContact(Request $request, string $contact)
    {
        [$accountId, $support] = $this->readAccount($request);

        return response()->json($this->book->getContact($accountId, $contact, $support));
    }

    public function updateContact(Request $request, string $contact)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->book->updateContact($accountId, $contact, $request->all()));
    }

    public function deleteContact(Request $request, string $contact)
    {
        $accountId = $this->customerAccount($request);
        $this->book->deleteContact($accountId, $contact);

        return response()->noContent();
    }

    public function restoreContact(Request $request, string $contact)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->book->restoreContact($accountId, $contact));
    }

    public function removeMembership(Request $request, string $notebook, string $contact)
    {
        $accountId = $this->customerAccount($request);
        $this->book->removeMembership($accountId, $notebook, $contact);

        return response()->noContent();
    }

    public function updateMembership(Request $request, string $notebook, string $contact)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->book->updateMembership(
            $accountId,
            $notebook,
            $contact,
            $request->input('custom_values'),
        ));
    }

    public function adminRestoreContact(Request $request, string $contact)
    {
        $actor = $this->access->actor($request);
        $this->access->requireAdminPermission($request, $actor, 'contacts.restore', 'contacts.restore');
        abort_unless(Str::isUuid($contact), 404);
        $restored = $this->book->adminRestoreContact($contact);
        abort_if($restored === null, 404);

        return response()->json($restored);
    }

    public function importSample(Request $request)
    {
        $this->customerAccount($request);

        return response($this->importer->sampleCsv(), 200, [
            'Content-Type' => 'text/csv; charset=UTF-8',
            'Content-Disposition' => 'attachment; filename="contacts-sample.csv"',
        ]);
    }

    public function importPreview(Request $request)
    {
        $accountId = $this->customerAccount($request);
        $report = $this->importer->preview(
            $accountId,
            $request->input('notebook_id'),
            $request->file('file'),
            $request->input('mapping'),
        );

        return response()->json($report, 201);
    }

    public function importReport(Request $request, string $import)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->importer->report($accountId, $import));
    }

    public function importErrorsCsv(Request $request, string $import)
    {
        $accountId = $this->customerAccount($request);
        $csv = $this->importer->errorsCsv($accountId, $import);

        return response($csv['content'], 200, [
            'Content-Type' => 'text/csv; charset=UTF-8',
            'Content-Disposition' => 'attachment; filename="'.$csv['filename'].'"',
        ]);
    }

    public function importCommit(Request $request, string $import)
    {
        $accountId = $this->customerAccount($request);
        $result = $this->importer->commit(
            $accountId,
            $import,
            $request->input('strategy'),
            $request->input('confirm_replace'),
        );

        return response()->json($result);
    }
}

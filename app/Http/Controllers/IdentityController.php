<?php

namespace App\Http\Controllers;

use App\Http\Controllers\Concerns\RespondsWithIdentityDocuments;
use App\Modules\Accounts\IdentityProfiles;
use App\Modules\Accounts\PanelAccess;
use Illuminate\Http\Request;

final class IdentityController
{
    use RespondsWithIdentityDocuments;

    public function __construct(
        private PanelAccess $access,
        private IdentityProfiles $profiles,
    ) {}

    private function customerAccount(Request $request): string
    {
        $actor = $this->access->actor($request);
        abort_unless($actor->role === 'customer' && is_string($actor->account_id), 403);

        return $actor->account_id;
    }

    public function show(Request $request)
    {
        $actor = $this->access->actor($request);
        if ($actor->role === 'customer') {
            abort_unless(is_string($actor->account_id), 403);

            return response()->json($this->profiles->projection($actor->account_id));
        }
        $support = $this->access->requireSupportRead($request, $actor);

        return response()->json($this->profiles->supportProjection($support->account_id));
    }

    public function update(Request $request)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->profiles->update($accountId, $request->all()));
    }

    public function uploadDocument(Request $request)
    {
        $accountId = $this->customerAccount($request);
        $document = $this->profiles->addDocument(
            $accountId,
            $request->input('kind'),
            $request->file('file'),
        );

        return response()->json($document, 201);
    }

    public function document(Request $request, string $document)
    {
        $accountId = $this->customerAccount($request);
        $row = $this->profiles->document($document, $accountId);
        abort_if($row === null, 404);

        return $this->documentResponse($row);
    }

    public function submit(Request $request)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->profiles->submit($accountId));
    }
}

<?php

namespace App\Http\Controllers;

use App\Modules\Accounts\Contracts\IdentityDirectory;
use App\Modules\Accounts\PanelAccess;
use App\Modules\Campaigns\RecipientSnapshots;
use Illuminate\Http\Request;

final class RecipientController
{
    public function __construct(
        private PanelAccess $access,
        private IdentityDirectory $identity,
        private RecipientSnapshots $snapshots,
    ) {}

    private function customerAccount(Request $request): string
    {
        $actor = $this->access->actor($request);
        abort_unless($actor->role === 'customer' && is_string($actor->account_id), 403);

        return $actor->account_id;
    }

    public function create(Request $request)
    {
        $accountId = $this->customerAccount($request);
        abort_unless($this->identity->isApproved($accountId), 403);

        return response()->json($this->snapshots->create($accountId, $request->all()), 201);
    }

    public function index(Request $request)
    {
        $accountId = $this->customerAccount($request);

        return response()->json(['snapshots' => $this->snapshots->list($accountId)]);
    }

    public function show(Request $request, string $snapshot)
    {
        $accountId = $this->customerAccount($request);

        return response()->json($this->snapshots->detail($accountId, $snapshot));
    }
}

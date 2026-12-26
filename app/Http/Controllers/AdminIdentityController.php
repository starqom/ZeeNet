<?php

namespace App\Http\Controllers;

use App\Http\Controllers\Concerns\RespondsWithIdentityDocuments;
use App\Modules\Accounts\AdminPermissions;
use App\Modules\Accounts\IdentityProfiles;
use App\Modules\Accounts\PanelAccess;
use App\Modules\Finance\Contracts\GiftEntitlements;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Validation\Rule;

final class AdminIdentityController
{
    use RespondsWithIdentityDocuments;

    public function __construct(
        private PanelAccess $access,
        private IdentityProfiles $profiles,
        private AdminPermissions $permissions,
        private GiftEntitlements $gifts,
    ) {}

    private function requirePermission(Request $request, object $actor, string $permission, string $action, ?string $target = null): void
    {
        $this->access->requireAdminPermission($request, $actor, $permission, $action, $target);
    }

    public function reviews(Request $request)
    {
        $actor = $this->access->actor($request);
        $this->requirePermission($request, $actor, 'identity.review', 'identity.reviews.read');
        $status = $request->query('status', 'submitted');
        if (! is_string($status) || ! in_array($status, ['incomplete', 'submitted', 'approved', 'rejected'], true)) {
            abort(422);
        }
        $items = $this->profiles->reviewQueue($status);

        return response()->json(['items' => $items, 'total' => count($items)]);
    }

    public function document(Request $request, string $document)
    {
        $actor = $this->access->actor($request);
        $this->requirePermission($request, $actor, 'identity.review', 'identity.document.read');
        $row = $this->profiles->document($document);
        abort_if($row === null, 404);

        return $this->documentResponse($row);
    }

    public function decision(Request $request, string $account)
    {
        $actor = $this->access->actor($request);
        $this->requirePermission($request, $actor, 'identity.review', 'identity.review', $account);
        $data = $request->validate([
            'decision' => ['required', 'string', Rule::in(['approve', 'reject'])],
            'reason' => ['nullable', 'string', 'max:500'],
        ]);
        $payload = DB::transaction(function () use ($account, $data, $actor): array {
            $result = $this->profiles->review($account, $data['decision'], $data['reason'] ?? null, $actor->id);
            if ($result['status'] !== 'approved') {
                return ['status' => 'rejected'];
            }
            $gift = $this->gifts->issueFreePlanGift($account);

            return [
                'status' => 'approved',
                'gift' => [
                    'status' => $gift['status'],
                    'credit_issued' => $gift['credit_issued'],
                ],
            ];
        });

        return response()->json($payload);
    }

    public function permissions(Request $request, string $principal)
    {
        $actor = $this->access->actor($request);
        $this->requirePermission($request, $actor, 'admin.manage', 'admin.permissions.read', $principal);
        $listing = $this->permissions->listing($principal);
        abort_if($listing === null, 404);

        return response()->json($listing);
    }

    public function replacePermissions(Request $request, string $principal)
    {
        $actor = $this->access->actor($request);
        $this->requirePermission($request, $actor, 'admin.manage', 'admin.permissions.update', $principal);
        $data = $request->validate([
            'permissions' => ['present', 'array'],
            'permissions.*' => ['string', Rule::in(AdminPermissions::KNOWN)],
        ]);
        if (! array_is_list($data['permissions'])) {
            abort(422);
        }
        $listing = $this->permissions->replace($actor->id, $principal, $data['permissions']);
        abort_if($listing === null, 404);

        return response()->json($listing);
    }
}

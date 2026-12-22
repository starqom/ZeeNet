<?php

namespace App\Modules\Accounts;

use App\Modules\Accounts\Contracts\AccountDirectory;
use Carbon\CarbonImmutable;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;

final class PanelAccess
{
    public function __construct(private AccountDirectory $accounts) {}

    public function eligible(object $actor): bool
    {
        return ! $actor->disabled_at && ($actor->role === 'admin'
            || ($actor->role === 'customer' && $this->accounts->isActive($actor->account_id)));
    }

    public function actor(Request $request): object
    {
        $session = $request->session();
        abort_unless($session->has('actor'), 401);
        $actor = DB::table('panel_principals')->where('id', $session->get('actor'))->first();
        if (! $actor || ! $this->eligible($actor) || $session->get('version') !== $actor->session_version
            || $session->get('role') !== $actor->role || $session->get('scope') !== $actor->account_id) {
            $this->close($request);
            $session->invalidate();
            abort(401);
        }

        return $actor;
    }

    private function grants(object $actor, string $target): array
    {
        return DB::table('panel_grants')->where('principal_id', $actor->id)
            ->where('account_id', $target)->whereNull('revoked_at')->where('granted_at', '<=', now())
            ->pluck('ability')->all();
    }

    private function canSupport(object $actor, string $target): bool
    {
        return $actor->role === 'admin' && $this->accounts->isActive($target)
            && array_diff(['support.open', 'account.read'], $this->grants($actor, $target)) === [];
    }

    private function audit(string $actor, ?string $target, string $action, bool $allowed): void
    {
        DB::table('panel_audit')->insert([
            'actor_id' => $actor, 'target_id' => $target, 'action' => $action, 'allowed' => $allowed,
        ]);
    }

    public function denied(string $actor, ?string $target, string $action): void
    {
        $this->audit($actor, $target, $action, false);
    }

    private function maskId(string $id): string
    {
        return '••••-••••-••••-'.strtoupper(substr($id, -4));
    }

    /**
     * Minimal support target list. Only active accounts with both current grants
     * are returned; disabled accounts, revoked/future grants and the actor itself
     * are excluded. Active support contexts cannot enumerate other targets.
     */
    public function supportTargets(Request $request, object $actor): array
    {
        if ($actor->role !== 'admin') {
            $this->audit($actor->id, null, 'support.targets', false);
            abort(403);
        }
        if ($request->session()->has('support') && $this->support($request, $actor)) {
            $this->audit($actor->id, null, 'support.targets', false);
            abort(403);
        }
        $query = DB::table('accounts as a')
            ->join('panel_grants as g', 'g.account_id', '=', 'a.id')
            ->where('g.principal_id', $actor->id)
            ->whereIn('g.ability', ['support.open', 'account.read'])
            ->whereNull('g.revoked_at')
            ->where('g.granted_at', '<=', now())
            ->whereNull('a.disabled_at')
            ->groupBy('a.id')
            ->havingRaw('count(distinct g.ability) = 2')
            ->orderBy('a.id');
        $self = array_values(array_filter([$actor->id, $actor->account_id], 'is_string'));
        if ($self !== []) {
            $query->whereNotIn('a.id', $self);
        }
        $rows = $query->pluck('a.id')->all();
        $this->audit($actor->id, null, 'support.targets', true);

        return array_map(fn (string $id) => [
            'account_id' => $id,
            'label' => 'حساب کاربری '.strtoupper(substr($id, -4)),
            'masked_id' => $this->maskId($id),
        ], $rows);
    }

    public function support(Request $request, object $actor): ?object
    {
        $id = $request->session()->get('support');
        if (! $id || $actor->role !== 'admin') {
            return null;
        }
        $row = DB::table('support_sessions')->where('id', $id)->where('actor_id', $actor->id)->first();
        if (! $row) {
            $request->session()->forget('support');
            return null;
        }
        if ($row->ended_at !== null) {
            $request->session()->forget('support');
            return null;
        }
        if (CarbonImmutable::parse($row->expires_at)->lte(now())) {
            $this->endSessionRow($row, 'support.expire');
            $request->session()->forget('support');
            return null;
        }
        if (! $this->canSupport($actor, $row->account_id)) {
            $this->endSessionRow($row, 'support.revoke');
            $request->session()->forget('support');
            return null;
        }

        return $row;
    }

    private function endSessionRow(object $row, string $action): void
    {
        $updated = DB::table('support_sessions')->where('id', $row->id)
            ->where('actor_id', $row->actor_id)->whereNull('ended_at')
            ->update(['ended_at' => now()]);
        if ($updated) {
            $this->audit($row->actor_id, $row->account_id, $action, false);
        }
    }

    public function open(Request $request, object $actor, string $target, string $reason): string
    {
        $reason = trim($reason);
        $self = $target === $actor->id || ($actor->account_id !== null && $target === $actor->account_id);
        $allowed = $actor->role === 'admin' && ! $self && $reason !== ''
            && mb_strlen($reason) <= 160 && $this->canSupport($actor, $target);
        $this->audit($actor->id, $target, 'support.open', $allowed);
        abort_unless($allowed, 404);
        $this->support($request, $actor);
        $this->close($request);
        $id = (string) Str::uuid();
        DB::table('support_sessions')->insert([
            'id' => $id, 'actor_id' => $actor->id, 'account_id' => $target, 'reason' => $reason,
            'started_at' => now(), 'expires_at' => now()->addMinutes(10),
        ]);
        $request->session()->put('support', $id);

        return $id;
    }

    public function close(Request $request): void
    {
        if ($id = $request->session()->pull('support')) {
            $row = DB::table('support_sessions')->where('id', $id)
                ->where('actor_id', $request->session()->get('actor'))->whereNull('ended_at')->first();
            if ($row) {
                $updated = DB::table('support_sessions')->where('id', $id)
                    ->where('actor_id', $row->actor_id)->whereNull('ended_at')
                    ->update(['ended_at' => now()]);
                if ($updated) {
                    $this->audit($row->actor_id, $row->account_id, 'support.close', true);
                }
            }
        }
    }

    public function projection(Request $request, object $actor, string $target): array
    {
        $support = $this->support($request, $actor);
        $fields = ['id'];
        if ($actor->role === 'customer' || in_array('account.created_at', $this->grants($actor, $target), true)) {
            $fields[] = 'created_at';
        }
        $row = $this->accounts->isActive($target)
            ? DB::table('accounts')->where('id', $target)->whereNull('disabled_at')->first($fields)
            : null;
        $allowed = $row !== null && ($actor->role === 'customer' ? $actor->account_id === $target
            : $support && $support->account_id === $target && $support->id === $request->header('X-Support-Id'));
        $this->audit($actor->id, $target, 'account.read', (bool) $allowed);
        abort_unless($allowed, 404);

        return (array) $row;
    }
}

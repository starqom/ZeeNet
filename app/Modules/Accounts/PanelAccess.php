<?php

namespace App\Modules\Accounts;

use App\Modules\Accounts\Contracts\AccountDirectory;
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

    private function audit(string $actor, string $target, string $action, bool $allowed): void
    {
        DB::table('panel_audit')->insert([
            'actor_id' => $actor, 'target_id' => $target, 'action' => $action, 'allowed' => $allowed,
        ]);
    }

    public function support(Request $request, object $actor): ?object
    {
        $id = $request->session()->get('support');
        if (! $id || $actor->role !== 'admin') {
            return null;
        }
        $row = DB::table('support_sessions')->where('id', $id)->where('actor_id', $actor->id)
            ->whereNull('ended_at')->where('expires_at', '>', now())->first();
        if (! $row || ! $this->accounts->isActive($row->account_id)
            || array_diff(['support.open', 'account.read'], $this->grants($actor, $row->account_id))) {
            $this->close($request);
            return null;
        }

        return $row;
    }

    public function open(Request $request, object $actor, string $target, string $reason): string
    {
        $allowed = $actor->role === 'admin' && $this->accounts->isActive($target)
            && ! array_diff(['support.open', 'account.read'], $this->grants($actor, $target));
        $this->audit($actor->id, $target, 'support.open', $allowed);
        abort_unless($allowed, 404);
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
                DB::table('support_sessions')->where('id', $id)->update(['ended_at' => now()]);
                $this->audit($row->actor_id, $row->account_id, 'support.close', true);
            }
        }
    }

    public function projection(Request $request, object $actor, string $target): array
    {
        $support = $this->support($request, $actor);
        $allowed = $actor->role === 'customer' ? $actor->account_id === $target
            : $support && $support->account_id === $target && $support->id === $request->header('X-Support-Id');
        $this->audit($actor->id, $target, 'account.read', $allowed);
        abort_unless($allowed, 404);
        $fields = ['id'];
        if ($actor->role === 'customer' || in_array('account.created_at', $this->grants($actor, $target), true)) {
            $fields[] = 'created_at';
        }

        return (array) DB::table('accounts')->where('id', $target)->whereNull('disabled_at')->firstOrFail($fields);
    }
}

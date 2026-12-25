<?php

namespace App\Modules\Accounts;

use App\Modules\Accounts\Contracts\AccountDirectory;
use Carbon\CarbonImmutable;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;

final class PanelAccess
{
    public function __construct(private AccountDirectory $accounts, private AdminPermissions $permissions) {}

    public function identityStatus(object $actor): ?string
    {
        if ($actor->role !== 'customer' || $actor->account_id === null) {
            return null;
        }
        $status = DB::table('identity_profiles')->where('account_id', $actor->account_id)->value('status');

        return is_string($status) ? $status : null;
    }

    /** @return array<int, string> */
    public function adminPermissions(object $actor): array
    {
        return $actor->role === 'admin' ? $this->permissions->active($actor->id) : [];
    }

    public function mobileVerified(object $actor): bool
    {
        return $actor->mobile_verified_at !== null;
    }

    public function requireCustomer(Request $request): object
    {
        $actor = $this->actor($request);
        abort_unless($actor->role === 'customer', 403);

        return $actor;
    }

    public function requireAdminPermission(
        Request $request,
        object $actor,
        string $permission,
        string $auditAction,
        ?string $target = null,
    ): void {
        $support = $actor->role === 'admin' ? $this->support($request, $actor) : null;
        $allowed = $actor->role === 'admin' && $support === null
            && $this->permissions->has($actor->id, $permission);
        $this->audit($actor->id, $target, $auditAction, $allowed);
        abort_unless($allowed, 403);
    }

    public function requireSupportRead(Request $request, object $actor, ?string $target = null): object
    {
        $support = $actor->role === 'admin' ? $this->support($request, $actor) : null;
        $header = (string) $request->header('X-Support-Id');
        $account = $support?->account_id;
        $allowed = $support !== null && $header !== '' && hash_equals($support->id, $header)
            && ($target === null || $account === $target);
        $this->audit($actor->id, $account ?? $target, 'support.read', $allowed);
        abort_unless($allowed, 403);

        return $support;
    }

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

    public function audit(string $actor, ?string $target, string $action, bool $allowed): void
    {
        if ($target !== null && ! Str::isUuid($target)) {
            $target = null;
        }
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
     * Server-derived navigation for the current actor, grants and feature
     * availability. Under-construction entries are explicit, permitted-role
     * routes; no future/P3 commercial route is advertised here.
     *
     * @return array<int, array{title:string, items:array<int, array<string, mixed>>}>
     */
    public function navigation(object $actor, ?object $support, bool $canConfigure): array
    {
        $groups = [[
            'title' => 'فضای کاری',
            'items' => [[
                'title' => 'داشبورد', 'url' => '/', 'icon' => 'dashboard', 'status' => 'ready',
            ]],
        ]];
        if ($support !== null) {
            return $groups;
        }
        if ($actor->role === 'customer') {
            $groups[0]['items'][] = ['title' => 'احراز هویت', 'url' => '/identity', 'icon' => 'id-card', 'status' => 'ready'];
            $groups[0]['items'][] = ['title' => 'دفترچه مخاطبین', 'url' => '/contacts', 'icon' => 'address-book', 'status' => 'ready'];
            $groups[0]['items'][] = ['title' => 'گیرندگان', 'url' => '/recipients', 'icon' => 'users', 'status' => 'ready'];
        }
        $groups[] = [
            'title' => 'حساب کاربری',
            'items' => [
                ['title' => 'پروفایل', 'url' => '/settings/profile', 'icon' => 'profile', 'status' => 'ready'],
                ['title' => 'مرکز تنظیمات', 'url' => '/settings', 'icon' => 'settings', 'status' => 'ready'],
                ['title' => 'امنیت حساب', 'url' => '/settings/account', 'icon' => 'shield', 'status' => 'under_construction'],
                ['title' => 'اعلان‌ها', 'url' => '/settings/notifications', 'icon' => 'bell', 'status' => 'under_construction'],
            ],
        ];
        if ($actor->role === 'admin') {
            $items = [[
                'title' => 'کاربران',
                'icon' => 'users',
                'status' => 'ready',
                'items' => [[
                    'title' => 'فهرست کاربران', 'url' => '/users', 'icon' => 'list', 'status' => 'ready',
                ]],
            ]];
            if ($canConfigure) {
                $items[] = [
                    'title' => 'تنظیمات',
                    'icon' => 'settings',
                    'status' => 'ready',
                    'items' => [[
                        'title' => 'پیامک ورود', 'url' => '/settings/otp', 'icon' => 'message', 'status' => 'ready',
                    ]],
                ];
            }
            if ($this->permissions->has($actor->id, 'identity.review')) {
                $items[] = [
                    'title' => 'احراز هویت',
                    'icon' => 'id-card',
                    'status' => 'ready',
                    'items' => [[
                        'title' => 'بررسی پرونده‌ها', 'url' => '/admin/identity', 'icon' => 'list', 'status' => 'ready',
                    ]],
                ];
            }
            $groups[] = ['title' => 'مدیریت', 'items' => $items];
        }

        return $groups;
    }

    /**
     * Validated support-target list query with server-side search, sorting,
     * pagination and server-computed five-card/status facet statistics. All
     * counts and rows derive from the actor's fully-granted active scope.
     *
     * @return array{targets:array<int, array<string, mixed>>, pagination:array<string,int>, stats:array<string,int|null>, filters:array<string,array<string,int>>}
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

        $params = $this->validatedSupportTargetParams($request);
        $self = array_values(array_unique(array_filter([$actor->id, $actor->account_id], 'is_string')));
        $query = DB::table('accounts as a')
            ->whereNull('a.disabled_at')
            ->whereExists(function ($q) use ($actor): void {
                $q->selectRaw('1')->from('panel_grants as g')
                    ->whereColumn('g.account_id', 'a.id')
                    ->where('g.principal_id', $actor->id)
                    ->where('g.ability', 'support.open')
                    ->whereNull('g.revoked_at')->where('g.granted_at', '<=', now());
            })
            ->whereExists(function ($q) use ($actor): void {
                $q->selectRaw('1')->from('panel_grants as g')
                    ->whereColumn('g.account_id', 'a.id')
                    ->where('g.principal_id', $actor->id)
                    ->where('g.ability', 'account.read')
                    ->whereNull('g.revoked_at')->where('g.granted_at', '<=', now());
            })
            ->select(['a.id', 'a.created_at'])
            ->selectRaw(
                'EXISTS (SELECT 1 FROM panel_grants AS cg WHERE cg.principal_id = ? AND cg.account_id = a.id AND cg.ability = ? AND cg.revoked_at IS NULL AND cg.granted_at <= ?) AS can_see_created',
                [$actor->id, 'account.created_at', now()]
            );
        if ($self !== []) {
            $query->whereNotIn('a.id', $self);
        }

        $threshold = CarbonImmutable::instance(now())->subDays(30);
        $all = [];
        foreach ($query->get() as $row) {
            $canSeeCreated = (bool) $row->can_see_created;
            $created = $canSeeCreated && $row->created_at !== null
                ? CarbonImmutable::parse($row->created_at, 'UTC')
                : null;
            $status = $created === null ? 'unknown' : ($created->greaterThanOrEqualTo($threshold) ? 'new' : 'established');
            $all[] = [
                'id' => (string) $row->id,
                'label' => 'حساب کاربری '.strtoupper(substr((string) $row->id, -4)),
                'masked_id' => $this->maskId((string) $row->id),
                'created_at' => $created,
                'can_see_created' => $canSeeCreated,
                'status' => $status,
            ];
        }

        $q = $params['q'];
        $dateRange = $q !== '' ? JalaliDate::searchDateRange($q) : null;
        $needle = JalaliDate::normalizeSearch($q);
        $idNeedle = preg_replace('/[\s\-_•·.,،٬]+/u', '', mb_strtolower(JalaliDate::normalizeDigits($q), 'UTF-8')) ?? '';
        $filtered = array_values(array_filter($all, function (array $row) use ($q, $needle, $idNeedle, $dateRange, $params): bool {
            if ($needle !== '') {
                $idHay = str_replace('-', '', strtolower($row['id']));
                $labelHay = JalaliDate::normalizeSearch($row['label']);
                $idMatch = $idNeedle !== '' && str_contains($idHay, $idNeedle);
                $labelMatch = str_contains($labelHay, $needle);
                $dateMatch = $dateRange !== null && $row['created_at'] !== null
                    && $row['created_at']->greaterThanOrEqualTo($dateRange['start'])
                    && $row['created_at']->lessThan($dateRange['end']);
                if (! $idMatch && ! $labelMatch && ! $dateMatch) {
                    return false;
                }
            }
            if ($params['created_from'] !== null) {
                if ($row['created_at'] === null || $row['created_at']->lessThan($params['created_from'])) {
                    return false;
                }
            }
            if ($params['created_to'] !== null) {
                if ($row['created_at'] === null || $row['created_at']->greaterThanOrEqualTo($params['created_to'])) {
                    return false;
                }
            }

            return true;
        }));

        $facet = ['all' => count($filtered), 'new' => 0, 'established' => 0, 'unknown' => 0];
        foreach ($filtered as $row) {
            $facet[$row['status']]++;
        }
        $stats = [
            'total' => $facet['all'],
            'new' => $facet['new'],
            'established' => $facet['established'],
            'unknown' => $facet['unknown'],
            'new_percent' => $facet['all'] > 0 ? (int) round(($facet['new'] * 100) / $facet['all']) : null,
        ];

        $rows = $params['status'] === null
            ? $filtered
            : array_values(array_filter($filtered, fn (array $row) => $row['status'] === $params['status']));

        $sort = $params['sort'];
        $dir = $params['dir'];
        usort($rows, function (array $a, array $b) use ($sort, $dir): int {
            if ($sort === 'created_at') {
                if ($a['created_at'] === null && $b['created_at'] !== null) {
                    return 1;
                }
                if ($a['created_at'] !== null && $b['created_at'] === null) {
                    return -1;
                }
                $cmp = $a['created_at']?->getTimestamp() <=> $b['created_at']?->getTimestamp();
            } else {
                $left = $a[$sort === 'account_id' ? 'id' : $sort];
                $right = $b[$sort === 'account_id' ? 'id' : $sort];
                $cmp = strcmp($left, $right);
            }
            if ($cmp === 0) {
                return strcmp($a['id'], $b['id']);
            }

            return $dir === 'desc' ? -$cmp : $cmp;
        });

        $total = count($rows);
        $totalPages = max(1, (int) ceil($total / $params['per_page']));
        $offset = ($params['page'] - 1) * $params['per_page'];
        $slice = array_slice($rows, $offset, $params['per_page']);
        $targets = array_map(function (array $row): array {
            $item = [
                'account_id' => $row['id'],
                'label' => $row['label'],
                'masked_id' => $row['masked_id'],
                'status' => $row['status'],
            ];
            if ($row['can_see_created'] && $row['created_at'] !== null) {
                $item['created_at'] = $row['created_at']->utc()->format('Y-m-d\TH:i:s\Z');
            }

            return $item;
        }, $slice);
        $this->audit($actor->id, null, 'support.targets', true);

        return [
            'targets' => $targets,
            'pagination' => [
                'page' => $params['page'], 'per_page' => $params['per_page'],
                'total' => $total, 'total_pages' => $totalPages,
            ],
            'stats' => $stats,
            'filters' => ['statuses' => $facet],
        ];
    }

    /**
     * @return array{q:string, status:?string, created_from:?CarbonImmutable, created_to:?CarbonImmutable, sort:string, dir:string, page:int, per_page:int}
     */
    private function validatedSupportTargetParams(Request $request): array
    {
        $raw = $request->query();
        $allowed = ['q', 'status', 'created_from', 'created_to', 'sort', 'dir', 'page', 'per_page'];
        $unknown = array_diff(array_keys($raw), $allowed);
        if ($unknown !== []) {
            abort(422);
        }
        $value = function (string $key) use ($raw): ?string {
            if (! array_key_exists($key, $raw)) {
                return null;
            }
            if (! is_string($raw[$key]) && ! is_int($raw[$key])) {
                abort(422);
            }
            $v = trim((string) $raw[$key]);

            return $v === '' ? null : $v;
        };
        $q = $value('q') ?? '';
        if (mb_strlen($q) > 100) {
            abort(422);
        }
        $status = $value('status');
        if ($status !== null && ! in_array($status, ['new', 'established', 'unknown'], true)) {
            abort(422);
        }
        $sort = $value('sort') ?? 'created_at';
        if (! in_array($sort, ['created_at', 'label', 'masked_id', 'account_id'], true)) {
            abort(422);
        }
        $dir = $value('dir') ?? ($sort === 'created_at' ? 'desc' : 'asc');
        if (! in_array($dir, ['asc', 'desc'], true)) {
            abort(422);
        }
        $positive = function (string $key, int $default, int $max) use ($value): int {
            $v = $value($key);
            if ($v === null) {
                return $default;
            }
            if (! preg_match('/\A[1-9]\d*\z/', $v) || strlen($v) > 9) {
                abort(422);
            }
            $n = (int) $v;
            if ($n > $max) {
                abort(422);
            }

            return $n;
        };
        $page = $positive('page', 1, 1000000);
        $perPage = $positive('per_page', 10, 50);
        $date = function (string $key) use ($value): ?CarbonImmutable {
            $v = $value($key);
            if ($v === null) {
                return null;
            }
            if (! preg_match(
                '/\A(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?(Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)\z/',
                $v, $m
            )) {
                abort(422);
            }
            if (! checkdate((int) $m[2], (int) $m[3], (int) $m[1])
                || (int) $m[4] > 23 || (int) $m[5] > 59 || (int) $m[6] > 59) {
                abort(422);
            }
            $iso = sprintf(
                '%04d-%02d-%02dT%02d:%02d:%02d.%s%s',
                (int) $m[1], (int) $m[2], (int) $m[3], (int) $m[4], (int) $m[5], (int) $m[6],
                str_pad($m[7] ?? '0', 6, '0'), $m[8]
            );

            return CarbonImmutable::parse($iso)->utc();
        };
        $from = $date('created_from');
        $to = $date('created_to');
        if ($from !== null && $to !== null && $from->greaterThan($to)) {
            abort(422);
        }

        return [
            'q' => $q, 'status' => $status, 'created_from' => $from, 'created_to' => $to,
            'sort' => $sort, 'dir' => $dir, 'page' => $page, 'per_page' => $perPage,
        ];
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

<?php

namespace App\Modules\Accounts;

use Illuminate\Support\Facades\DB;

final class AdminPermissions
{
    public const KNOWN = [
        'admin.manage',
        'identity.review',
        'contacts.restore',
        'line.manage',
        'inbox.read',
        'audit.read',
    ];

    /** @return array<int, string> */
    public function active(string $principalId): array
    {
        return DB::table('admin_permissions')
            ->where('principal_id', $principalId)
            ->whereNull('revoked_at')
            ->where('granted_at', '<=', now())
            ->orderBy('permission')
            ->pluck('permission')
            ->filter(fn ($permission) => in_array($permission, self::KNOWN, true))
            ->values()
            ->all();
    }

    public function has(string $principalId, string $permission): bool
    {
        if (! in_array($permission, self::KNOWN, true)) {
            return false;
        }

        return DB::table('admin_permissions')
            ->where('principal_id', $principalId)
            ->where('permission', $permission)
            ->whereNull('revoked_at')
            ->where('granted_at', '<=', now())
            ->exists();
    }

    public function isAdminTarget(string $principalId): bool
    {
        if (! \Illuminate\Support\Str::isUuid($principalId)) {
            return false;
        }
        return DB::table('panel_principals')
            ->where('id', $principalId)
            ->where('role', 'admin')
            ->exists();
    }

    /** @return array{principal_id:string, permissions:array<int, string>}|null */
    public function listing(string $principalId): ?array
    {
        if (! $this->isAdminTarget($principalId)) {
            return null;
        }

        return ['principal_id' => $principalId, 'permissions' => $this->active($principalId)];
    }

    /**
     * Replace an administrator's live permission set. Revoked rows stay as
     * audit history; grants are independent from account-scoped panel_grants.
     *
     * @param  array<int, string>  $permissions
     * @return array{principal_id:string, permissions:array<int, string>}|null
     */
    public function replace(string $actorId, string $principalId, array $permissions): ?array
    {
        if (! \Illuminate\Support\Str::isUuid($principalId)) {
            return null;
        }
        $wanted = array_values(array_unique($permissions));

        return DB::transaction(function () use ($actorId, $principalId, $wanted): ?array {
            $target = DB::table('panel_principals')->where('id', $principalId)
                ->where('role', 'admin')->lockForUpdate()->first();
            if (! $target) {
                return null;
            }
            $existing = DB::table('admin_permissions')->where('principal_id', $principalId)
                ->lockForUpdate()->get()->keyBy('permission');
            $now = now();
            foreach (self::KNOWN as $permission) {
                $row = $existing->get($permission);
                if (in_array($permission, $wanted, true)) {
                    if (! $row) {
                        DB::table('admin_permissions')->insert([
                            'principal_id' => $principalId, 'permission' => $permission,
                            'granted_at' => $now, 'granted_by' => $actorId,
                            'revoked_at' => null, 'revoked_by' => null,
                        ]);
                    } elseif ($row->revoked_at !== null) {
                        DB::table('admin_permissions')
                            ->where('principal_id', $principalId)->where('permission', $permission)
                            ->update([
                                'granted_at' => $now, 'granted_by' => $actorId,
                                'revoked_at' => null, 'revoked_by' => null,
                            ]);
                    }
                } elseif ($row && $row->revoked_at === null) {
                    DB::table('admin_permissions')
                        ->where('principal_id', $principalId)->where('permission', $permission)
                        ->update(['revoked_at' => $now, 'revoked_by' => $actorId]);
                }
            }

            return ['principal_id' => $principalId, 'permissions' => $this->active($principalId)];
        });
    }
}

<?php

namespace App\Modules\Accounts\Contracts;

interface AdminDirectory
{
    /**
     * Resolve the deterministic administrator principal that owns installation-wide
     * settings when no persisted owner binding exists.
     */
    public function adminId(): ?string;
}

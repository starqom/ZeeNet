<?php

namespace App\Support;

interface ReadinessDependencies
{
    public function postgres(): bool;

    public function redis(): bool;
}

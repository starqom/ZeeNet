<?php

namespace App\Modules\Accounts\Contracts;

interface MobileNumber
{
    public function normalize(string $input): ?string;

    public function key(string $canonical): string;

    public function digits(string $value): string;
}

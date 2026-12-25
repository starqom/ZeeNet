<?php

namespace App\Modules\Accounts;

use App\Modules\Accounts\Contracts\MobileNumber;

final class MobileNumbers implements MobileNumber
{
    public function normalize(string $input): ?string
    {
        return Mobile::normalize($input);
    }

    public function key(string $canonical): string
    {
        return Mobile::key($canonical);
    }

    public function digits(string $value): string
    {
        return Mobile::digits($value);
    }
}

<?php

namespace App\Modules\SmsEngine;

use App\Modules\SmsEngine\Contracts\ResultCodec;

/** Port adapter for the public language-neutral result JSON contract. */
final class SmsResultCodec implements ResultCodec
{
    public function fromJson(string $json): array
    {
        return SmsResultV1::fromJson($json);
    }

    public function toJson(array $event): string
    {
        return SmsResultV1::toJson($event);
    }
}

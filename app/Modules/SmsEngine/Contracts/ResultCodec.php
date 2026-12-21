<?php

namespace App\Modules\SmsEngine\Contracts;

interface ResultCodec
{
    /** @return array<string,mixed> */
    public function fromJson(string $json): array;

    /** @param array<string,mixed> $event */
    public function toJson(array $event): string;
}

<?php

namespace App\Modules\SmsEngine\Contracts;

enum AttemptResult: string
{
    case Accepted = 'ACCEPTED';
    case Rejected = 'REJECTED';
    case Unknown = 'UNKNOWN';
}

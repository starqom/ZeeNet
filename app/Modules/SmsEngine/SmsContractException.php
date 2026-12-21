<?php

namespace App\Modules\SmsEngine;

use InvalidArgumentException;

/** A durable event failed versioned contract/state verification. */
final class SmsContractException extends InvalidArgumentException
{
}

<?php

namespace App\Modules\SmsEngine;

use App\Modules\SmsEngine\Contracts\ResultInbox;
use Closure;
use Illuminate\Support\Facades\DB;
use InvalidArgumentException;
use Throwable;

/**
 * Transactional inbox. The dedupe row and the consumer effect commit together;
 * duplicate event IDs and duplicate effect keys within an account never rerun.
 */
final class Inbox implements ResultInbox
{
    public function __construct(private DatabaseClock $clock) {}

    /**
     * @param  array<string,mixed>  $event
     * @param  Closure(array<string,mixed>):mixed  $effect
     * @param  (Closure(array<string,mixed>):bool)|null  $verify
     * @return array{status:string,event_id:string,effect_key:string}
     */
    public function apply(string $accountId, array $event, Closure $effect, ?Closure $verify = null): array
    {
        if (! RedisWakeup::isUuid($accountId)) {
            throw new SmsContractException('inbox account');
        }
        $event = SmsResultV1::validate($event);
        if ($event['account_id'] !== $accountId) {
            throw new SmsContractException('inbox account mismatch');
        }
        $eventId = $event['id'];
        $effectKey = $event['payload']['idempotency_key'];

        try {
            return DB::transaction(function () use ($accountId, $eventId, $effectKey, $event, $effect, $verify) {
                // Serialize concurrent consumers of the same effect key; hash
                // collisions only reduce concurrency and never weaken dedupe.
                DB::select('SELECT pg_advisory_xact_lock(hashtext(?), hashtext(?))', [$accountId, $effectKey]);

                // Verify the event against durable state before returning a
                // duplicate so a tampered re-delivery cannot masquerade as done.
                if ($verify !== null && $verify($event) !== true) {
                    throw new SmsContractException('inbox verification failed');
                }
                if (DB::table('outbox_inbox')->where('account_id', $accountId)->where('event_id', $eventId)->exists()) {
                    return ['status' => 'duplicate', 'event_id' => $eventId, 'effect_key' => $effectKey];
                }
                if (DB::table('outbox_inbox')->where('account_id', $accountId)->where('effect_key', $effectKey)->exists()) {
                    return ['status' => 'duplicate', 'event_id' => $eventId, 'effect_key' => $effectKey];
                }
                DB::table('outbox_inbox')->insert([
                    'account_id' => $accountId,
                    'event_id' => $eventId,
                    'effect_key' => $effectKey,
                    'correlation_id' => $event['correlation_id'],
                    'type' => $event['type'],
                    'fence' => $event['payload']['fence'],
                    'payload' => SmsResultV1::toJson($event),
                    'processed_at' => $this->clock->now()->toISOString(),
                ]);
                $effect($event);

                return ['status' => 'processed', 'event_id' => $eventId, 'effect_key' => $effectKey];
            });
        } catch (InvalidArgumentException $exception) {
            throw $exception;
        } catch (Throwable $exception) {
            // Do not surface database values or payloads in logs. Rollback is
            // guaranteed by DB::transaction when any effect step throws.
            throw new InvalidArgumentException('inbox effect failed', 0, $exception);
        }
    }
}

<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Foundation\Http\Middleware\PreventRequestForgery;

final class PanelCsrf extends PreventRequestForgery
{
    public function handle($request, Closure $next)
    {
        if (! $this->isReading($request) && (! $request->isJson() || $request->query->count() !== 0
            || ! hash_equals($request->session()->token(), (string) $request->header('X-CSRF-TOKEN')))) {
            return response()->json(['message' => 'Session expired'], 419);
        }

        return $next($request)->header('Cache-Control', 'private, no-store');
    }
}

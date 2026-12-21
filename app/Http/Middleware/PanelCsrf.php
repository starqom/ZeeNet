<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Foundation\Http\Middleware\PreventRequestForgery;

final class PanelCsrf extends PreventRequestForgery
{
    public function handle($request, Closure $next)
    {
        $origin = $request->headers->get('Origin');
        $originAllowed = $origin === null || $this->sameOrigin($request, (string) $origin);
        if (! $this->isReading($request) && (! $request->isJson() || $request->query->count() !== 0
            || ! hash_equals($request->session()->token(), (string) $request->header('X-CSRF-TOKEN'))
            || ! $originAllowed)) {
            return response()->json(['message' => 'Session expired'], 419)
                ->header('Cache-Control', 'private, no-store');
        }

        return $next($request)->header('Cache-Control', 'private, no-store');
    }

    private function sameOrigin($request, string $origin): bool
    {
        $parts = parse_url($origin);
        if (! is_array($parts) || empty($parts['scheme']) || empty($parts['host'])) {
            return false;
        }
        $scheme = strtolower((string) $parts['scheme']);
        $port = (int) ($parts['port'] ?? ($scheme === 'https' ? 443 : 80));
        $requestScheme = strtolower($request->getScheme());
        $requestPort = (int) ($request->getPort() ?: ($requestScheme === 'https' ? 443 : 80));

        return $scheme === $requestScheme && $port === $requestPort
            && hash_equals(strtolower($request->getHost()), strtolower((string) $parts['host']));
    }
}

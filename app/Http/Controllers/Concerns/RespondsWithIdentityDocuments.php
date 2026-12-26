<?php

namespace App\Http\Controllers\Concerns;

use Illuminate\Support\Facades\Storage;

trait RespondsWithIdentityDocuments
{
    private function documentResponse(object $document)
    {
        $bytes = Storage::disk('local')->get($document->path);
        abort_unless(is_string($bytes), 404);
        $original = (string) $document->original_name;
        $fallback = preg_replace('/[^A-Za-z0-9._-]+/', '_', $original) ?: 'document';
        $disposition = 'attachment; filename="'.$fallback.'"; filename*=UTF-8\'\''.rawurlencode($original);

        return response($bytes, 200, [
            'Content-Type' => $document->mime,
            'Content-Disposition' => $disposition,
            'X-Content-Type-Options' => 'nosniff',
            'Cache-Control' => 'private, no-store',
        ]);
    }
}

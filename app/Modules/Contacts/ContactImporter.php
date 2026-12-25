<?php

namespace App\Modules\Contacts;

use App\Modules\Accounts\Contracts\MobileNumber;
use Carbon\CarbonImmutable;
use DOMDocument;
use DOMElement;
use DOMXPath;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Crypt;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Illuminate\Validation\ValidationException;

final class ContactImporter
{
    private const MAX_BYTES = 10 * 1024 * 1024;

    private const MAX_ROWS = 100000;

    private const MAX_XML_BYTES = 64 * 1024 * 1024;

    private const FIELDS = ['mobile', 'first_name', 'last_name'];

    public function __construct(private MobileNumber $mobiles) {}

    private function fail(string $field, string $message): never
    {
        throw ValidationException::withMessages([$field => [$message]]);
    }

    private function ownedNotebook(string $accountId, mixed $notebookId): object
    {
        if (! is_string($notebookId) || trim($notebookId) === '') {
            $this->fail('notebook_id', 'notebook required');
        }
        if (! Str::isUuid($notebookId)) {
            abort(404);
        }
        $row = DB::table('notebooks')->where('id', $notebookId)
            ->where('account_id', $accountId)->whereNull('deleted_at')->first();
        if (! $row) {
            abort(404);
        }

        return $row;
    }

    /** @return array{columns:array<int,string>, rows:array<int,array{row_number:int, values:array<int,string>, formula:bool}>} */
    private function parseDelimited(string $content): array
    {
        if (! mb_check_encoding($content, 'UTF-8') || str_contains($content, "\0")) {
            $this->fail('file', 'invalid text content');
        }
        if (str_starts_with($content, "\xEF\xBB\xBF")) {
            $content = substr($content, 3);
        }
        $stream = fopen('php://temp', 'r+');
        if ($stream === false) {
            $this->fail('file', 'unreadable file');
        }
        fwrite($stream, $content);
        rewind($stream);
        $header = fgetcsv($stream, null, ',', '"', '\\');
        if (! is_array($header) || $header === [] || (count($header) === 1 && trim((string) $header[0]) === '')) {
            fclose($stream);
            $this->fail('file', 'header required');
        }
        $columns = array_map(fn ($value): string => trim((string) $value), $header);
        $rows = [];
        $line = 1;
        while (($cells = fgetcsv($stream, null, ',', '"', '\\')) !== false) {
            $line++;
            if ($cells === [null]) {
                continue;
            }
            $nonEmpty = false;
            foreach ($cells as $cell) {
                if (trim((string) $cell) !== '') {
                    $nonEmpty = true;
                    break;
                }
            }
            if (! $nonEmpty) {
                continue;
            }
            if (count($rows) >= self::MAX_ROWS) {
                fclose($stream);
                $this->fail('file', 'too many rows');
            }
            $values = [];
            for ($i = 0, $n = count($columns); $i < $n; $i++) {
                $values[] = trim((string) ($cells[$i] ?? ''));
            }
            $rows[] = ['row_number' => $line, 'values' => $values, 'formula' => false];
        }
        fclose($stream);

        return ['columns' => $columns, 'rows' => $rows];
    }

    /** @return array<string, string>|null */
    private function unzipFiles(string $data): ?array
    {
        $eocd = strrpos($data, "PK\x05\x06");
        if ($eocd === false || strlen($data) - $eocd < 22) {
            return null;
        }
        $end = unpack('vdisk/vcd_start_disk/ventries_disk/ventries/Vcd_size/Vcd_offset/vcomment_len', substr($data, $eocd + 4, 18));
        if (! is_array($end) || $end['entries'] < 1 || $end['entries'] > 5000
            || $end['cd_offset'] + $end['cd_size'] > strlen($data)) {
            return null;
        }
        $pos = (int) $end['cd_offset'];
        $entries = [];
        for ($i = 0; $i < (int) $end['entries']; $i++) {
            if ($pos + 46 > strlen($data) || substr($data, $pos, 4) !== "PK\x01\x02") {
                return null;
            }
            $central = unpack(
                'vverMade/vverNeed/vflags/vmethod/vtime/vdate/Vcrc/Vcomp/Vuncomp/vnameLen/vextraLen/vcommentLen/vdiskStart/vinternal/Vexternal/VlocalOffset',
                substr($data, $pos + 4, 42)
            );
            if (! is_array($central)) {
                return null;
            }
            $nameLen = (int) $central['nameLen'];
            $extraLen = (int) $central['extraLen'];
            $commentLen = (int) $central['commentLen'];
            if ($pos + 46 + $nameLen + $extraLen + $commentLen > strlen($data)) {
                return null;
            }
            $name = substr($data, $pos + 46, $nameLen);
            if (str_contains($name, "\0") || str_contains($name, '..')) {
                return null;
            }
            $entries[$name] = $central;
            $pos += 46 + $nameLen + $extraLen + $commentLen;
        }

        $files = [];
        $total = 0;
        foreach ($entries as $name => $entry) {
            $local = (int) $entry['localOffset'];
            if ($local + 30 > strlen($data) || substr($data, $local, 4) !== "PK\x03\x04") {
                return null;
            }
            $localInfo = unpack('vnameLen/vextraLen', substr($data, $local + 26, 4));
            if (! is_array($localInfo)) {
                return null;
            }
            $start = $local + 30 + (int) $localInfo['nameLen'] + (int) $localInfo['extraLen'];
            $compSize = (int) $entry['comp'];
            if ($start + $compSize > strlen($data)) {
                return null;
            }
            $compressed = substr($data, $start, $compSize);
            if ((int) $entry['method'] === 0) {
                $uncompressed = $compressed;
            } elseif ((int) $entry['method'] === 8) {
                $uncompressed = @gzinflate($compressed);
                if (! is_string($uncompressed)) {
                    return null;
                }
            } else {
                return null;
            }
            $total += strlen($uncompressed);
            if ($total > self::MAX_XML_BYTES || strlen($uncompressed) > self::MAX_XML_BYTES) {
                return null;
            }
            $files[$name] = $uncompressed;
        }

        return $files;
    }

    private function xml(string $xml): ?DOMDocument
    {
        if ($xml === '' || stripos($xml, '<!ENTITY') !== false || stripos($xml, '<!DOCTYPE') !== false) {
            return null;
        }
        $previous = libxml_use_internal_errors(true);
        $dom = new DOMDocument();
        $ok = $dom->loadXML($xml, LIBXML_NONET | LIBXML_COMPACT | LIBXML_NOERROR | LIBXML_NOWARNING);
        libxml_clear_errors();
        libxml_use_internal_errors($previous);

        return $ok ? $dom : null;
    }

    /** @return array<int,string>|null */
    private function sharedStrings(?string $xml): ?array
    {
        if ($xml === null) {
            return [];
        }
        $dom = $this->xml($xml);
        if (! $dom) {
            return null;
        }
        $xpath = new DOMXPath($dom);
        $out = [];
        foreach ($xpath->query('//*[local-name()="si"]') ?: [] as $si) {
            if (! $si instanceof DOMElement) {
                continue;
            }
            $text = '';
            foreach ($xpath->query('.//*[local-name()="t"]', $si) ?: [] as $t) {
                $text .= $t->textContent;
            }
            $out[] = $text;
        }

        return $out;
    }

    /** @return array{columns:array<int,string>, rows:array<int,array{row_number:int, values:array<int,string>, formula:bool}>}|null */
    private function parseXlsx(string $bytes): ?array
    {
        $files = $this->unzipFiles($bytes);
        if ($files === null) {
            return null;
        }
        foreach (array_keys($files) as $name) {
            if (stripos((string) $name, 'vbaproject') !== false) {
                return null;
            }
        }
        $sheetName = 'xl/worksheets/sheet1.xml';
        if (! isset($files[$sheetName])) {
            $candidates = [];
            foreach (array_keys($files) as $name) {
                if (preg_match('#\Axl/worksheets/sheet[0-9]+\.xml\z#i', (string) $name)) {
                    $candidates[] = $name;
                }
            }
            sort($candidates, SORT_NATURAL);
            if ($candidates === []) {
                return null;
            }
            $sheetName = (string) $candidates[0];
        }
        $shared = $this->sharedStrings($files['xl/sharedStrings.xml'] ?? null);
        if ($shared === null) {
            return null;
        }
        $sheet = $this->xml($files[$sheetName]);
        if (! $sheet) {
            return null;
        }
        $xpath = new DOMXPath($sheet);
        $rows = $xpath->query('//*[local-name()="sheetData"]/*[local-name()="row"]');
        if ($rows === false) {
            return null;
        }
        $parsed = [];
        $header = null;
        $dataRows = [];
        $lastRowNumber = 0;
        foreach ($rows as $rowEl) {
            if (! $rowEl instanceof DOMElement) {
                continue;
            }
            $rowNumber = (int) ($rowEl->getAttribute('r') !== '' ? $rowEl->getAttribute('r') : $lastRowNumber + 1);
            $lastRowNumber = $rowNumber;
            $values = [];
            $formula = false;
            $hasAny = false;
            $nextCol = 0;
            foreach ($rowEl->childNodes as $cell) {
                if (! $cell instanceof DOMElement || strtolower($cell->localName) !== 'c') {
                    continue;
                }
                $ref = $cell->getAttribute('r');
                $col = $nextCol;
                if (preg_match('/\A([A-Z]+)[0-9]+\z/i', $ref, $m)) {
                    $col = 0;
                    foreach (str_split(strtoupper($m[1])) as $char) {
                        $col = $col * 26 + (ord($char) - 64);
                    }
                    $col--;
                }
                $nextCol = $col + 1;
                if ($col > 16383) {
                    return null;
                }
                $cellFormula = false;
                foreach ($cell->childNodes as $child) {
                    if ($child instanceof DOMElement && strtolower($child->localName) === 'f') {
                        $cellFormula = true;
                        break;
                    }
                }
                $value = '';
                if ($cellFormula) {
                    $formula = true;
                    $hasAny = true;
                } else {
                    $type = $cell->getAttribute('t');
                    $v = '';
                    $inline = '';
                    foreach ($cell->childNodes as $child) {
                        if (! $child instanceof DOMElement) {
                            continue;
                        }
                        if (strtolower($child->localName) === 'v') {
                            $v = $child->textContent;
                        } elseif (strtolower($child->localName) === 'is') {
                            foreach ($child->getElementsByTagName('*') as $desc) {
                                if (strtolower($desc->localName) === 't') {
                                    $inline .= $desc->textContent;
                                }
                            }
                        }
                    }
                    if ($type === 's') {
                        $index = (int) trim($v);
                        $value = $shared[$index] ?? '';
                    } elseif ($type === 'inlineStr') {
                        $value = $inline;
                    } else {
                        $value = $v;
                    }
                    if (trim($value) !== '') {
                        $hasAny = true;
                    }
                }
                $values[$col] = trim($value);
            }
            if (! $hasAny) {
                continue;
            }
            $width = $values === [] ? 0 : (max(array_keys($values)) + 1);
            $rowValues = [];
            for ($i = 0; $i < $width; $i++) {
                $rowValues[] = $values[$i] ?? '';
            }
            if ($header === null) {
                if ($formula) {
                    return null;
                }
                $header = $rowValues;
                continue;
            }
            if (count($dataRows) >= self::MAX_ROWS) {
                return null;
            }
            $dataRows[] = ['row_number' => $rowNumber, 'values' => $rowValues, 'formula' => $formula];
        }
        if ($header === null) {
            return null;
        }

        return ['columns' => $header, 'rows' => $dataRows];
    }

    /** @return array{mobile:string, first_name:string, last_name:string} */
    private function rawFields(array $values, array $index): array
    {
        $value = fn (string $key): string => isset($index[$key])
            ? trim((string) ($values[$index[$key]] ?? ''))
            : '';

        return ['mobile' => $value('mobile'), 'first_name' => $value('first_name'), 'last_name' => $value('last_name')];
    }

    /**
     * @return array<string, mixed>
     */
    public function preview(string $accountId, mixed $notebookId, mixed $file, mixed $mappingInput): array
    {
        $notebook = $this->ownedNotebook($accountId, $notebookId);
        if (! $file instanceof UploadedFile || ! $file->isValid()) {
            $this->fail('file', 'file required');
        }
        $size = (int) $file->getSize();
        if ($size <= 0 || $size > self::MAX_BYTES) {
            $this->fail('file', 'invalid file size');
        }
        $originalName = basename(str_replace('\\', '/', $file->getClientOriginalName()));
        $originalName = preg_replace('/[\x00-\x1F\x7F]/u', '', $originalName) ?? '';
        $originalName = mb_substr($originalName !== '' ? $originalName : 'contacts', 0, 255);
        $extension = strtolower(pathinfo($originalName, PATHINFO_EXTENSION));
        if (! in_array($extension, ['csv', 'txt', 'xlsx'], true)) {
            $this->fail('file', 'unsupported file type');
        }
        $path = $file->getRealPath();
        $bytes = is_string($path) ? file_get_contents($path) : false;
        if (! is_string($bytes) || strlen($bytes) === 0) {
            $this->fail('file', 'unreadable file');
        }
        if ($extension === 'xlsx') {
            $parsed = $this->parseXlsx($bytes);
            if ($parsed === null) {
                $this->fail('file', 'invalid xlsx file');
            }
            $mime = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
        } else {
            $parsed = $this->parseDelimited($bytes);
            $mime = $extension === 'txt' ? 'text/plain' : 'text/csv';
        }
        $columns = array_values(array_map(fn ($c): string => trim((string) $c), $parsed['columns']));
        if ($columns === [] || in_array('', $columns, true) || count(array_unique($columns)) !== count($columns)) {
            $this->fail('file', 'invalid header');
        }
        $defaultMapping = [];
        foreach (self::FIELDS as $field) {
            if (in_array($field, $columns, true)) {
                $defaultMapping[$field] = $field;
            }
        }
        $explicit = [];
        if ($mappingInput !== null && $mappingInput !== '') {
            if (is_string($mappingInput)) {
                try {
                    $mappingInput = json_decode($mappingInput, true, 8, JSON_THROW_ON_ERROR);
                } catch (\JsonException) {
                    $this->fail('mapping', 'invalid mapping');
                }
            }
            if (! is_array($mappingInput) || ($mappingInput !== [] && array_is_list($mappingInput))) {
                $this->fail('mapping', 'invalid mapping');
            }
            foreach ($mappingInput as $field => $column) {
                if (! is_string($field) || ! in_array($field, self::FIELDS, true)
                    || ! is_string($column) || trim($column) === '' || ! in_array(trim($column), $columns, true)) {
                    $this->fail('mapping', 'invalid mapping');
                }
                $explicit[$field] = trim($column);
            }
        }
        $mapping = [];
        foreach (self::FIELDS as $field) {
            $column = $explicit[$field] ?? $defaultMapping[$field] ?? null;
            if ($column !== null) {
                $mapping[$field] = $column;
            }
        }
        if (! isset($mapping['mobile'])) {
            $this->fail('file', 'mobile column required');
        }
        $index = array_flip($columns);
        foreach ($mapping as $column) {
            if (! array_key_exists($column, $index)) {
                $this->fail('mapping', 'invalid mapping');
            }
        }

        $rows = [];
        $summary = ['total' => 0, 'valid' => 0, 'invalid' => 0, 'duplicate' => 0, 'conflict' => 0];
        $seen = [];
        $now = CarbonImmutable::now('UTC');
        $importId = (string) Str::uuid();
        foreach ($parsed['rows'] as $row) {
            $raw = $this->rawFields($row['values'], $index);
            $status = 'valid';
            $message = null;
            $canonical = null;
            $mobileKey = null;
            if ($row['formula']) {
                $status = 'invalid';
                $message = 'formula cells are not allowed';
            } else {
                $canonical = $this->mobiles->normalize($raw['mobile']);
                if ($canonical === null) {
                    $status = 'invalid';
                    $message = 'invalid mobile';
                } elseif (mb_strlen($raw['first_name']) > 100 || mb_strlen($raw['last_name']) > 100) {
                    $status = 'invalid';
                    $message = 'name too long';
                } else {
                    $mobileKey = $this->mobiles->key($canonical);
                    if (array_key_exists($mobileKey, $seen)) {
                        $status = 'duplicate';
                        $message = 'duplicate row in file';
                    } else {
                        $seen[$mobileKey] = true;
                        $existing = DB::table('contacts')->where('account_id', $accountId)
                            ->where('mobile_key', $mobileKey)->first(['id', 'deleted_at']);
                        if ($existing) {
                            $status = 'conflict';
                            $message = $existing->deleted_at !== null
                                ? 'deleted contact requires restore'
                                : 'existing contact differs';
                        }
                    }
                }
            }
            $summary['total']++;
            $summary[$status]++;
            $payload = [
                'mobile' => $raw['mobile'],
                'mobile_canonical' => $canonical,
                'first_name' => $raw['first_name'],
                'last_name' => $raw['last_name'],
            ];
            $rows[] = [
                'row_number' => (int) $row['row_number'],
                'status' => $status,
                'message' => $message,
                'mobile_key' => $mobileKey,
                'payload_encrypted' => Crypt::encryptString(json_encode($payload, JSON_THROW_ON_ERROR)),
            ];
        }

        DB::transaction(function () use ($accountId, $notebook, $importId, $originalName, $mime, $size, $columns, $mapping, $summary, $rows, $now): void {
            DB::table('contact_imports')->insert([
                'id' => $importId,
                'account_id' => $accountId,
                'notebook_id' => $notebook->id,
                'filename' => $originalName,
                'mime' => $mime,
                'size' => $size,
                'status' => 'previewed',
                'columns' => json_encode($columns, JSON_THROW_ON_ERROR),
                'mapping' => json_encode($mapping, JSON_THROW_ON_ERROR),
                'summary' => json_encode($summary, JSON_THROW_ON_ERROR),
                'strategy' => null,
                'created_at' => $now,
                'updated_at' => $now,
                'committed_at' => null,
            ]);
            foreach ($rows as $row) {
                DB::table('contact_import_rows')->insert([
                    'import_id' => $importId,
                    'row_number' => $row['row_number'],
                    'status' => $row['status'],
                    'message' => $row['message'],
                    'mobile_key' => $row['mobile_key'],
                    'payload_encrypted' => $row['payload_encrypted'],
                    'action' => null,
                ]);
            }
        });

        return $this->report($accountId, $importId);
    }

    private function ownedImport(string $accountId, string $importId): object
    {
        if (! Str::isUuid($importId)) {
            abort(404);
        }
        $row = DB::table('contact_imports')->where('id', $importId)->where('account_id', $accountId)->first();
        if (! $row) {
            abort(404);
        }

        return $row;
    }

    private function decodePayload(?string $encrypted): array
    {
        if (! is_string($encrypted) || $encrypted === '') {
            return ['mobile' => '', 'mobile_canonical' => null, 'first_name' => '', 'last_name' => ''];
        }
        try {
            $decoded = json_decode(Crypt::decryptString($encrypted), true, 8, JSON_THROW_ON_ERROR);
        } catch (\Throwable) {
            return ['mobile' => '', 'mobile_canonical' => null, 'first_name' => '', 'last_name' => ''];
        }

        return is_array($decoded) ? $decoded + ['mobile' => '', 'mobile_canonical' => null, 'first_name' => '', 'last_name' => ''] : ['mobile' => '', 'mobile_canonical' => null, 'first_name' => '', 'last_name' => ''];
    }

    private function rowProjection(object $row): array
    {
        $payload = $this->decodePayload($row->payload_encrypted);

        return [
            'row_number' => (int) $row->row_number,
            'status' => $row->status,
            'message' => $row->message,
            'mobile' => (string) ($payload['mobile'] ?? ''),
            'first_name' => (string) ($payload['first_name'] ?? ''),
            'last_name' => (string) ($payload['last_name'] ?? ''),
        ];
    }

    /** @return array<string, mixed> */
    public function report(string $accountId, string $importId): array
    {
        $import = $this->ownedImport($accountId, $importId);
        $rows = DB::table('contact_import_rows')->where('import_id', $import->id)
            ->orderBy('row_number')->orderBy('id')->get();

        return [
            'id' => $import->id,
            'status' => $import->status,
            'summary' => json_decode((string) $import->summary, true, 8, JSON_THROW_ON_ERROR),
            'columns' => json_decode((string) $import->columns, true, 8, JSON_THROW_ON_ERROR),
            'mapping' => json_decode((string) $import->mapping, true, 8, JSON_THROW_ON_ERROR),
            'rows' => $rows->map(fn (object $row): array => $this->rowProjection($row))->all(),
        ];
    }

    /** @return array{filename:string, content:string} */
    public function errorsCsv(string $accountId, string $importId): array
    {
        $import = $this->ownedImport($accountId, $importId);
        $rows = DB::table('contact_import_rows')->where('import_id', $import->id)
            ->orderBy('row_number')->orderBy('id')->get();
        $stream = fopen('php://temp', 'r+');
        if ($stream === false) {
            abort(500);
        }
        $neutralize = static function (mixed $value): string {
            $text = (string) $value;
            if ($text !== '' && in_array($text[0], ['=', '+', '-', '@', "\t", "\r"], true)) {
                return "'".$text;
            }

            return $text;
        };
        fputcsv($stream, ['row_number', 'status', 'message', 'mobile', 'first_name', 'last_name'], ',', '"', '\\');
        foreach ($rows as $row) {
            $projection = $this->rowProjection($row);
            fputcsv($stream, [
                $neutralize($projection['row_number']),
                $neutralize($projection['status']),
                $neutralize($projection['message'] ?? ''),
                $neutralize($projection['mobile']),
                $neutralize($projection['first_name']),
                $neutralize($projection['last_name']),
            ], ',', '"', '\\');
        }
        rewind($stream);
        $content = stream_get_contents($stream);
        fclose($stream);

        return ['filename' => 'import-'.$import->id.'-errors.csv', 'content' => (string) $content];
    }

    public function sampleCsv(): string
    {
        return "mobile,first_name,last_name\n09XXXXXXXXX,نام,نام خانوادگی\n";
    }

    /** @return array<string, mixed> */
    public function commit(string $accountId, string $importId, mixed $strategyInput, mixed $confirmReplace): array
    {
        $strategy = $strategyInput === null || $strategyInput === '' ? 'keep_existing' : $strategyInput;
        if (! is_string($strategy) || ! in_array($strategy, ['keep_existing', 'fill_empty', 'replace'], true)) {
            $this->fail('strategy', 'invalid strategy');
        }
        if ($strategy === 'replace' && $confirmReplace !== true) {
            $this->fail('confirm_replace', 'replace confirmation required');
        }
        $this->ownedImport($accountId, $importId);

        return DB::transaction(function () use ($accountId, $importId, $strategy): array {
            $import = DB::table('contact_imports')->where('id', $importId)
                ->where('account_id', $accountId)->lockForUpdate()->first();
            if (! $import) {
                abort(404);
            }
            if ($import->status === 'committed') {
                abort(409);
            }
            $notebook = DB::table('notebooks')->where('id', $import->notebook_id)
                ->where('account_id', $accountId)->whereNull('deleted_at')->first();
            if (! $notebook) {
                abort(404);
            }
            $rows = DB::table('contact_import_rows')->where('import_id', $import->id)
                ->orderBy('row_number')->orderBy('id')->lockForUpdate()->get();
            $committed = ['created' => 0, 'attached' => 0, 'skipped' => 0, 'updated' => 0, 'rejected' => 0];
            $now = CarbonImmutable::now('UTC');
            foreach ($rows as $row) {
                $action = 'skipped';
                $payload = $this->decodePayload($row->payload_encrypted);
                $firstName = trim((string) ($payload['first_name'] ?? ''));
                $lastName = trim((string) ($payload['last_name'] ?? ''));
                $firstName = $firstName === '' ? null : $firstName;
                $lastName = $lastName === '' ? null : $lastName;
                $canonical = is_string($payload['mobile_canonical'] ?? null)
                    ? $payload['mobile_canonical']
                    : $this->mobiles->normalize((string) ($payload['mobile'] ?? ''));

                if ($row->status === 'invalid') {
                    $action = 'rejected';
                } elseif ($row->status === 'duplicate') {
                    $action = 'skipped';
                } elseif (in_array($row->status, ['valid', 'conflict'], true) && $canonical !== null) {
                    $mobileKey = $row->mobile_key ?: $this->mobiles->key($canonical);
                    DB::statement('SELECT pg_advisory_xact_lock(hashtext(?))', ['contact:'.$accountId.':'.$mobileKey]);
                    $existing = DB::table('contacts')->where('account_id', $accountId)
                        ->where('mobile_key', $mobileKey)->lockForUpdate()->first();
                    if ($row->status === 'valid' && ! $existing) {
                        $contactId = (string) Str::uuid();
                        DB::table('contacts')->insert([
                            'id' => $contactId,
                            'account_id' => $accountId,
                            'mobile_key' => $mobileKey,
                            'mobile_encrypted' => Crypt::encryptString($canonical),
                            'first_name' => $firstName,
                            'last_name' => $lastName,
                            'created_at' => $now,
                            'updated_at' => $now,
                        ]);
                        DB::table('notebook_memberships')->insert([
                            'notebook_id' => $notebook->id,
                            'contact_id' => $contactId,
                            'account_id' => $accountId,
                            'custom_values' => json_encode((object) []),
                            'created_at' => $now,
                        ]);
                        $action = 'created';
                    } elseif ($existing && $existing->deleted_at !== null) {
                        $action = 'rejected';
                    } elseif ($existing) {
                        $contactId = $existing->id;
                        $changed = false;
                        if ($strategy === 'keep_existing') {
                            $action = 'attached';
                        } elseif ($strategy === 'fill_empty') {
                            $updates = [];
                            if (($existing->first_name === null || $existing->first_name === '') && $firstName !== null) {
                                $updates['first_name'] = $firstName;
                            }
                            if (($existing->last_name === null || $existing->last_name === '') && $lastName !== null) {
                                $updates['last_name'] = $lastName;
                            }
                            if ($updates !== []) {
                                $updates['updated_at'] = $now;
                                DB::table('contacts')->where('id', $contactId)->update($updates);
                                $changed = true;
                            }
                            $action = 'updated';
                        } else {
                            DB::table('contacts')->where('id', $contactId)->update([
                                'first_name' => $firstName,
                                'last_name' => $lastName,
                                'updated_at' => $now,
                            ]);
                            $changed = true;
                            $action = 'updated';
                        }
                        $member = DB::table('notebook_memberships')->where('notebook_id', $notebook->id)
                            ->where('contact_id', $contactId)->exists();
                        if (! $member) {
                            DB::table('notebook_memberships')->insert([
                                'notebook_id' => $notebook->id,
                                'contact_id' => $contactId,
                                'account_id' => $accountId,
                                'custom_values' => json_encode((object) []),
                                'created_at' => $now,
                            ]);
                            if ($strategy === 'keep_existing') {
                                $action = 'attached';
                            } elseif ($strategy === 'fill_empty' && ! $changed) {
                                $action = 'attached';
                            }
                        } elseif ($strategy === 'keep_existing') {
                            $action = 'skipped';
                        } elseif ($strategy === 'fill_empty' && ! $changed) {
                            $action = 'skipped';
                        }
                    }
                }
                if ($action === 'created') {
                    $committed['created']++;
                } elseif ($action === 'attached') {
                    $committed['attached']++;
                } elseif ($action === 'updated') {
                    $committed['updated']++;
                } elseif ($action === 'rejected') {
                    $committed['rejected']++;
                } else {
                    $committed['skipped']++;
                }
                DB::table('contact_import_rows')->where('id', $row->id)->update(['action' => $action]);
            }
            DB::table('contact_imports')->where('id', $import->id)->update([
                'status' => 'committed',
                'strategy' => $strategy,
                'committed_at' => $now,
                'updated_at' => $now,
            ]);

            return [
                'status' => 'committed',
                'summary' => json_decode((string) $import->summary, true, 8, JSON_THROW_ON_ERROR),
                'committed' => $committed,
            ];
        });
    }
}

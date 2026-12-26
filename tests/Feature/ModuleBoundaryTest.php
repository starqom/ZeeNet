<?php

namespace Tests\Feature;

use Illuminate\Support\Facades\File;
use PhpParser\Node;
use PhpParser\NodeFinder;
use PhpParser\NodeTraverser;
use PhpParser\NodeVisitor\NameResolver;
use PhpParser\ParserFactory;
use Tests\TestCase;

final class ModuleBoundaryTest extends TestCase
{
    private const EDGES = [
        'Accounts' => [],
        'Contacts' => ['Accounts'],
        'Finance' => ['Accounts'],
        'Providers' => ['Accounts'],
        'Campaigns' => ['Accounts', 'Contacts', 'Finance', 'Providers'],
        'SmsEngine' => [],
    ];

    private function violations(string $owner, string $source): array
    {
        $parser = (new ParserFactory)->createForHostVersion();
        $nodes = (new NodeTraverser(new NameResolver()))->traverse($parser->parse($source));
        $bad = [];
        foreach ((new NodeFinder)->findInstanceOf($nodes, Node\Name::class) as $name) {
            $parts = explode('\\', $name->toString());
            if (array_map('strtolower', array_slice($parts, 0, 2)) !== ['app', 'modules']) {
                continue;
            }
            $target = $parts[2] ?? '';
            if ($owner !== $target && (($parts[3] ?? '') !== 'Contracts'
                || ! in_array($target, self::EDGES[$owner], true))) {
                $bad[] = $name->toString();
            }
        }

        // Check table literals and SQL strings, including schema-qualified joins.
        $tables = ['accounts' => 'Accounts', 'readiness_observations' => 'Infrastructure'];
        foreach (['panel_principals', 'panel_grants', 'login_challenges', 'support_sessions', 'panel_audit',
            'panel_otp_challenges', 'panel_otp_deliveries', 'admin_permissions', 'identity_profiles', 'identity_documents'] as $table) {
            $tables[$table] = 'Accounts';
        }
        foreach (['notebooks', 'notebook_fields', 'contacts', 'notebook_memberships', 'contact_imports', 'contact_import_rows'] as $table) {
            $tables[$table] = 'Contacts';
        }
        foreach (['gift_entitlements', 'wallet_ledger'] as $table) {
            $tables[$table] = 'Finance';
        }
        foreach (['recipient_snapshots', 'recipient_snapshot_items'] as $table) {
            $tables[$table] = 'Campaigns';
        }
        $tables['otp_settings'] = $tables['otp_dispatches'] = 'Providers';
        foreach (['outbox_messages', 'outbox_inbox', 'outbox_leases'] as $table) {
            $tables[$table] = 'SmsEngine';
        }
        foreach ((new NodeFinder)->findInstanceOf($nodes, Node\Scalar\String_::class) as $literal) {
            // Admin capability keys (e.g. "contacts.restore") are authorization
            // vocabulary, not database table references.
            if (in_array($literal->value, \App\Modules\Accounts\AdminPermissions::KNOWN, true)) {
                continue;
            }
            // Front-end route literals (e.g. "/contacts") are navigation paths,
            // not SQL table references; SQL strings and bare identifiers are
            // still scanned strictly.
            if (preg_match('#\A/[A-Za-z0-9][A-Za-z0-9/_-]*\z#', $literal->value)) {
                continue;
            }
            foreach ($tables as $table => $writer) {
                if ($owner !== $writer && preg_match('/\b'.preg_quote($table, '/').'\b/i', $literal->value)) {
                    $bad[] = $table;
                }
            }
        }

        return $bad;
    }

    public function test_modules_depend_only_on_permitted_contracts(): void
    {
        $root = app_path('Modules');
        $this->assertEqualsCanonicalizing(array_keys(self::EDGES), array_map('basename', File::directories($root)));
        foreach (self::EDGES as $owner => $_) {
            $this->assertNotEmpty(File::files("$root/$owner/Contracts"));
            foreach (File::allFiles("$root/$owner") as $file) {
                if ($file->getExtension() === 'php') {
                    $this->assertSame([], $this->violations($owner, $file->getContents()), $file->getPathname());
                }
            }
        }
    }

    public function test_internal_classes_and_forbidden_edges_are_rejected(): void
    {
        $private = '<?php use App\Modules\Accounts as A; new A\DatabaseAccountDirectory();';
        $public = '<?php function check(\App\Modules\Accounts\Contracts\AccountDirectory $a) {}';
        $this->assertNotEmpty($this->violations('Contacts', $private));
        $this->assertNotEmpty($this->violations('Contacts', strtolower($private)));
        $this->assertNotEmpty($this->violations('Contacts', '<?php DB::table("accounts");'));
        $this->assertNotEmpty($this->violations('Contacts', '<?php DB::select("SELECT * FROM public.accounts");'));
        $this->assertNotEmpty($this->violations('Accounts', '<?php DB::table("contacts");'));
        $this->assertSame([], $this->violations('Accounts', '<?php $route = "/contacts";'));
        $this->assertNotEmpty($this->violations('SmsEngine', $public));
        $this->assertSame([], $this->violations('Contacts', $public));
    }
}

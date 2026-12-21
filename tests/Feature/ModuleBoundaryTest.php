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
        foreach (['panel_principals', 'panel_grants', 'login_challenges', 'support_sessions', 'panel_audit'] as $table) {
            $tables[$table] = 'Accounts';
        }
        $tables['otp_settings'] = $tables['otp_dispatches'] = 'Providers';
        foreach (['outbox_messages', 'outbox_inbox', 'outbox_leases'] as $table) {
            $tables[$table] = 'SmsEngine';
        }
        foreach ((new NodeFinder)->findInstanceOf($nodes, Node\Scalar\String_::class) as $literal) {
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
        $this->assertNotEmpty($this->violations('SmsEngine', $public));
        $this->assertSame([], $this->violations('Contacts', $public));
    }
}

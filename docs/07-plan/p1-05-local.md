# P1-05 local backend review

The Laravel 13.11.0 skeleton supplied bootstrap files for a minimal API. The lock resolves laravel/framework 13.48.0 on PHP 8.5.14. Dependency installation disabled plugins and scripts. Composer validate and audit succeeded without reported advisories. [Local instructions](../../infra/README.md) include the separate test project.

The accounts migration ran in the development database. The test-specific seeder is transaction-tested for idempotence and rejection outside testing. PHPUnit 12.5.50 passed seven tests with 22 assertions. Live Redis cache reads and PostgreSQL queries succeeded.

The isolated test at port 18080 returned HTTP 503 with only the stopped dependency marked false for each independent Redis and PostgreSQL interruption. Health stayed at HTTP 200. Readiness returned 200 after each recovery and after an application and Nginx restart. The version response matched the startup revision throughout.

Independent review initially required project isolation, secret-path checks, actual failure drills and an HTTP readiness check. Follow-up review passed the corrected development implementation. The first run used a modified checkout. The clean candidate 17ecdc326a069b9d27ba8626d83a83a5b6ff1b34 then passed both failure drills and returned that exact SHA before and after restart. Independent review passed for local P1-05. This evidence does not cover deployment.
